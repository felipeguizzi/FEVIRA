"""Assinaturas (RF04), faturas e pagamentos (RF09 / UC06 / UC10) e carteirinha digital (RF05 / UC05)."""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..core.config import settings
from ..core.security import descriptografar
from ..core.utils import mascarar_cpf
from ..db import get_db
from ..deps import apenas_membro, exigir_perfis, ip_cliente, usuario_atual
from ..models import (
    Fatura,
    MetodoPagamento,
    MetodoPagamentoTipo,
    Pagamento,
    Perfil,
    StatusAssinatura,
    StatusFatura,
    StatusPagamento,
    TipoFatura,
    Usuario,
)
from ..services import assinaturas as svc
from ..services import auditoria
from ..services.carteirinha import garantir_carteirinha, gerar_qr_token
from ..services.pagamentos import (
    assinatura_webhook,
    confirmar_transacao,
    gerar_pix,
    pagar_com_cartao,
)

router = APIRouter(tags=["Assinaturas e pagamentos"])
membro_ou_empresa = exigir_perfis(Perfil.MEMBRO, Perfil.EMPRESA)


def _assinatura_saida(db: Session, a) -> schemas.AssinaturaSaida:
    from .planos import _saida as plano_saida

    return schemas.AssinaturaSaida(
        id=a.id, status=a.status, plano=plano_saida(db, a.plano),
        proximo_plano=plano_saida(db, a.proximo_plano) if a.proximo_plano else None,
        inicio_em=a.inicio_em, fim_periodo_em=a.fim_periodo_em, cancelar_no_fim=a.cancelar_no_fim,
        empresa_id=a.empresa_id, criado_em=a.criado_em,
    )


# ================================================================ assinatura
@router.get("/api/assinaturas/minha", summary="Minha assinatura e uso do mês")
def minha_assinatura(usuario: Usuario = Depends(apenas_membro), db: Session = Depends(get_db)):
    a = svc.assinatura_vigente(db, usuario.id)
    if a is None:
        return {"assinatura": None, "cotas": [], "fatura_pendente_id": None}
    pendente = db.scalar(
        select(Fatura.id).where(Fatura.usuario_id == usuario.id, Fatura.empresa_id.is_(None),
                                Fatura.status.in_((StatusFatura.PENDENTE, StatusFatura.VENCIDA)))
        .order_by(Fatura.vencimento))
    return {
        "assinatura": _assinatura_saida(db, a),
        "cotas": svc.cotas_do_mes(db, usuario.id, a.plano),
        "fatura_pendente_id": pendente,
        "administrada_pela_empresa": a.empresa.nome_fantasia if a.empresa else None,
    }


@router.post("/api/assinaturas", status_code=201, summary="Contratar plano")
def contratar(dados: schemas.ContratarPlano, request: Request, usuario: Usuario = Depends(apenas_membro),
              db: Session = Depends(get_db)):
    plano = svc.plano_ativo_ou_erro(db, dados.plano_id)
    assinatura, fatura = svc.contratar(db, usuario, plano)
    auditoria.registrar(db, "ASSINATURA_CRIADA", usuario=usuario, entidade="assinatura", entidade_id=assinatura.id,
                        detalhes={"plano": plano.nome, "fatura_id": fatura.id}, ip=ip_cliente(request))
    db.commit()
    return {"assinatura": _assinatura_saida(db, assinatura), "fatura_id": fatura.id,
            "mensagem": f"Plano {plano.nome} reservado. Pague a fatura para ativar."}


@router.post("/api/assinaturas/alterar", response_model=schemas.AlteracaoPlanoSaida,
             summary="Upgrade ou downgrade de plano")
