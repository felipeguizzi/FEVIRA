"""Agendamentos (RF07 / UC04), histórico (RF08 / UC10), avaliações (RF10 / UC07) e área do parceiro."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..core.utils import agora
from ..db import get_db
from ..deps import apenas_membro, apenas_parceiro, ip_cliente, usuario_atual
from ..models import (
    Agendamento,
    Avaliacao,
    Perfil,
    Servico,
    StatusAgendamento,
    TipoUtilizacao,
    Unidade,
    Usuario,
    Utilizacao,
)
from ..services import agenda as svc
from ..services import auditoria
from ..services.assinaturas import assinatura_vigente
from ..services.carteirinha import validar_codigo
from ..services.serializacao import agendamento_saida, avaliacao_saida

router = APIRouter(tags=["Atendimentos"])


def _filtrar_periodo(consulta, coluna, inicio: date | None, fim: date | None):
    if inicio:
        consulta = consulta.where(coluna >= datetime.combine(inicio, datetime.min.time()))
    if fim:
        consulta = consulta.where(coluna < datetime.combine(fim + timedelta(days=1), datetime.min.time()))
    return consulta


# ================================================================ beneficiário
@router.get("/api/agendamentos", response_model=schemas.PaginaAgendamentos, summary="Meus agendamentos")
def meus_agendamentos(
    status_: StatusAgendamento | None = Query(None, alias="status"),
    periodo: str | None = Query(None, pattern="^(futuros|passados)$"),
    inicio: date | None = None,
    fim: date | None = None,
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    usuario: Usuario = Depends(apenas_membro),
    db: Session = Depends(get_db),
):
    consulta = select(Agendamento).where(Agendamento.usuario_id == usuario.id)
    if status_:
        consulta = consulta.where(Agendamento.status == status_)
    ordem = Agendamento.data_hora.desc()
    if periodo == "futuros":
        consulta = consulta.where(Agendamento.data_hora >= agora())
        ordem = Agendamento.data_hora.asc()
    elif periodo == "passados":
        consulta = consulta.where(Agendamento.data_hora < agora())
    consulta = _filtrar_periodo(consulta, Agendamento.data_hora, inicio, fim)
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    itens = db.scalars(consulta.order_by(ordem).offset((pagina - 1) * por_pagina).limit(por_pagina))
    return {"total": total, "itens": [agendamento_saida(a) for a in itens]}


@router.post("/api/agendamentos", response_model=schemas.AgendamentoSaida, status_code=201,
             summary="Agendar consulta ou exame")
def agendar(dados: schemas.AgendamentoEntrada, request: Request, usuario: Usuario = Depends(apenas_membro),
            db: Session = Depends(get_db)):
    unidade = db.get(Unidade, dados.unidade_id)
    servico = db.get(Servico, dados.servico_id)
    if unidade is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unidade não encontrada.")
    if servico is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Serviço não encontrado.")
    ag = svc.criar_agendamento(db, usuario, unidade, servico, dados.data_hora, dados.observacoes.strip())
    auditoria.registrar(db, "AGENDAMENTO_CRIADO", usuario=usuario, entidade="agendamento", entidade_id=ag.id,
                        detalhes={"unidade": unidade.nome, "servico": servico.nome, "data_hora": ag.data_hora},
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(ag)
    return agendamento_saida(ag)


@router.post("/api/agendamentos/{agendamento_id}/cancelar", response_model=schemas.AgendamentoSaida,
             summary="Cancelar agendamento (até 2h antes)")
def cancelar(agendamento_id: int, request: Request, usuario: Usuario = Depends(apenas_membro),
             db: Session = Depends(get_db)):
    ag = db.get(Agendamento, agendamento_id)
    if ag is None or ag.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Agendamento não encontrado.")
    svc.cancelar_agendamento(db, ag)
    auditoria.registrar(db, "AGENDAMENTO_CANCELADO", usuario=usuario, entidade="agendamento", entidade_id=ag.id,
                        ip=ip_cliente(request))
    db.commit()
    return agendamento_saida(ag)


@router.get("/api/historico", response_model=list[schemas.UtilizacaoSaida], summary="Histórico de utilização")
def historico(
    tipo: TipoUtilizacao | None = None,
    inicio: date | None = None,
    fim: date | None = None,
    usuario: Usuario = Depends(apenas_membro),
    db: Session = Depends(get_db),
):
    consulta = select(Utilizacao).where(Utilizacao.usuario_id == usuario.id)
    if tipo:
        consulta = consulta.where(Utilizacao.tipo == tipo)
    consulta = _filtrar_periodo(consulta, Utilizacao.data, inicio, fim)
    return [
        schemas.UtilizacaoSaida(id=u.id, tipo=u.tipo, descricao=u.descricao, data=u.data, unidade_id=u.unidade_id,
                                unidade_nome=u.unidade.nome, usuario_id=u.usuario_id, usuario_nome=u.usuario.nome)
        for u in db.scalars(consulta.order_by(Utilizacao.data.desc()))
    ]


@router.post("/api/avaliacoes", response_model=schemas.AvaliacaoSaida, status_code=201,
             summary="Avaliar atendimento realizado")
def avaliar(dados: schemas.AvaliacaoEntrada, request: Request, usuario: Usuario = Depends(apenas_membro),
            db: Session = Depends(get_db)):
    ag = db.get(Agendamento, dados.agendamento_id)
    if ag is None or ag.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Agendamento não encontrado.")
    if ag.status != StatusAgendamento.REALIZADO:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Só é possível avaliar atendimentos realizados.")
    if ag.avaliacao is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este atendimento já foi avaliado.")
    avaliacao = Avaliacao(usuario_id=usuario.id, unidade_id=ag.unidade_id, agendamento_id=ag.id, nota=dados.nota,
                          comentario=dados.comentario.strip())
    db.add(avaliacao)
    db.flush()
    auditoria.registrar(db, "AVALIACAO_CRIADA", usuario=usuario, entidade="avaliacao", entidade_id=avaliacao.id,
                        detalhes={"unidade": ag.unidade.nome, "nota": dados.nota}, ip=ip_cliente(request))
    db.commit()
    db.refresh(avaliacao)
    return avaliacao_saida(avaliacao)


# ================================================================ parceiro (unidade credenciada)
def _unidade_do_parceiro(usuario: Usuario) -> Unidade:
    if usuario.unidade is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Seu usuário não está vinculado a uma unidade.")
    return usuario.unidade


@router.get("/api/parceiro/agenda", response_model=schemas.PaginaAgendamentos, summary="Agenda da unidade")
def agenda_unidade(
    data: date | None = Query(None, description="Dia (padrão: hoje)"),
    ate: date | None = Query(None, description="Até (para período)"),
    status_: StatusAgendamento | None = Query(None, alias="status"),
    q: str | None = Query(None, description="Nome do beneficiário"),
    usuario: Usuario = Depends(apenas_parceiro),
    db: Session = Depends(get_db),
):
    unidade = _unidade_do_parceiro(usuario)
    inicio = data or agora().date()
    consulta = select(Agendamento).where(Agendamento.unidade_id == unidade.id)
    consulta = _filtrar_periodo(consulta, Agendamento.data_hora, inicio, ate or inicio)
    if status_:
        consulta = consulta.where(Agendamento.status == status_)
    if q:
        consulta = consulta.join(Usuario, Usuario.id == Agendamento.usuario_id).where(
            func.lower(Usuario.nome).like(f"%{q.strip().lower()}%"))
    itens = list(db.scalars(consulta.order_by(Agendamento.data_hora)))
    return {"total": len(itens), "itens": [agendamento_saida(a) for a in itens]}


def _agendamento_da_unidade(db: Session, agendamento_id: int, usuario: Usuario) -> Agendamento:
    ag = db.get(Agendamento, agendamento_id)
    if ag is None or ag.unidade_id != usuario.unidade_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Agendamento não encontrado nesta unidade.")
    return ag


@router.post("/api/parceiro/agendamentos/{agendamento_id}/concluir", response_model=schemas.AgendamentoSaida,
             summary="Registrar comparecimento (REALIZADO) ou falta (FALTOU)")
def concluir(agendamento_id: int, dados: schemas.ConcluirAgendamento, request: Request,
             usuario: Usuario = Depends(apenas_parceiro), db: Session = Depends(get_db)):
    ag = _agendamento_da_unidade(db, agendamento_id, usuario)
    svc.concluir_agendamento(db, ag, dados.status, usuario)
    auditoria.registrar(db, f"AGENDAMENTO_{dados.status.value}", usuario=usuario, entidade="agendamento",
                        entidade_id=ag.id, ip=ip_cliente(request))
    db.commit()
    return agendamento_saida(ag)


@router.post("/api/parceiro/agendamentos/{agendamento_id}/cancelar", response_model=schemas.AgendamentoSaida,
             summary="Cancelar agendamento pela unidade")
def cancelar_pela_unidade(agendamento_id: int, request: Request, usuario: Usuario = Depends(apenas_parceiro),
                          db: Session = Depends(get_db)):
    ag = _agendamento_da_unidade(db, agendamento_id, usuario)
    svc.cancelar_agendamento(db, ag, por_unidade=True)
    auditoria.registrar(db, "AGENDAMENTO_CANCELADO_UNIDADE", usuario=usuario, entidade="agendamento",
                        entidade_id=ag.id, ip=ip_cliente(request))
    db.commit()
    return agendamento_saida(ag)


@router.post("/api/parceiro/validar-carteirinha", response_model=schemas.ValidacaoCarteirinhaSaida,
             summary="Validar carteirinha (QR Code ou número)")
def validar(dados: schemas.ValidarCarteirinha, request: Request, usuario: Usuario = Depends(apenas_parceiro),
            db: Session = Depends(get_db)):
    resultado = validar_codigo(db, dados.codigo, _unidade_do_parceiro(usuario))
    auditoria.registrar(db, "CARTEIRINHA_VALIDADA", usuario=usuario, entidade="usuario",
                        entidade_id=resultado.get("usuario_id"), detalhes={"valida": resultado["valida"]},
                        ip=ip_cliente(request))
    db.commit()
    return resultado


@router.post("/api/parceiro/checkin", response_model=schemas.UtilizacaoSaida, status_code=201,
             summary="Check-in presencial com a carteirinha")
def checkin(dados: schemas.CheckinEntrada, request: Request, usuario: Usuario = Depends(apenas_parceiro),
            db: Session = Depends(get_db)):
    """Registra o atendimento presencial.

    * CONSULTA/EXAME: exige agendamento do beneficiário para hoje nesta unidade (marcado como REALIZADO).
    * PRONTO_SOCORRO: não exige agendamento, mas o plano precisa incluir pronto-socorro e a unidade ser 24h.
    """
    unidade = _unidade_do_parceiro(usuario)
    validacao = validar_codigo(db, dados.codigo, unidade)
    if not validacao["valida"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, validacao["motivo"])
    beneficiario = db.get(Usuario, validacao["usuario_id"])

    if dados.tipo == TipoUtilizacao.PRONTO_SOCORRO:
        plano = assinatura_vigente(db, beneficiario.id).plano
        if not unidade.pronto_socorro_24h:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Esta unidade não possui pronto-socorro.")
        if not plano.inclui_pronto_socorro:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                f"O plano {plano.nome} não inclui atendimento de pronto-socorro.")
        utilizacao = Utilizacao(usuario_id=beneficiario.id, unidade_id=unidade.id, tipo=dados.tipo,
                                descricao=dados.descricao.strip(), data=agora(), registrado_por_id=usuario.id)
        db.add(utilizacao)
    else:
        hoje_inicio = agora().replace(hour=0, minute=0, second=0)
        categoria = "CONSULTA" if dados.tipo == TipoUtilizacao.CONSULTA else "EXAME"
        ag = db.scalar(
            select(Agendamento).join(Servico, Servico.id == Agendamento.servico_id).where(
                Agendamento.usuario_id == beneficiario.id, Agendamento.unidade_id == unidade.id,
                Agendamento.status == StatusAgendamento.AGENDADO, Servico.categoria == categoria,
                Agendamento.data_hora >= hoje_inicio, Agendamento.data_hora < hoje_inicio + timedelta(days=1))
            .order_by(Agendamento.data_hora))
        if ag is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                f"{beneficiario.nome} não possui {categoria.lower()} agendada para hoje nesta unidade.")
        ag.status = StatusAgendamento.REALIZADO
        ag.concluido_em = agora()
        utilizacao = Utilizacao(usuario_id=beneficiario.id, unidade_id=unidade.id, agendamento_id=ag.id,
                                tipo=dados.tipo, descricao=dados.descricao.strip() or ag.servico.nome,
                                data=agora(), registrado_por_id=usuario.id)
        db.add(utilizacao)
    db.flush()
    auditoria.registrar(db, "CHECKIN", usuario=usuario, entidade="utilizacao", entidade_id=utilizacao.id,
                        detalhes={"beneficiario_id": beneficiario.id, "tipo": dados.tipo.value},
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(utilizacao)
    return schemas.UtilizacaoSaida(id=utilizacao.id, tipo=utilizacao.tipo, descricao=utilizacao.descricao,
                                   data=utilizacao.data, unidade_id=unidade.id, unidade_nome=unidade.nome,
                                   usuario_id=beneficiario.id, usuario_nome=beneficiario.nome)


@router.get("/api/parceiro/avaliacoes", response_model=list[schemas.AvaliacaoSaida],
            summary="Avaliações recebidas pela unidade")
def avaliacoes_recebidas(nota: int | None = Query(None, ge=1, le=5), usuario: Usuario = Depends(apenas_parceiro),
                         db: Session = Depends(get_db)):
    unidade = _unidade_do_parceiro(usuario)
    consulta = select(Avaliacao).where(Avaliacao.unidade_id == unidade.id)
    if nota:
        consulta = consulta.where(Avaliacao.nota == nota)
    return [avaliacao_saida(a) for a in db.scalars(consulta.order_by(Avaliacao.criado_em.desc()))]


@router.get("/api/parceiro/atendimentos", response_model=list[schemas.UtilizacaoSaida],
            summary="Atendimentos registrados na unidade")
def atendimentos_unidade(inicio: date | None = None, fim: date | None = None,
                         tipo: TipoUtilizacao | None = None,
                         usuario: Usuario = Depends(apenas_parceiro), db: Session = Depends(get_db)):
    unidade = _unidade_do_parceiro(usuario)
    consulta = select(Utilizacao).where(Utilizacao.unidade_id == unidade.id)
    if tipo:
        consulta = consulta.where(Utilizacao.tipo == tipo)
    consulta = _filtrar_periodo(consulta, Utilizacao.data, inicio, fim)
    return [
        schemas.UtilizacaoSaida(id=u.id, tipo=u.tipo, descricao=u.descricao, data=u.data, unidade_id=u.unidade_id,
                                unidade_nome=unidade.nome, usuario_id=u.usuario_id, usuario_nome=u.usuario.nome)
        for u in db.scalars(consulta.order_by(Utilizacao.data.desc()).limit(500))
    ]


@router.get("/api/agendamentos/{agendamento_id}", response_model=schemas.AgendamentoSaida,
            summary="Detalhar agendamento")
def detalhar(agendamento_id: int, usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    ag = db.get(Agendamento, agendamento_id)
    permitido = ag is not None and (
        usuario.perfil == Perfil.ADMIN
        or ag.usuario_id == usuario.id
        or (usuario.perfil == Perfil.PARCEIRO and ag.unidade_id == usuario.unidade_id)
    )
    if not permitido:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Agendamento não encontrado.")
    return agendamento_saida(ag)
