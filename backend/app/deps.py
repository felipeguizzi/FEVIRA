"""Dependências da API: usuário autenticado e controle de permissões por perfil."""
from __future__ import annotations

from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import Perfil, Usuario

_bearer = HTTPBearer(auto_error=False, description="Token JWT obtido em /api/auth/login")


def usuario_atual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    from .core.security import decodificar_token

    if credenciais is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar.")
    try:
        payload = decodificar_token(credenciais.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sua sessão expirou. Faça login novamente.") from None
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida. Faça login novamente.") from None
    usuario = db.get(Usuario, int(payload["sub"]))
    if usuario is None or not usuario.ativo:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuário inativo ou inexistente.")
    return usuario


def exigir_perfis(*perfis: Perfil) -> Callable[[Usuario], Usuario]:
    """Garante que o usuário autenticado possua um dos perfis informados."""

    def _verificar(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil not in perfis:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Acesso negado: seu perfil não tem permissão para esta funcionalidade.",
            )
        return usuario

    return _verificar


apenas_admin = exigir_perfis(Perfil.ADMIN)
apenas_membro = exigir_perfis(Perfil.MEMBRO)
apenas_empresa = exigir_perfis(Perfil.EMPRESA)
apenas_parceiro = exigir_perfis(Perfil.PARCEIRO)


def ip_cliente(request: Request) -> str | None:
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else None


def usuario_opcional(
    credenciais: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Usuario | None:
    """Retorna o usuário autenticado se houver token válido; caso contrário, None (rotas públicas)."""
    if credenciais is None:
        return None
    try:
        return usuario_atual(credenciais, db)
    except HTTPException:
        return None
