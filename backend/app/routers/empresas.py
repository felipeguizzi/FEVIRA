"""Plano corporativo para empresas / PMEs (UC09)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..core.security import (
    criptografar,
    descriptografar,
    gerar_senha_temporaria,
    hash_busca,
    hash_senha,
)
from ..core.utils import agora, brl, mascarar_cpf
from ..db import get_db
from ..deps import apenas_admin, apenas_empresa, ip_cliente
from ..models import (
    Assinatura,
    Empresa,
    Fatura,
    ItemFatura,
    Perfil,
    PerfilSaude,
    StatusAssinatura,
    StatusFatura,
    TipoNotificacao,
    Usuario,
    Utilizacao,
)
from ..services import auditoria
from ..services.assinaturas import (
    STATUS_VIGENTES,
    assinatura_vigente,
    assinaturas_da_empresa,
    cancelar_faturas_pendentes,
    desconto_volume,
    gerar_fatura_corporativa,
    plano_ativo_ou_erro,
)
from ..services.notificacoes import notificar
from .planos import _saida as plano_saida

router = APIRouter(tags=["Empresas"])


def _empresa(db: Session, usuario: Usuario) -> Empresa:
    empresa = db.get(Empresa, usuario.empresa_id) if usuario.empresa_id else None
    if empresa is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa não encontrada para este usuário.")
    return empresa


def empresa_saida(db: Session, e: Empresa) -> schemas.EmpresaSaida:
    vigentes = assinaturas_da_empresa(db, e.id)
    ativos = [a for a in vigentes if a.status == StatusAssinatura.ATIVA]
    total = len(vigentes)
    desconto = desconto_volume(total)
    valor = sum(a.plano.preco_mensal for a in vigentes) * (100 - desconto) / 100
    return schemas.EmpresaSaida(
        id=e.id, razao_social=e.razao_social, nome_fantasia=e.nome_fantasia, cnpj=e.cnpj, email=e.email,
        telefone=e.telefone, plano=plano_saida(db, e.plano) if e.plano else None, colaboradores_ativos=len(ativos),
        colaboradores_total=total, valor_mensal_estimado=round(valor, 2), desconto_percentual=desconto,
        criado_em=e.criado_em,
    )


@router.get("/api/empresa", response_model=schemas.EmpresaSaida, summary="Dados da minha empresa")
def minha_empresa(usuario: Usuario = Depends(apenas_empresa), db: Session = Depends(get_db)):
    return empresa_saida(db, _empresa(db, usuario))


@router.put("/api/empresa/plano", response_model=schemas.EmpresaSaida, summary="Definir plano corporativo")
def definir_plano(dados: schemas.DefinirPlanoEmpresa, request: Request, usuario: Usuario = Depends(apenas_empresa),
                  db: Session = Depends(get_db)):
    empresa = _empresa(db, usuario)
    plano = plano_ativo_ou_erro(db, dados.plano_id)
    empresa.plano_id = plano.id
    for a in assinaturas_da_empresa(db, empresa.id):
        if a.status == StatusAssinatura.PENDENTE_PAGAMENTO:
            a.plano_id = plano.id
        elif a.plano_id != plano.id:
            a.proximo_plano_id = plano.id  # aplica na próxima renovação de cada colaborador
        else:
            a.proximo_plano_id = None
    auditoria.registrar(db, "EMPRESA_PLANO_DEFINIDO", usuario=usuario, entidade="empresa", entidade_id=empresa.id,
                        detalhes={"plano": plano.nome}, ip=ip_cliente(request))
    db.commit()
    db.refresh(empresa)
    return empresa_saida(db, empresa)


def _colaborador_saida(db: Session, u: Usuario, senha: str | None = None) -> schemas.ColaboradorSaida:
    a = assinatura_vigente(db, u.id)
    inicio_mes = agora().replace(day=1, hour=0, minute=0, second=0)
    usos = db.scalar(select(func.count(Utilizacao.id)).where(Utilizacao.usuario_id == u.id,
                                                            Utilizacao.data >= inicio_mes)) or 0
    return schemas.ColaboradorSaida(
        usuario_id=u.id, nome=u.nome, email=u.email, cpf_mascarado=mascarar_cpf(descriptografar(u.cpf_criptografado)),
        ativo=u.ativo, status_assinatura=a.status if a else None, plano=a.plano.nome if a else None,
        utilizacoes_mes=usos, senha_temporaria=senha,
    )


@router.get("/api/empresa/colaboradores", response_model=list[schemas.ColaboradorSaida],
            summary="Colaboradores vinculados")
def listar_colaboradores(q: str | None = Query(None), status_: StatusAssinatura | None = Query(None, alias="status"),
                         usuario: Usuario = Depends(apenas_empresa), db: Session = Depends(get_db)):
    empresa = _empresa(db, usuario)
    consulta = select(Usuario).where(Usuario.empresa_id == empresa.id, Usuario.perfil == Perfil.MEMBRO)
    if q:
        consulta = consulta.where(func.lower(Usuario.nome).like(f"%{q.strip().lower()}%"))
    saida = [_colaborador_saida(db, u) for u in db.scalars(consulta.order_by(Usuario.nome))]
    if status_:
        saida = [c for c in saida if c.status_assinatura == status_]
    return saida


@router.post("/api/empresa/colaboradores", response_model=schemas.ColaboradorSaida, status_code=201,
             summary="Cadastrar colaborador")
def adicionar_colaborador(dados: schemas.ColaboradorEntrada, request: Request,
                          usuario: Usuario = Depends(apenas_empresa), db: Session = Depends(get_db)):
    empresa = _empresa(db, usuario)
    if empresa.plano is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Defina o plano corporativo antes de cadastrar "
                                                                  "colaboradores.")
    cpf_hash = hash_busca(dados.cpf)
    existente = db.scalar(select(Usuario).where(Usuario.cpf_hash == cpf_hash))
    senha_temp = None
    if existente:
        # Beneficiário que já tem conta individual pode ser vinculado se não tiver plano vigente.
        if existente.empresa_id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Este CPF já está vinculado a uma empresa.")
        if assinatura_vigente(db, existente.id):
            raise HTTPException(status.HTTP_409_CONFLICT, "Este CPF possui um plano individual vigente. O "
                                                          "colaborador deve cancelá-lo antes do vínculo.")
        colaborador = existente
        colaborador.empresa_id = empresa.id
    else:
        if db.scalar(select(Usuario.id).where(Usuario.email == dados.email.lower())):
            raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
        senha_temp = gerar_senha_temporaria()
        colaborador = Usuario(
            nome=dados.nome, email=dados.email.lower(), senha_hash=hash_senha(senha_temp), perfil=Perfil.MEMBRO,
            cpf_criptografado=criptografar(dados.cpf), cpf_hash=cpf_hash, data_nascimento=dados.data_nascimento,
            telefone=dados.telefone, empresa_id=empresa.id, deve_trocar_senha=True,
        )
        colaborador.perfil_saude = PerfilSaude()
        db.add(colaborador)
        db.flush()
    db.add(Assinatura(usuario_id=colaborador.id, plano_id=empresa.plano_id, empresa_id=empresa.id,
                      status=StatusAssinatura.PENDENTE_PAGAMENTO))
    db.flush()
    notificar(db, colaborador, TipoNotificacao.PLANO, "Você recebeu um benefício de saúde",
              f"A {empresa.nome_fantasia} incluiu você no plano {empresa.plano.nome}. Ele será ativado após o "
              "pagamento da fatura corporativa.", link="/app")
    auditoria.registrar(db, "COLABORADOR_ADICIONADO", usuario=usuario, entidade="usuario",
                        entidade_id=colaborador.id, detalhes={"empresa_id": empresa.id}, ip=ip_cliente(request))
    db.commit()
    return _colaborador_saida(db, colaborador, senha_temp)


@router.delete("/api/empresa/colaboradores/{usuario_id}", response_model=schemas.Mensagem,
               summary="Desvincular colaborador (cancela o benefício)")
def remover_colaborador(usuario_id: int, request: Request, usuario: Usuario = Depends(apenas_empresa),
                        db: Session = Depends(get_db)):
    empresa = _empresa(db, usuario)
    colaborador = db.get(Usuario, usuario_id)
    if colaborador is None or colaborador.empresa_id != empresa.id or colaborador.perfil != Perfil.MEMBRO:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Colaborador não encontrado.")
    for a in db.scalars(select(Assinatura).where(Assinatura.usuario_id == colaborador.id,
                                                 Assinatura.empresa_id == empresa.id,
                                                 Assinatura.status.in_(STATUS_VIGENTES))):
        a.status = StatusAssinatura.CANCELADA
        a.cancelada_em = agora()
        cancelar_faturas_pendentes(db, a)
    colaborador.empresa_id = None
    notificar(db, colaborador, TipoNotificacao.PLANO, "Benefício encerrado",
              f"Seu vínculo com o plano corporativo da {empresa.nome_fantasia} foi encerrado. Você pode contratar "
              "um plano individual quando quiser.", link="/app/planos")
    auditoria.registrar(db, "COLABORADOR_REMOVIDO", usuario=usuario, entidade="usuario", entidade_id=colaborador.id,
                        detalhes={"empresa_id": empresa.id}, ip=ip_cliente(request))
    db.commit()
    return {"mensagem": f"{colaborador.nome} foi desvinculado(a) do plano corporativo."}


@router.post("/api/empresa/faturas/gerar", summary="Gerar fatura de adesão dos colaboradores pendentes")
def gerar_fatura_adesao(request: Request, usuario: Usuario = Depends(apenas_empresa), db: Session = Depends(get_db)):
    empresa = _empresa(db, usuario)
    pendentes = assinaturas_da_empresa(db, empresa.id, (StatusAssinatura.PENDENTE_PAGAMENTO,))
    ja_faturadas = set()
    for (assinatura_id,) in db.execute(
            select(ItemFatura.assinatura_id).join(Fatura, Fatura.id == ItemFatura.fatura_id)
            .where(Fatura.empresa_id == empresa.id, Fatura.status.in_((StatusFatura.PENDENTE, StatusFatura.VENCIDA)))):
        ja_faturadas.add(assinatura_id)
    novas = [a for a in pendentes if a.id not in ja_faturadas]
    if not novas:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Não há colaboradores pendentes sem fatura. Verifique as faturas em aberto.")
    fatura = gerar_fatura_corporativa(db, empresa, novas, f"Adesão corporativa - {len(novas)} colaborador(es)",
                                      usuario)
    auditoria.registrar(db, "FATURA_CORPORATIVA_GERADA", usuario=usuario, entidade="fatura", entidade_id=fatura.id,
                        detalhes={"colaboradores": len(novas), "valor": fatura.valor}, ip=ip_cliente(request))
    db.commit()
    return {"fatura_id": fatura.id, "valor": fatura.valor, "colaboradores": len(novas),
            "mensagem": f"Fatura de {brl(fatura.valor)} gerada para {len(novas)} colaborador(es)."}


@router.get("/api/admin/empresas", response_model=list[schemas.EmpresaSaida], summary="Empresas clientes (admin)")
def listar_empresas(q: str | None = None, _: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    consulta = select(Empresa)
    if q:
        consulta = consulta.where(func.lower(Empresa.nome_fantasia).like(f"%{q.strip().lower()}%"))
    return [empresa_saida(db, e) for e in db.scalars(consulta.order_by(Empresa.nome_fantasia))]
