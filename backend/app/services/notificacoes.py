"""Notificações no aplicativo e por e-mail (RF11)."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import Notificacao, TipoNotificacao, Usuario

logger = logging.getLogger("fevira.notificacoes")


def enviar_email(destinatario: str, assunto: str, corpo: str) -> bool:
    """Envia e-mail via SMTP quando configurado; caso contrário registra no log do servidor."""
    if not settings.smtp_host:
        logger.info("[e-mail] para=%s assunto=%s", destinatario, assunto)
        return False
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = destinatario
    msg["Subject"] = f"Fevira - {assunto}"
    msg.set_content(corpo)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:  # falha de e-mail não interrompe o fluxo
        logger.warning("Falha ao enviar e-mail para %s: %s", destinatario, exc)
        return False


def notificar(
    db: Session,
    usuario: Usuario,
    tipo: TipoNotificacao,
    titulo: str,
    mensagem: str,
    link: str | None = None,
    chave: str | None = None,
    email: bool = True,
) -> Notificacao | None:
    """Cria a notificação (sem duplicar quando `chave` já existe) e envia e-mail opcional."""
    if chave and db.scalar(select(Notificacao.id).where(Notificacao.chave == chave)):
        return None
    notificacao = Notificacao(
        usuario_id=usuario.id, tipo=tipo, titulo=titulo, mensagem=mensagem, link=link, chave=chave
    )
    db.add(notificacao)
    db.flush()
    if email and usuario.ativo:
        enviar_email(usuario.email, titulo, mensagem)
    return notificacao
