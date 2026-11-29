"""Registro de logs de auditoria (RNF08 / Sprint 07 - histórico de operações)."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import LogAuditoria, Usuario

# Campos que nunca devem ir para o log (LGPD / segurança)
_CAMPOS_SENSIVEIS = {"senha", "nova_senha", "senha_atual", "cpf", "numero_cartao", "cvv", "token"}


def _limpar(detalhes: dict[str, Any] | None) -> dict[str, Any]:
    if not detalhes:
        return {}
    return {k: ("***" if k in _CAMPOS_SENSIVEIS else v) for k, v in detalhes.items()}


def registrar(
    db: Session,
    acao: str,
    usuario: Usuario | int | None = None,
    entidade: str | None = None,
    entidade_id: int | None = None,
    detalhes: dict[str, Any] | None = None,
    ip: str | None = None,
) -> LogAuditoria:
    """Adiciona um log na sessão atual (o commit fica a cargo de quem chamou)."""
    usuario_id = usuario.id if isinstance(usuario, Usuario) else usuario
    log = LogAuditoria(
        usuario_id=usuario_id,
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        detalhes=json.dumps(_limpar(detalhes), ensure_ascii=False, default=str),
        ip=ip,
    )
    db.add(log)
    return log