def alterar(dados: schemas.AlterarPlano, request: Request, usuario: Usuario = Depends(apenas_membro),
            db: Session = Depends(get_db)):
    plano = svc.plano_ativo_ou_erro(db, dados.plano_id)
    resultado = svc.alterar_plano(db, usuario, plano)
    assinatura = svc.assinatura_vigente(db, usuario.id)
    auditoria.registrar(db, f"PLANO_{resultado['tipo']}", usuario=usuario, entidade="assinatura",
                        entidade_id=assinatura.id, detalhes={"plano_destino": plano.nome, "valor": resultado["valor"]},
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(assinatura)
    return {**resultado, "assinatura": _assinatura_saida(db, assinatura)}


@router.post("/api/assinaturas/cancelar", summary="Cancelar assinatura (vale até o fim do período pago)")
def cancelar(request: Request, usuario: Usuario = Depends(apenas_membro), db: Session = Depends(get_db)):
    a = svc.cancelar(db, usuario)
    auditoria.registrar(db, "ASSINATURA_CANCELADA", usuario=usuario, entidade="assinatura", entidade_id=a.id,
                        detalhes={"imediato": a.status == StatusAssinatura.CANCELADA}, ip=ip_cliente(request))
    db.commit()
    if a.status == StatusAssinatura.CANCELADA:
        return {"mensagem": "Assinatura cancelada.", "assinatura": None}
    return {"mensagem": f"Cancelamento agendado. Seu plano continua válido até {a.fim_periodo_em:%d/%m/%Y}.",
            "assinatura": _assinatura_saida(db, a)}


@router.post("/api/assinaturas/reativar", summary="Desfazer cancelamento agendado")
def reativar(request: Request, usuario: Usuario = Depends(apenas_membro), db: Session = Depends(get_db)):
    a = svc.reativar(db, usuario)
    auditoria.registrar(db, "ASSINATURA_REATIVADA", usuario=usuario, entidade="assinatura", entidade_id=a.id,
                        ip=ip_cliente(request))
    db.commit()
    return {"mensagem": "Cancelamento desfeito. Sua assinatura continuará sendo renovada.",
            "assinatura": _assinatura_saida(db, a)}


@router.get("/api/cotas", response_model=list[schemas.CotaUso], summary="Uso das cotas do mês")
def cotas(referencia: date | None = Query(None, description="Qualquer dia do mês desejado (padrão: mês atual)"),
          usuario: Usuario = Depends(apenas_membro), db: Session = Depends(get_db)):
    a = svc.assinatura_vigente(db, usuario.id)
    if a is None:
        return []
    ref = datetime.combine(referencia, datetime.min.time()) if referencia else None
    return svc.cotas_do_mes(db, usuario.id, a.plano, ref)


# ================================================================ faturas
def _pode_ver(usuario: Usuario, fatura: Fatura) -> bool:
    if usuario.perfil == Perfil.ADMIN:
        return True
    if usuario.perfil == Perfil.EMPRESA:
        return fatura.empresa_id == usuario.empresa_id
    return fatura.usuario_id == usuario.id and fatura.empresa_id is None


def _fatura_ou_404(db: Session, fatura_id: int, usuario: Usuario) -> Fatura:
    fatura = db.get(Fatura, fatura_id)
    if fatura is None or not _pode_ver(usuario, fatura):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fatura não encontrada.")
    return fatura


@router.get("/api/faturas", response_model=schemas.PaginaFaturas, summary="Faturas (com filtros)")
def listar_faturas(
    status_: StatusFatura | None = Query(None, alias="status"),
    tipo: TipoFatura | None = None,
    inicio: date | None = Query(None, description="Vencimento a partir de"),
    fim: date | None = Query(None, description="Vencimento até"),
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    usuario: Usuario = Depends(usuario_atual),
    db: Session = Depends(get_db),
):
    consulta = select(Fatura)
    if usuario.perfil == Perfil.EMPRESA:
        consulta = consulta.where(Fatura.empresa_id == usuario.empresa_id)
    elif usuario.perfil == Perfil.MEMBRO:
        consulta = consulta.where(Fatura.usuario_id == usuario.id, Fatura.empresa_id.is_(None))
    elif usuario.perfil != Perfil.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso negado.")
    if status_:
        consulta = consulta.where(Fatura.status == status_)
    if tipo:
        consulta = consulta.where(Fatura.tipo == tipo)
    if inicio:
        consulta = consulta.where(Fatura.vencimento >= inicio)
    if fim:
        consulta = consulta.where(Fatura.vencimento <= fim)
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    itens = db.scalars(consulta.order_by(Fatura.vencimento.desc(), Fatura.id.desc())
                       .offset((pagina - 1) * por_pagina).limit(por_pagina))
    return {"total": total, "itens": list(itens)}


@router.get("/api/faturas/{fatura_id}", summary="Detalhar fatura (com itens e pagamentos)")
def detalhar_fatura(fatura_id: int, usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    f = _fatura_ou_404(db, fatura_id, usuario)
    return {
        **schemas.FaturaSaida.model_validate(f).model_dump(),
        "itens": [{"descricao": i.descricao, "valor": i.valor, "plano": i.plano.nome} for i in f.itens],
        "pode_pagar": usuario.perfil in (Perfil.MEMBRO, Perfil.EMPRESA)
        and f.status in (StatusFatura.PENDENTE, StatusFatura.VENCIDA),
        "sandbox": True,
    }


@router.post("/api/faturas/{fatura_id}/pagar", response_model=schemas.PagamentoSaida,
             summary="Pagar fatura com cartão ou PIX")
def pagar(fatura_id: int, dados: schemas.PagarFatura, request: Request,
          usuario: Usuario = Depends(membro_ou_empresa), db: Session = Depends(get_db)):
    fatura = _fatura_ou_404(db, fatura_id, usuario)
    if dados.metodo == MetodoPagamentoTipo.PIX:
        pagamento = gerar_pix(db, fatura)
    else:
        pagamento = pagar_com_cartao(db, fatura, usuario, dados.numero_cartao, dados.nome_titular, dados.validade,
                                     dados.cvv, dados.salvar_para_recorrencia, dados.metodo_salvo_id)
    auditoria.registrar(db, f"PAGAMENTO_{pagamento.status.value}", usuario=usuario, entidade="fatura",
                        entidade_id=fatura.id, detalhes={"metodo": dados.metodo.value, "valor": fatura.valor,
                                                         "transacao": pagamento.transacao_id},
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(pagamento)
    return pagamento


@router.post("/api/pagamentos/{pagamento_id}/confirmar-sandbox", response_model=schemas.PagamentoSaida,
             summary="Sandbox: simula o aviso do banco confirmando um PIX")
def confirmar_pix_sandbox(pagamento_id: int, request: Request, usuario: Usuario = Depends(membro_ou_empresa),
                          db: Session = Depends(get_db)):
    if settings.environment == "production":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Recurso indisponível.")
    pagamento = db.get(Pagamento, pagamento_id)
    if pagamento is None or not _pode_ver(usuario, pagamento.fatura):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pagamento não encontrado.")
    if pagamento.metodo != MetodoPagamentoTipo.PIX:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Apenas pagamentos PIX aguardam confirmação.")
    confirmar_transacao(db, pagamento.transacao_id, aprovado=True)
    auditoria.registrar(db, "PIX_CONFIRMADO", usuario=usuario, entidade="fatura", entidade_id=pagamento.fatura_id,
                        ip=ip_cliente(request))
    db.commit()
    db.refresh(pagamento)
    return pagamento


@router.post("/api/pagamentos/webhook", response_model=schemas.Mensagem,
             summary="Webhook do gateway de pagamento (assinatura HMAC)")
def webhook(dados: schemas.WebhookPagamento, request: Request, db: Session = Depends(get_db)):
    esperado = assinatura_webhook(dados.transacao_id, dados.status.value)
    if dados.assinatura != esperado:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Assinatura do webhook inválida.")
    pagamento = confirmar_transacao(db, dados.transacao_id, dados.status == StatusPagamento.APROVADO)
    auditoria.registrar(db, "WEBHOOK_PAGAMENTO", entidade="fatura", entidade_id=pagamento.fatura_id,
                        detalhes={"status": dados.status.value}, ip=ip_cliente(request))
    db.commit()
    return {"mensagem": "Notificação processada."}


@router.get("/api/metodos-pagamento", response_model=list[schemas.MetodoPagamentoSaida],
            summary="Cartões salvos para cobrança recorrente")
def metodos(usuario: Usuario = Depends(membro_ou_empresa), db: Session = Depends(get_db)):
    return list(db.scalars(select(MetodoPagamento).where(MetodoPagamento.usuario_id == usuario.id)
                           .order_by(MetodoPagamento.padrao.desc(), MetodoPagamento.id.desc())))


@router.delete("/api/metodos-pagamento/{metodo_id}", response_model=schemas.Mensagem, summary="Remover cartão salvo")
def remover_metodo(metodo_id: int, request: Request, usuario: Usuario = Depends(membro_ou_empresa),
                   db: Session = Depends(get_db)):
    metodo = db.get(MetodoPagamento, metodo_id)
    if metodo is None or metodo.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cartão não encontrado.")
    era_padrao = metodo.padrao
    db.delete(metodo)
    db.flush()
    if era_padrao:
        outro = db.scalar(select(MetodoPagamento).where(MetodoPagamento.usuario_id == usuario.id)
                          .order_by(MetodoPagamento.id.desc()))
        if outro:
            outro.padrao = True
    auditoria.registrar(db, "CARTAO_REMOVIDO", usuario=usuario, entidade="metodo_pagamento", entidade_id=metodo_id,
                        ip=ip_cliente(request))
    db.commit()
    return {"mensagem": "Cartão removido."}


# ================================================================ carteirinha
@router.get("/api/carteirinha", response_model=schemas.CarteirinhaSaida, summary="Minha carteirinha digital")
def carteirinha(usuario: Usuario = Depends(apenas_membro), db: Session = Depends(get_db)):
    a = svc.assinatura_vigente(db, usuario.id)
    if a is None or a.status == StatusAssinatura.PENDENTE_PAGAMENTO:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "A carteirinha é emitida após a ativação do plano (pagamento da primeira fatura).")
    c = garantir_carteirinha(db, usuario)
    db.commit()
    valida = a.status == StatusAssinatura.ATIVA
    return schemas.CarteirinhaSaida(
        numero=c.numero, titular=usuario.nome, cpf_mascarado=mascarar_cpf(descriptografar(usuario.cpf_criptografado)),
        plano=a.plano.nome, nivel=a.plano.nivel, status_assinatura=a.status, valida=valida,
        valida_ate=a.fim_periodo_em, empresa=a.empresa.nome_fantasia if a.empresa else None, emitida_em=c.emitida_em,
        qr_token=gerar_qr_token(c) if valida else None, qr_expira_em_segundos=settings.card_token_minutes * 60,
    )
