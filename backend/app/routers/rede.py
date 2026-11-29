"""Rede credenciada: pesquisa por filtros/geolocalização (RF06) e CRUD de unidades (RF02 / UC08)."""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..core.utils import agora, distancia_km
from ..db import get_db
from ..deps import apenas_admin, ip_cliente, usuario_opcional
from ..models import (
    Agendamento,
    Avaliacao,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    TipoNotificacao,
    TipoUnidade,
    Unidade,
    Usuario,
    Utilizacao,
)
from ..services import auditoria
from ..services.agenda import horarios_disponiveis
from ..services.assinaturas import assinatura_vigente
from ..services.notificacoes import notificar
from ..services.serializacao import (
    avaliacao_saida,
    estatisticas_avaliacao,
    planos_por_nivel,
    unidade_saida,
)

router = APIRouter(tags=["Rede credenciada"])


def _nivel_usuario(db: Session, usuario: Usuario | None) -> int | None:
    if usuario is None:
        return None
    a = assinatura_vigente(db, usuario.id)
    return a.plano.nivel if a and a.status == StatusAssinatura.ATIVA else 0


@router.get("/api/servicos", response_model=list[schemas.ServicoSaida], summary="Especialidades e exames")
def listar_servicos(db: Session = Depends(get_db)):
    return list(db.scalars(select(Servico).order_by(Servico.categoria, Servico.nome)))


@router.get("/api/unidades", response_model=schemas.PaginaUnidades, summary="Pesquisar unidades credenciadas")
def pesquisar_unidades(
    q: str | None = Query(None, description="Nome, bairro ou cidade"),
    tipo: TipoUnidade | None = None,
    servico: str | None = Query(None, description="Nome da especialidade/exame"),
    cidade: str | None = None,
    nivel_max: int | None = Query(None, ge=1, le=3, description="Nível máximo de rede"),
    somente_meu_plano: bool = False,
    pronto_socorro: bool | None = None,
    latitude: float | None = Query(None, ge=-90, le=90),
    longitude: float | None = Query(None, ge=-180, le=180),
    raio_km: float | None = Query(None, gt=0, le=200),
    ordenar: str = Query("relevancia", pattern="^(relevancia|distancia|nota|nome)$"),
    incluir_inativas: bool = False,
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(12, ge=1, le=100),
    usuario: Usuario | None = Depends(usuario_opcional),
    db: Session = Depends(get_db),
):
    consulta = select(Unidade).options(selectinload(Unidade.servicos))
    if not (incluir_inativas and usuario and usuario.perfil.value == "ADMIN"):
        consulta = consulta.where(Unidade.ativo.is_(True))
    if q:
        termo = f"%{q.strip().lower()}%"
        consulta = consulta.where(or_(func.lower(Unidade.nome).like(termo), func.lower(Unidade.bairro).like(termo),
                                      func.lower(Unidade.cidade).like(termo)))
    if tipo:
        consulta = consulta.where(Unidade.tipo == tipo)
    if servico:
        consulta = consulta.where(Unidade.servicos.any(Servico.nome == servico))
    if cidade:
        consulta = consulta.where(func.lower(Unidade.cidade) == cidade.strip().lower())
    if nivel_max:
        consulta = consulta.where(Unidade.nivel_rede <= nivel_max)
    if pronto_socorro is not None:
        consulta = consulta.where(Unidade.pronto_socorro_24h.is_(pronto_socorro))
    nivel = _nivel_usuario(db, usuario)
    if somente_meu_plano and nivel is not None:
        consulta = consulta.where(Unidade.nivel_rede <= nivel)

    unidades = list(db.scalars(consulta))
    if latitude is None and usuario and usuario.latitude is not None:
        latitude, longitude = usuario.latitude, usuario.longitude
    distancias = {u.id: distancia_km(latitude, longitude, u.latitude, u.longitude)
                  for u in unidades} if latitude is not None and longitude is not None else {}
    if raio_km and distancias:
        unidades = [u for u in unidades if distancias[u.id] <= raio_km]
    stats = estatisticas_avaliacao(db, [u.id for u in unidades])

    if ordenar == "distancia" and distancias:
        unidades.sort(key=lambda u: distancias[u.id])
    elif ordenar == "nota":
        unidades.sort(key=lambda u: (-(stats.get(u.id, (0, 0))[0] or 0), u.nome))
    elif ordenar == "nome":
        unidades.sort(key=lambda u: u.nome)
    else:  # relevância: cobertas primeiro, depois distância/nota
        unidades.sort(key=lambda u: (
            0 if nivel is None or u.nivel_rede <= (nivel or 0) else 1,
            distancias.get(u.id, 0),
            -(stats.get(u.id, (0, 0))[0] or 0),
        ))

    total = len(unidades)
    pagina_itens = unidades[(pagina - 1) * por_pagina: pagina * por_pagina]
    minimos = planos_por_nivel(db)
    return {
        "total": total, "pagina": pagina, "por_pagina": por_pagina,
        "itens": [unidade_saida(u, stats, distancias.get(u.id), nivel, minimos) for u in pagina_itens],
    }


