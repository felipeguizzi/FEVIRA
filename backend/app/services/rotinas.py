"""Rotinas automáticas: renovação de assinaturas, inadimplência, lembretes e vencimentos.

Executadas periodicamente por uma thread em segundo plano (ver `iniciar_agendador`) e também
sob demanda pelo administrador (POST /api/admin/rotinas/executar).
"""
from __future__ import annotations

import logging
import threading
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.utils import adicionar_meses, agora, hoje
from ..db import SessionLocal
from ..models import (
    Agendamento,
    Assinatura,
    Fatura,
    StatusAgendamento,
    StatusAssinatura,
    StatusFatura,
    TipoFatura,
    TipoNotificacao,
)
from . import auditoria
from .assinaturas import criar_fatura, gerar_fatura_corporativa
from .notificacoes import notificar
from .pagamentos import cobrar_recorrente

logger = logging.getLogger("fevira.rotinas")


def renovar_assinaturas(db: Session) -> dict:
    """Fecha o ciclo das assinaturas cujo período terminou (renovação/downgrade/cancelamento)."""
    momento = agora()
    vencidas = list(db.scalars(select(Assinatura).where(
        Assinatura.status == StatusAssinatura.ATIVA, Assinatura.fim_periodo_em <= momento)))
    renovadas = canceladas = cobradas = 0
    por_empresa: dict[int, list[Assinatura]] = defaultdict(list)

    for a in vencidas:
        if a.cancelar_no_fim:
            a.status = StatusAssinatura.CANCELADA
            a.cancelada_em = momento
            canceladas += 1
            notificar(db, a.usuario, TipoNotificacao.PLANO, "Assinatura encerrada",
                      f"Seu plano {a.plano.nome} foi encerrado conforme solicitado.", link="/app/planos")
            continue
        if a.proximo_plano_id:
            a.plano_id = a.proximo_plano_id
            a.proximo_plano_id = None
            db.flush()
            db.refresh(a)
        inicio_novo = a.fim_periodo_em
        a.fim_periodo_em = adicionar_meses(inicio_novo, 1)
        renovadas += 1
        if a.empresa_id:
            por_empresa[a.empresa_id].append(a)
            continue
        fatura = criar_fatura(db, TipoFatura.MENSALIDADE, f"Mensalidade plano {a.plano.nome}",
                              [(a, a.plano, f"Plano {a.plano.nome}", a.plano.preco_mensal)],
                              usuario=a.usuario, referencia=inicio_novo)
        if cobrar_recorrente(db, fatura, a.usuario):
            cobradas += 1
            notificar(db, a.usuario, TipoNotificacao.FATURA, "Renovação paga",
                      f"A mensalidade de R$ {fatura.valor:.2f} foi cobrada no seu cartão salvo.", link="/app/faturas")
        else:
            notificar(db, a.usuario, TipoNotificacao.FATURA, "Nova fatura disponível",
                      f"Sua mensalidade de R$ {fatura.valor:.2f} vence em {fatura.vencimento:%d/%m/%Y}.",
                      link=f"/app/pagamento/{fatura.id}")

    for empresa_id, assinaturas in por_empresa.items():
        empresa = assinaturas[0].empresa
        responsavel = next((u for u in empresa.usuarios if u.perfil.value == "EMPRESA"), None)
        fatura = gerar_fatura_corporativa(db, empresa, assinaturas, "Mensalidade corporativa", responsavel)
        if responsavel:
            notificar(db, responsavel, TipoNotificacao.FATURA, "Fatura corporativa disponível",
                      f"Fatura de R$ {fatura.valor:.2f} referente a {len(assinaturas)} colaborador(es).",
                      link=f"/app/pagamento/{fatura.id}")
    return {"renovadas": renovadas, "canceladas": canceladas, "cobradas_automaticamente": cobradas}


