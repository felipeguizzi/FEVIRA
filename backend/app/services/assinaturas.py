"""Regras de negócio de planos, assinaturas, cotas de uso e plano corporativo."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.utils import adicionar_meses, agora, brl, competencia, dinheiro, hoje
from ..models import (
    Agendamento,
    Assinatura,
    CategoriaServico,
    Empresa,
    Fatura,
    ItemFatura,
    Plano,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    StatusFatura,
    TipoFatura,
    TipoNotificacao,
    Usuario,
)
from .notificacoes import notificar

STATUS_VIGENTES = (
    StatusAssinatura.PENDENTE_PAGAMENTO,
    StatusAssinatura.ATIVA,
    StatusAssinatura.SUSPENSA,
)
STATUS_QUE_CONSOMEM_COTA = (
    StatusAgendamento.AGENDADO,
    StatusAgendamento.REALIZADO,
    StatusAgendamento.FALTOU,
)


def erro(mensagem: str, codigo: int = status.HTTP_422_UNPROCESSABLE_CONTENT) -> HTTPException:
    return HTTPException(codigo, mensagem)


# ------------------------------------------------------------------ consultas
def assinatura_vigente(db: Session, usuario_id: int) -> Assinatura | None:
    """Assinatura atual do usuário (pendente, ativa ou suspensa). No máximo uma por usuário."""
    return db.scalar(
        select(Assinatura)
        .where(Assinatura.usuario_id == usuario_id, Assinatura.status.in_(STATUS_VIGENTES))
        .order_by(Assinatura.id.desc())
    )


def plano_ativo_ou_erro(db: Session, plano_id: int) -> Plano:
    plano = db.get(Plano, plano_id)
    if plano is None or not plano.ativo:
        raise erro("Plano não encontrado ou indisponível.", status.HTTP_404_NOT_FOUND)
    return plano


def limite_da_categoria(plano: Plano, categoria: CategoriaServico) -> int | None:
    return plano.limite_consultas_mes if categoria == CategoriaServico.CONSULTA else plano.limite_exames_mes


def uso_no_mes(db: Session, usuario_id: int, categoria: CategoriaServico, referencia: datetime) -> int:
    """Quantidade de agendamentos que consomem cota no mês de referência (RN04)."""
    inicio = referencia.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    fim = adicionar_meses(inicio, 1)
    return db.scalar(
        select(func.count(Agendamento.id))
        .join(Servico, Servico.id == Agendamento.servico_id)
        .where(
            Agendamento.usuario_id == usuario_id,
            Servico.categoria == categoria,
            Agendamento.status.in_(STATUS_QUE_CONSOMEM_COTA),
            Agendamento.data_hora >= inicio,
            Agendamento.data_hora < fim,
        )
    ) or 0


def cotas_do_mes(db: Session, usuario_id: int, plano: Plano, referencia: datetime | None = None) -> list[dict]:
    ref = referencia or agora()
    resultado = []
    for categoria in (CategoriaServico.CONSULTA, CategoriaServico.EXAME):
        usados = uso_no_mes(db, usuario_id, categoria, ref)
        limite = limite_da_categoria(plano, categoria)
        resultado.append({
            "categoria": categoria,
            "usados": usados,
            "limite": limite,
            "restantes": None if limite is None else max(limite - usados, 0),
        })
    return resultado


# ------------------------------------------------------------------ faturas
def criar_fatura(
    db: Session,
    tipo: TipoFatura,
    descricao: str,
    itens: list[tuple[Assinatura, Plano, str, float]],
    usuario: Usuario | None = None,
    empresa: Empresa | None = None,
    referencia: datetime | None = None,
    valor_total: float | None = None,
) -> Fatura:
    ref = referencia or agora()
    total = dinheiro(valor_total if valor_total is not None else sum(v for *_, v in itens))
    fatura = Fatura(
        usuario_id=usuario.id if usuario else None,
        empresa_id=empresa.id if empresa else None,
        tipo=tipo,
        descricao=descricao,
        competencia=competencia(ref),
        valor=total,
        vencimento=hoje() + timedelta(days=settings.invoice_due_days),
        status=StatusFatura.PENDENTE,
    )
    for assinatura, plano, desc, valor in itens:
        fatura.itens.append(
            ItemFatura(assinatura_id=assinatura.id, plano_id=plano.id, descricao=desc, valor=dinheiro(valor))
        )
    db.add(fatura)
    db.flush()
    return fatura


def cancelar_faturas_pendentes(db: Session, assinatura: Assinatura, tipo: TipoFatura | None = None) -> None:
    consulta = (
        select(Fatura)
        .join(ItemFatura, ItemFatura.fatura_id == Fatura.id)
        .where(
            ItemFatura.assinatura_id == assinatura.id,
            Fatura.status.in_((StatusFatura.PENDENTE, StatusFatura.VENCIDA)),
            Fatura.tipo != TipoFatura.CORPORATIVA,
        )
    )
    if tipo:
        consulta = consulta.where(Fatura.tipo == tipo)
    for fatura in db.scalars(consulta).unique():
        fatura.status = StatusFatura.CANCELADA


# ------------------------------------------------------------------ fluxo individual
def contratar(db: Session, usuario: Usuario, plano: Plano) -> tuple[Assinatura, Fatura]:
    """UC01/UC06 - Contratação: cria assinatura pendente + primeira fatura (RN05)."""
    if usuario.empresa_id:
        raise erro("Seu plano é administrado pela sua empresa. Fale com o RH para alterações.")
    atual = assinatura_vigente(db, usuario.id)
    if atual and atual.status != StatusAssinatura.PENDENTE_PAGAMENTO:
        raise erro("Você já possui uma assinatura. Use a opção de alterar plano (upgrade/downgrade).",
                   status.HTTP_409_CONFLICT)
    if atual:  # troca de plano antes do primeiro pagamento: substitui a pendente
        atual.status = StatusAssinatura.CANCELADA
        atual.cancelada_em = agora()
        cancelar_faturas_pendentes(db, atual)

    assinatura = Assinatura(usuario_id=usuario.id, plano_id=plano.id, status=StatusAssinatura.PENDENTE_PAGAMENTO)
    db.add(assinatura)
    db.flush()
    fatura = criar_fatura(
        db,
        TipoFatura.MENSALIDADE,
        f"Mensalidade plano {plano.nome} - adesão",
        [(assinatura, plano, f"Plano {plano.nome} (1º mês)", plano.preco_mensal)],
        usuario=usuario,
    )
    notificar(
        db, usuario, TipoNotificacao.FATURA, "Fatura gerada",
        f"Sua adesão ao plano {plano.nome} foi registrada. Pague a fatura de {brl(plano.preco_mensal)} "
        f"para ativar sua carteirinha.", link=f"/app/pagamento/{fatura.id}",
    )
    return assinatura, fatura


def valor_upgrade(atual: Plano, novo: Plano, fim_periodo: datetime | None) -> float:
    """Diferença proporcional aos dias restantes do período atual (pró-rata, base 30 dias)."""
    if not fim_periodo:
        return dinheiro(novo.preco_mensal - atual.preco_mensal)
    dias_restantes = max((fim_periodo - agora()).total_seconds() / 86400, 0)
    dias_restantes = min(dias_restantes, 30)
    return dinheiro((novo.preco_mensal - atual.preco_mensal) * dias_restantes / 30)


def alterar_plano(db: Session, usuario: Usuario, novo: Plano) -> dict:
    """RF04 - Upgrade imediato (com cobrança pró-rata) ou downgrade no próximo ciclo."""
    if usuario.empresa_id:
        raise erro("Seu plano é administrado pela sua empresa. Fale com o RH para alterações.")
    assinatura = assinatura_vigente(db, usuario.id)
    if assinatura is None:
        raise erro("Você ainda não possui assinatura. Contrate um plano primeiro.", status.HTTP_404_NOT_FOUND)
    if assinatura.status == StatusAssinatura.PENDENTE_PAGAMENTO:
        raise erro("Sua assinatura aguarda o primeiro pagamento. Para trocar de plano, contrate o novo plano.")
    if assinatura.status == StatusAssinatura.SUSPENSA:
        raise erro("Sua assinatura está suspensa por falta de pagamento. Regularize a fatura em aberto.")
    atual = assinatura.plano

    if novo.id == atual.id:
        if assinatura.proximo_plano_id:
            assinatura.proximo_plano_id = None
            return {"tipo": "DOWNGRADE_CANCELADO", "mensagem": "Mudança de plano agendada foi cancelada.",
                    "fatura_id": None, "valor": None}
        raise erro("Você já está neste plano.")

    if novo.nivel > atual.nivel or (novo.nivel == atual.nivel and novo.preco_mensal > atual.preco_mensal):
        cancelar_faturas_pendentes(db, assinatura, TipoFatura.UPGRADE)
        valor = valor_upgrade(atual, novo, assinatura.fim_periodo_em)
        if valor < 1:
            assinatura.plano_id = novo.id
            assinatura.proximo_plano_id = None
            db.flush()
            return {"tipo": "UPGRADE", "valor": 0.0, "fatura_id": None,
                    "mensagem": f"Upgrade para {novo.nome} aplicado imediatamente, sem custo adicional."}
        fatura = criar_fatura(
            db, TipoFatura.UPGRADE, f"Upgrade {atual.nome} → {novo.nome} (proporcional)",
            [(assinatura, novo, f"Diferença proporcional {atual.nome} → {novo.nome}", valor)],
            usuario=usuario,
        )
        return {"tipo": "UPGRADE", "valor": valor, "fatura_id": fatura.id,
                "mensagem": f"Pague a diferença proporcional de {brl(valor)} para liberar o plano {novo.nome} agora."}

    # downgrade
    cancelar_faturas_pendentes(db, assinatura, TipoFatura.UPGRADE)
    assinatura.proximo_plano_id = novo.id
    data = assinatura.fim_periodo_em.strftime("%d/%m/%Y") if assinatura.fim_periodo_em else "próximo ciclo"
    return {"tipo": "DOWNGRADE", "valor": None, "fatura_id": None,
            "mensagem": f"A mudança para o plano {novo.nome} será aplicada na renovação ({data})."}


def cancelar(db: Session, usuario: Usuario) -> Assinatura:
    if usuario.empresa_id:
        raise erro("Seu plano é administrado pela sua empresa. Fale com o RH para cancelar.")
    assinatura = assinatura_vigente(db, usuario.id)
    if assinatura is None:
        raise erro("Você não possui assinatura vigente.", status.HTTP_404_NOT_FOUND)
    if assinatura.status in (StatusAssinatura.PENDENTE_PAGAMENTO, StatusAssinatura.SUSPENSA):
        assinatura.status = StatusAssinatura.CANCELADA
        assinatura.cancelada_em = agora()
        cancelar_faturas_pendentes(db, assinatura)
    else:
        assinatura.cancelar_no_fim = True
        assinatura.proximo_plano_id = None
    return assinatura


def reativar(db: Session, usuario: Usuario) -> Assinatura:
    assinatura = assinatura_vigente(db, usuario.id)
    if assinatura is None or not assinatura.cancelar_no_fim:
        raise erro("Não há cancelamento agendado para desfazer.")
    assinatura.cancelar_no_fim = False
    return assinatura


# ------------------------------------------------------------------ plano corporativo (RN09)
def desconto_volume(quantidade: int) -> int:
    if quantidade >= 50:
        return 15
    if quantidade >= 10:
        return 10
    return 0


def assinaturas_da_empresa(db: Session, empresa_id: int, status_: tuple = STATUS_VIGENTES) -> list[Assinatura]:
    return list(db.scalars(
        select(Assinatura).where(Assinatura.empresa_id == empresa_id, Assinatura.status.in_(status_))
    ))


def gerar_fatura_corporativa(
    db: Session, empresa: Empresa, assinaturas: list[Assinatura], descricao: str, responsavel: Usuario | None
) -> Fatura:
    total_colaboradores = len(assinaturas_da_empresa(db, empresa.id))
    desconto = desconto_volume(total_colaboradores)
    itens = []
    for a in assinaturas:
        valor = a.plano.preco_mensal * (100 - desconto) / 100
        itens.append((a, a.plano, f"{a.usuario.nome} - plano {a.plano.nome}", valor))
    total = sum(v for *_, v in itens)
    desc = descricao + (f" (desconto por volume de {desconto}%)" if desconto else "")
    return criar_fatura(db, TipoFatura.CORPORATIVA, desc, itens, usuario=responsavel, empresa=empresa,
                        valor_total=total)


# ------------------------------------------------------------------ efeitos de pagamento
def ativar_periodo(assinatura: Assinatura, inicio: datetime | None = None) -> None:
    inicio = inicio or agora()
    assinatura.status = StatusAssinatura.ATIVA
    assinatura.inicio_em = assinatura.inicio_em or inicio
    assinatura.fim_periodo_em = adicionar_meses(inicio, 1)
    assinatura.suspensa_em = None


def aplicar_fatura_paga(db: Session, fatura: Fatura) -> None:
    """Efeitos de negócio após confirmação do pagamento da fatura."""
    from .carteirinha import garantir_carteirinha

    fatura.status = StatusFatura.PAGA
    fatura.paga_em = agora()
    for item in fatura.itens:
        assinatura = item.assinatura
        if assinatura.status == StatusAssinatura.CANCELADA:
            continue
        if fatura.tipo == TipoFatura.UPGRADE:
            antigo = assinatura.plano.nome
            assinatura.plano_id = item.plano_id
            assinatura.proximo_plano_id = None
            db.flush()
            db.refresh(assinatura)
            notificar(db, assinatura.usuario, TipoNotificacao.PLANO, "Upgrade concluído",
                      f"Seu plano foi alterado de {antigo} para {assinatura.plano.nome}.", link="/app/carteirinha")
            continue
        if assinatura.status == StatusAssinatura.PENDENTE_PAGAMENTO:
            ativar_periodo(assinatura)
            garantir_carteirinha(db, assinatura.usuario)
            notificar(db, assinatura.usuario, TipoNotificacao.PLANO, "Plano ativado",
                      f"Seu plano {assinatura.plano.nome} está ativo. Sua carteirinha digital já pode ser usada.",
                      link="/app/carteirinha")
        elif assinatura.status == StatusAssinatura.SUSPENSA:
            assinatura.status = StatusAssinatura.ATIVA
            assinatura.suspensa_em = None
            if not assinatura.fim_periodo_em or assinatura.fim_periodo_em <= agora():
                assinatura.fim_periodo_em = adicionar_meses(agora(), 1)
            notificar(db, assinatura.usuario, TipoNotificacao.PLANO, "Plano reativado",
                      "Pagamento confirmado. Sua assinatura foi reativada.", link="/app/carteirinha")
