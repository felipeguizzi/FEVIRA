"""Segurança: hash de senhas (bcrypt), tokens JWT e criptografia de dados sensíveis."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from .config import settings

ALGORITHM = "HS256"


# ---------------------------------------------------------------- senhas
def hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verificar_senha(senha: str, senha_hash: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode("utf-8"), senha_hash.encode("utf-8"))
    except ValueError:
        return False


def gerar_senha_temporaria() -> str:
    """Senha inicial para colaboradores cadastrados pela empresa (letras + números)."""
    letras = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ"
    numeros = "23456789"
    base = [secrets.choice(letras) for _ in range(6)] + [secrets.choice(numeros) for _ in range(4)]
    secrets.SystemRandom().shuffle(base)
    return "".join(base)


# ---------------------------------------------------------------- JWT
def criar_token(sub: str | int, tipo: str = "access", minutos: int | None = None, **extra: Any) -> str:
    agora = datetime.now(timezone.utc)
    payload = {
        "sub": str(sub),
        "tipo": tipo,
        "iat": agora,
        "exp": agora + timedelta(minutes=minutos or settings.access_token_minutes),
        **extra,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decodificar_token(token: str, tipo: str = "access") -> dict[str, Any]:
    """Decodifica e valida um token. Lança jwt.PyJWTError se inválido/expirado."""
    payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    if payload.get("tipo") != tipo:
        raise jwt.InvalidTokenError("Tipo de token inválido")
    return payload


# ---------------------------------------------------------------- criptografia (LGPD)
def _fernet() -> Fernet:
    chave = settings.data_encryption_key
    if not chave:
        # Deriva uma chave estável a partir da SECRET_KEY quando nenhuma é informada.
        digest = hashlib.sha256(("fevira-data:" + settings.secret_key).encode()).digest()
        chave = base64.urlsafe_b64encode(digest).decode()
    return Fernet(chave.encode() if isinstance(chave, str) else chave)


def criptografar(valor: str | None) -> str | None:
    if valor is None:
        return None
    return _fernet().encrypt(valor.encode("utf-8")).decode("utf-8")


def descriptografar(valor: str | None) -> str | None:
    if not valor:
        return None
    try:
        return _fernet().decrypt(valor.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def hash_busca(valor: str) -> str:
    """Hash determinístico (HMAC-SHA256) para buscar/garantir unicidade sem expor o dado."""
    return hmac.new(settings.secret_key.encode(), valor.encode(), hashlib.sha256).hexdigest()


def assinar(mensagem: str) -> str:
    return hmac.new(settings.payment_webhook_secret.encode(), mensagem.encode(), hashlib.sha256).hexdigest()