def processar_inadimplencia(db: Session) -> dict:
    """Marca faturas vencidas e suspende assinaturas após o prazo de tolerância (RN06)."""
    data_hoje = hoje()
    vencidas = suspensas = 0
    for f in db.scalars(select(Fatura).where(Fatura.status == StatusFatura.PENDENTE, Fatura.vencimento < data_hoje)):
        f.status = StatusFatura.VENCIDA
        vencidas += 1
        if f.usuario:
            notificar(db, f.usuario, TipoNotificacao.FATURA, "Fatura vencida",
                      f"A fatura de R$ {f.valor:.2f} venceu em {f.vencimento:%d/%m/%Y}. Evite a suspensão do plano.",
                      link=f"/app/pagamento/{f.id}", chave=f"fatura-vencida-{f.id}")
    limite = data_hoje - timedelta(days=settings.suspension_grace_days)
    for f in db.scalars(select(Fatura).where(Fatura.status == StatusFatura.VENCIDA, Fatura.vencimento < limite)):
        for item in f.itens:
            a = item.assinatura
            if a.status == StatusAssinatura.ATIVA:
                a.status = StatusAssinatura.SUSPENSA
                a.suspensa_em = agora()
                suspensas += 1
                notificar(db, a.usuario, TipoNotificacao.PLANO, "Assinatura suspensa",
                          "Seu plano foi suspenso por falta de pagamento. A carteirinha fica inválida até a "
                          "regularização.", link="/app/faturas", chave=f"suspensao-{a.id}-{f.id}")
    return {"faturas_vencidas": vencidas, "assinaturas_suspensas": suspensas}


def lembrar_agendamentos(db: Session) -> int:
    """Lembrete 24h antes da consulta/exame."""
    momento = agora()
    total = 0
    for ag in db.scalars(select(Agendamento).where(
            Agendamento.status == StatusAgendamento.AGENDADO, Agendamento.lembrete_enviado.is_(False),
            Agendamento.data_hora > momento, Agendamento.data_hora <= momento + timedelta(hours=24))):
        notificar(db, ag.usuario, TipoNotificacao.AGENDAMENTO, "Lembrete de agendamento",
                  f"Amanhã/hoje: {ag.servico.nome} em {ag.unidade.nome} às {ag.data_hora:%H:%M} "
                  f"({ag.data_hora:%d/%m}). Leve sua carteirinha digital.", link="/app/agendamentos",
                  chave=f"lembrete-{ag.id}")
        ag.lembrete_enviado = True
        total += 1
    return total


def avisar_faturas_a_vencer(db: Session) -> int:
    amanha = hoje() + timedelta(days=1)
    total = 0
    for f in db.scalars(select(Fatura).where(Fatura.status == StatusFatura.PENDENTE, Fatura.vencimento == amanha)):
        if f.usuario and notificar(db, f.usuario, TipoNotificacao.FATURA, "Fatura vence amanhã",
                                   f"A fatura de R$ {f.valor:.2f} ({f.descricao}) vence amanhã.",
                                   link=f"/app/pagamento/{f.id}", chave=f"fatura-a-vencer-{f.id}"):
            total += 1
    return total


def executar_todas(db: Session) -> dict:
    resultado = {
        "renovacoes": renovar_assinaturas(db),
        "inadimplencia": processar_inadimplencia(db),
        "lembretes_enviados": lembrar_agendamentos(db),
        "avisos_vencimento": avisar_faturas_a_vencer(db),
    }
    auditoria.registrar(db, "ROTINAS_EXECUTADAS", detalhes=resultado)
    db.commit()
    return resultado


_parar = threading.Event()


def _loop() -> None:
    while not _parar.wait(settings.scheduler_interval_minutes * 60):
        db = SessionLocal()
        try:
            executar_todas(db)
        except Exception:  # noqa: BLE001 - a rotina nunca deve derrubar o servidor
            logger.exception("Falha ao executar rotinas automáticas")
            db.rollback()
        finally:
            db.close()


def iniciar_agendador() -> None:
    if not settings.scheduler_enabled:
        return
    _parar.clear()
    threading.Thread(target=_loop, name="fevira-rotinas", daemon=True).start()
    logger.info("Agendador de rotinas iniciado (a cada %s min)", settings.scheduler_interval_minutes)


def parar_agendador() -> None:
    _parar.set()
