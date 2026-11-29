"""Regras de agendamento de consultas e exames (RF07 / RN03 / RN04)."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.utils import agora
from ..models import (
    Agendamento,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    TipoNotificacao,
    TipoUtilizacao,
    Unidade,
    Usuario,
    Utilizacao,
)
from .assinaturas import assinatura_vigente, limite_da_categoria, uso_no_mes
from .notificacoes import notificar

ANTECEDENCIA_MINIMA_HORAS = 1
ANTECEDENCIA_MAXIMA_DIAS = 60
CANCELAMENTO_MINIMO_HORAS = 2
DOMINGO = 6


def _422(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, msg)


def unidade_abre(unidade: Unidade, momento: datetime) -> bool:
    if momento.weekday() == DOMINGO and not unidade.pronto_socorro_24h:
        return False
    return unidade.hora_abertura <= momento.hour < unidade.hora_fechamento


def ocupacao(db: Session, unidade_id: int, momento: datetime) -> int:
    return db.scalar(select(func.count(Agendamento.id)).where(
        Agendamento.unidade_id == unidade_id,
        Agendamento.data_hora == momento,
        Agendamento.status == StatusAgendamento.AGENDADO,
    )) or 0


def horarios_disponiveis(db: Session, unidade: Unidade, dia: datetime) -> list[dict]:
    inicio = dia.replace(hour=0, minute=0, second=0, microsecond=0)
    fim = inicio + timedelta(days=1)
    ocupados = dict(db.execute(
        select(Agendamento.data_hora, func.count(Agendamento.id))
        .where(Agendamento.unidade_id == unidade.id, Agendamento.status == StatusAgendamento.AGENDADO,
               Agendamento.data_hora >= inicio, Agendamento.data_hora < fim)
        .group_by(Agendamento.data_hora)
    ).all())
    limite_min = agora() + timedelta(hours=ANTECEDENCIA_MINIMA_HORAS)
    horarios = []
    for hora in range(unidade.hora_abertura, unidade.hora_fechamento):
        momento = inicio.replace(hour=hora)
        if momento < limite_min or not unidade_abre(unidade, momento):
            continue
        vagas = unidade.capacidade_por_horario - ocupados.get(momento, 0)
        if vagas > 0:
            horarios.append({"data_hora": momento, "vagas": vagas})
    return horarios


def criar_agendamento(
    db: Session, usuario: Usuario, unidade: Unidade, servico: Servico, data_hora: datetime, observacoes: str
) -> Agendamento:
    assinatura = assinatura_vigente(db, usuario.id)
    if assinatura is None or assinatura.status == StatusAssinatura.PENDENTE_PAGAMENTO:
        raise _422("Você precisa de um plano ativo para agendar. Contrate ou pague sua fatura de adesão.")
    if assinatura.status == StatusAssinatura.SUSPENSA:
        raise _422("Sua assinatura está suspensa por falta de pagamento. Regularize para agendar.")
    plano = assinatura.plano
    if not unidade.ativo:
        raise _422("Esta unidade não está disponível para agendamentos no momento.")
    if unidade.nivel_rede > plano.nivel:
        raise _422(f"O plano {plano.nome} não cobre esta unidade. Faça upgrade para ter acesso.")
    if servico not in unidade.servicos:
        raise _422("Este serviço não é oferecido por esta unidade.")

    agora_ = agora()
    if data_hora < agora_ + timedelta(hours=ANTECEDENCIA_MINIMA_HORAS):
        raise _422(f"Agende com pelo menos {ANTECEDENCIA_MINIMA_HORAS} hora de antecedência.")
    if data_hora > agora_ + timedelta(days=ANTECEDENCIA_MAXIMA_DIAS):
        raise _422(f"Agendamentos podem ser feitos com até {ANTECEDENCIA_MAXIMA_DIAS} dias de antecedência.")
    if not unidade_abre(unidade, data_hora):
        raise _422(
            f"Horário fora do funcionamento da unidade ({unidade.hora_abertura:02d}h às "
            f"{unidade.hora_fechamento:02d}h{', exceto domingos' if not unidade.pronto_socorro_24h else ''})."
        )
    if assinatura.cancelar_no_fim and assinatura.fim_periodo_em and data_hora >= assinatura.fim_periodo_em:
        raise _422("Sua assinatura será encerrada antes desta data. Escolha uma data anterior ou reative o plano.")

    conflito = db.scalar(select(Agendamento.id).where(
        Agendamento.usuario_id == usuario.id, Agendamento.data_hora == data_hora,
        Agendamento.status == StatusAgendamento.AGENDADO))
    if conflito:
        raise HTTPException(status.HTTP_409_CONFLICT, "Você já possui um agendamento neste mesmo horário.")
    if ocupacao(db, unidade.id, data_hora) >= unidade.capacidade_por_horario:
        raise HTTPException(status.HTTP_409_CONFLICT, "Não há mais vagas neste horário. Escolha outro horário.")

    limite = limite_da_categoria(plano, servico.categoria)
    if limite is not None:
        usados = uso_no_mes(db, usuario.id, servico.categoria, data_hora)
        if usados >= limite:
            nome = "consultas" if servico.categoria.value == "CONSULTA" else "exames"
            raise _422(f"Você atingiu o limite de {limite} {nome} do plano {plano.nome} neste mês.")

    agendamento = Agendamento(usuario_id=usuario.id, unidade_id=unidade.id, servico_id=servico.id,
                              data_hora=data_hora, status=StatusAgendamento.AGENDADO, observacoes=observacoes)
    db.add(agendamento)
    db.flush()
    notificar(db, usuario, TipoNotificacao.AGENDAMENTO, "Agendamento confirmado",
              f"{servico.nome} em {unidade.nome} no dia {data_hora:%d/%m/%Y às %H:%M}.",
              link="/app/agendamentos")
    return agendamento


def pode_cancelar(agendamento: Agendamento) -> bool:
    return (agendamento.status == StatusAgendamento.AGENDADO
            and agendamento.data_hora - agora() >= timedelta(hours=CANCELAMENTO_MINIMO_HORAS))


def cancelar_agendamento(db: Session, agendamento: Agendamento, por_unidade: bool = False) -> Agendamento:
    if agendamento.status != StatusAgendamento.AGENDADO:
        raise _422("Somente agendamentos em aberto podem ser cancelados.")
    if not por_unidade and not pode_cancelar(agendamento):
        raise _422(f"O cancelamento deve ser feito com pelo menos {CANCELAMENTO_MINIMO_HORAS} horas de antecedência.")
    agendamento.status = StatusAgendamento.CANCELADO
    agendamento.cancelado_em = agora()
    quem = "pela unidade" if por_unidade else "por você"
    notificar(db, agendamento.usuario, TipoNotificacao.AGENDAMENTO, "Agendamento cancelado",
              f"{agendamento.servico.nome} em {agendamento.unidade.nome} ({agendamento.data_hora:%d/%m/%Y %H:%M}) "
              f"foi cancelado {quem}. A cota do mês foi devolvida.", link="/app/agendamentos")
    return agendamento


def concluir_agendamento(db: Session, agendamento: Agendamento, novo_status: StatusAgendamento,
                         registrado_por: Usuario) -> Agendamento:
    if agendamento.status != StatusAgendamento.AGENDADO:
        raise _422("Este agendamento já foi finalizado ou cancelado.")
    if agendamento.data_hora > agora() + timedelta(minutes=30):
        raise _422("O atendimento só pode ser finalizado a partir do horário agendado.")
    agendamento.status = novo_status
    agendamento.concluido_em = agora()
    if novo_status == StatusAgendamento.REALIZADO:
        tipo = TipoUtilizacao.CONSULTA if agendamento.servico.categoria.value == "CONSULTA" else TipoUtilizacao.EXAME
        db.add(Utilizacao(usuario_id=agendamento.usuario_id, unidade_id=agendamento.unidade_id,
                          agendamento_id=agendamento.id, tipo=tipo, descricao=agendamento.servico.nome,
                          data=agendamento.data_hora, registrado_por_id=registrado_por.id))
        notificar(db, agendamento.usuario, TipoNotificacao.AGENDAMENTO, "Como foi seu atendimento?",
                  f"Avalie o atendimento de {agendamento.servico.nome} em {agendamento.unidade.nome}.",
                  link="/app/agendamentos", email=False)
    db.flush()
    return agendamento
