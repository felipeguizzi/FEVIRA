"""Carteirinha digital (RF05): emissão, QR Code assinado e validação pelo parceiro."""
from __future__ import annotations

import secrets

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.security import criar_token, decodificar_token
from ..models import Carteirinha, StatusAssinatura, Unidade, Usuario
from .assinaturas import assinatura_vigente


def _novo_numero(db: Session) -> str:
    while True:
        numero = "FEV" + "".join(secrets.choice("0123456789") for _ in range(13))
        if not db.scalar(select(Carteirinha.id).where(Carteirinha.numero == numero)):
            return numero


def garantir_carteirinha(db: Session, usuario: Usuario) -> Carteirinha:
    carteirinha = db.scalar(select(Carteirinha).where(Carteirinha.usuario_id == usuario.id))
    if carteirinha is None:
        carteirinha = Carteirinha(usuario_id=usuario.id, numero=_novo_numero(db))
        db.add(carteirinha)
        db.flush()
    return carteirinha


def gerar_qr_token(carteirinha: Carteirinha) -> str:
    """Token de curta duração (padrão 10 min) para impedir uso de prints antigos da carteirinha."""
    return criar_token(carteirinha.usuario_id, tipo="carteirinha",
                       minutos=settings.card_token_minutes, num=carteirinha.numero)


def validar_codigo(db: Session, codigo: str, unidade: Unidade | None = None) -> dict:
    """Aceita o token do QR Code ou o número da carteirinha digitado manualmente."""
    codigo = codigo.strip()
    carteirinha: Carteirinha | None = None
    if codigo.upper().startswith("FEV") and len(codigo) == 16:
        carteirinha = db.scalar(select(Carteirinha).where(Carteirinha.numero == codigo.upper()))
    else:
        try:
            payload = decodificar_token(codigo, tipo="carteirinha")
        except jwt.ExpiredSignatureError:
            return {"valida": False, "motivo": "QR Code expirado. Peça ao beneficiário para atualizar a carteirinha."}
        except jwt.PyJWTError:
            return {"valida": False, "motivo": "Código inválido."}
        carteirinha = db.scalar(select(Carteirinha).where(Carteirinha.numero == payload.get("num")))
        if carteirinha and str(carteirinha.usuario_id) != payload.get("sub"):
            carteirinha = None

    if carteirinha is None:
        return {"valida": False, "motivo": "Carteirinha não encontrada."}
    usuario = carteirinha.usuario
    base = {"titular": usuario.nome, "numero": carteirinha.numero, "usuario_id": usuario.id}
    if not usuario.ativo:
        return {**base, "valida": False, "motivo": "Beneficiário inativo."}
    assinatura = assinatura_vigente(db, usuario.id)
    if assinatura is None or assinatura.status != StatusAssinatura.ATIVA:
        motivo = "Assinatura suspensa por falta de pagamento." if (
            assinatura and assinatura.status == StatusAssinatura.SUSPENSA) else "Beneficiário sem plano ativo."
        return {**base, "valida": False, "motivo": motivo}
    cobre = None
    if unidade is not None:
        cobre = assinatura.plano.nivel >= unidade.nivel_rede
    resultado = {**base, "valida": True, "plano": assinatura.plano.nome, "cobre_esta_unidade": cobre,
                 "motivo": "Carteirinha válida."}
    if cobre is False:
        resultado["valida"] = False
        resultado["motivo"] = f"O plano {assinatura.plano.nome} não cobre esta unidade."
    return resultado