@router.get("/api/unidades/{unidade_id}", response_model=schemas.UnidadeSaida, summary="Detalhar unidade")
def detalhar_unidade(unidade_id: int, latitude: float | None = None, longitude: float | None = None,
                     usuario: Usuario | None = Depends(usuario_opcional), db: Session = Depends(get_db)):
    unidade = db.get(Unidade, unidade_id)
    if unidade is None or (not unidade.ativo and not (usuario and usuario.perfil.value == "ADMIN")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unidade não encontrada.")
    if latitude is None and usuario and usuario.latitude is not None:
        latitude, longitude = usuario.latitude, usuario.longitude
    distancia = distancia_km(latitude, longitude, unidade.latitude, unidade.longitude) \
        if latitude is not None and longitude is not None else None
    return unidade_saida(unidade, estatisticas_avaliacao(db, [unidade.id]), distancia,
                         _nivel_usuario(db, usuario), planos_por_nivel(db))


@router.get("/api/unidades/{unidade_id}/horarios", response_model=list[schemas.HorarioDisponivel],
            summary="Horários disponíveis em um dia")
def horarios(unidade_id: int, data: date, db: Session = Depends(get_db)):
    unidade = db.get(Unidade, unidade_id)
    if unidade is None or not unidade.ativo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unidade não encontrada.")
    return horarios_disponiveis(db, unidade, datetime.combine(data, datetime.min.time()))


@router.get("/api/unidades/{unidade_id}/avaliacoes", response_model=list[schemas.AvaliacaoSaida],
            summary="Avaliações da unidade")
def avaliacoes_unidade(unidade_id: int, limite: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    consulta = (select(Avaliacao).where(Avaliacao.unidade_id == unidade_id)
                .order_by(Avaliacao.criado_em.desc()).limit(limite))
    return [avaliacao_saida(a) for a in db.scalars(consulta)]


# ---------------------------------------------------------------- CRUD (admin)
def _aplicar(db: Session, unidade: Unidade, dados: schemas.UnidadeEntrada) -> None:
    servicos = list(db.scalars(select(Servico).where(Servico.id.in_(dados.servico_ids))))
    if len(servicos) != len(set(dados.servico_ids)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Um ou mais serviços informados não existem.")
    for campo, valor in dados.model_dump(exclude={"servico_ids"}).items():
        setattr(unidade, campo, valor)
    unidade.nome = dados.nome.strip()
    unidade.servicos = servicos


@router.post("/api/unidades", response_model=schemas.UnidadeSaida, status_code=201,
             summary="Cadastrar unidade parceira (admin)")
def criar_unidade(dados: schemas.UnidadeEntrada, request: Request, admin: Usuario = Depends(apenas_admin),
                  db: Session = Depends(get_db)):
    if db.scalar(select(Unidade.id).where(Unidade.cnpj == dados.cnpj)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma unidade cadastrada com este CNPJ.")
    unidade = Unidade()
    _aplicar(db, unidade, dados)
    db.add(unidade)
    db.flush()
    auditoria.registrar(db, "UNIDADE_CRIADA", usuario=admin, entidade="unidade", entidade_id=unidade.id,
                        detalhes={"nome": unidade.nome, "tipo": unidade.tipo.value}, ip=ip_cliente(request))
    db.commit()
    return unidade_saida(unidade, minimos=planos_por_nivel(db))


@router.put("/api/unidades/{unidade_id}", response_model=schemas.UnidadeSaida, summary="Atualizar unidade (admin)")
def atualizar_unidade(unidade_id: int, dados: schemas.UnidadeEntrada, request: Request,
                      admin: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    unidade = db.get(Unidade, unidade_id)
    if unidade is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unidade não encontrada.")
    if db.scalar(select(Unidade.id).where(Unidade.cnpj == dados.cnpj, Unidade.id != unidade_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma unidade cadastrada com este CNPJ.")
    estava_ativa = unidade.ativo
    _aplicar(db, unidade, dados)
    if estava_ativa and not unidade.ativo:
        _cancelar_futuros(db, unidade)
    auditoria.registrar(db, "UNIDADE_ATUALIZADA", usuario=admin, entidade="unidade", entidade_id=unidade.id,
                        detalhes={"nome": unidade.nome, "ativo": unidade.ativo}, ip=ip_cliente(request))
    db.commit()
    db.refresh(unidade)
    return unidade_saida(unidade, estatisticas_avaliacao(db, [unidade.id]), minimos=planos_por_nivel(db))


def _cancelar_futuros(db: Session, unidade: Unidade) -> int:
    """Ao descredenciar uma unidade, cancela agendamentos futuros e avisa os beneficiários."""
    total = 0
    for ag in db.scalars(select(Agendamento).where(Agendamento.unidade_id == unidade.id,
                                                   Agendamento.status == StatusAgendamento.AGENDADO)):
        ag.status = StatusAgendamento.CANCELADO
        ag.cancelado_em = agora()
        notificar(db, ag.usuario, TipoNotificacao.AGENDAMENTO, "Agendamento cancelado",
                  f"A unidade {unidade.nome} saiu da rede. Seu agendamento de {ag.data_hora:%d/%m %H:%M} foi "
                  "cancelado e a cota devolvida. Escolha outra unidade.", link="/app/rede")
        total += 1
    return total


@router.delete("/api/unidades/{unidade_id}", response_model=schemas.Mensagem,
               summary="Descredenciar unidade (admin)")
def excluir_unidade(unidade_id: int, request: Request, admin: Usuario = Depends(apenas_admin),
                    db: Session = Depends(get_db)):
    unidade = db.get(Unidade, unidade_id)
    if unidade is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unidade não encontrada.")
    possui_historico = (
        db.scalar(select(func.count(Agendamento.id)).where(Agendamento.unidade_id == unidade_id))
        or db.scalar(select(func.count(Utilizacao.id)).where(Utilizacao.unidade_id == unidade_id))
    )
    cancelados = _cancelar_futuros(db, unidade)
    if possui_historico:
        unidade.ativo = False
        mensagem = (f"Unidade descredenciada (mantida no histórico). {cancelados} agendamento(s) futuro(s) "
                    "cancelado(s).")
        acao = "UNIDADE_DESATIVADA"
    else:
        db.delete(unidade)
        mensagem = "Unidade excluída."
        acao = "UNIDADE_EXCLUIDA"
    auditoria.registrar(db, acao, usuario=admin, entidade="unidade", entidade_id=unidade_id, ip=ip_cliente(request))
    db.commit()
    return {"mensagem": mensagem}
