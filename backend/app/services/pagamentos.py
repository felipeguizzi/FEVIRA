"""Processamento de pagamentos (RF09).

O Fevira usa uma camada de gateway (`GatewaySandbox`) com a mesma interface de um gateway real
(tokenização de cartão, cobrança, PIX e webhook assinado). Em ambiente acadêmico/local o gateway
opera em modo sandbox, sem movimentar dinheiro real e sem armazenar o número completo do cartão.

Cartões de teste do sandbox:
  * 4111 1111 1111 1111 (Visa) e 5555 5555 5555 4444 (Mastercard): aprovados
  * qualquer cartão válido terminado em 0002: recusado pelo emissor
  * qualquer cartão válido terminado em 9995: recusado por saldo insuficiente
"""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.security import assinar
from ..core.utils import agora, brl, somente_digitos
from ..models import (
    Fatura,
    MetodoPagamento,
    MetodoPagamentoTipo,
    Pagamento,
    StatusFatura,
    StatusPagamento,
    TipoNotificacao,
    Usuario,
)
from .assinaturas import aplicar_fatura_paga
from .notificacoes import notificar

CHAVE_PIX = "pagamentos@fevira.com.br"


def luhn_valido(numero: str) -> bool:
    digitos = [int(d) for d in numero][::-1]
    total = 0
    for i, d in enumerate(digitos):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def bandeira(numero: str) -> str:
    if re.match(r"^(636368|438935|504175|451416|636297|5067|4576|4011|506699)", numero):
        return "Elo"
    if re.match(r"^(606282|3841)", numero):
        return "Hipercard"
    if re.match(r"^3[47]", numero):
        return "Amex"
    if re.match(r"^4", numero):
        return "Visa"
    if re.match(r"^(5[1-5]|2(2[2-9]|[3-6]\d|7[01]|720))", numero):
        return "Mastercard"
    return "Desconhecida"


def normalizar_validade(validade: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d{1,2})\s*/\s*(\d{2}|\d{4})\s*", validade or "")
    if not m:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Validade do cartão deve estar no formato MM/AA.")
    mes, ano = int(m.group(1)), int(m.group(2))
    if ano < 100:
        ano += 2000
    if not 1 <= mes <= 12:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Mês de validade do cartão inválido.")
    return mes, ano


def _crc16(payload: str) -> str:
    crc = 0xFFFF
    for byte in payload.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def _campo(id_: str, valor: str) -> str:
    return f"{id_}{len(valor):02d}{valor}"


def gerar_pix_copia_cola(valor: float, txid: str) -> str:
    """Gera o código PIX 'copia e cola' no padrão EMV (BR Code) com CRC16."""
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", CHAVE_PIX)
    payload = (
        _campo("00", "01")
        + _campo("26", conta)
        + _campo("52", "0000")
        + _campo("53", "986")
        + _campo("54", f"{valor:.2f}")
        + _campo("58", "BR")
        + _campo("59", "FEVIRA SAUDE")
        + _campo("60", "SAO PAULO")
        + _campo("62", _campo("05", txid[:25]))
        + "6304"
    )
    return payload + _crc16(payload)


@dataclass
class ResultadoCobranca:
    aprovado: bool
    transacao_id: str
    motivo: str | None = None


class GatewaySandbox:
    """Gateway de pagamentos em modo sandbox (mesma interface de um provedor real)."""

    def tokenizar(self, numero: str, validade: str, cvv: str) -> dict:
        numero = somente_digitos(numero)
        if not 13 <= len(numero) <= 19 or not luhn_valido(numero):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Número do cartão inválido.")
        mes, ano = normalizar_validade(validade)
        hoje_ = date.today()
        if (ano, mes) < (hoje_.year, hoje_.month):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cartão vencido.")
        marca = bandeira(numero)
        tamanho_cvv = 4 if marca == "Amex" else 3
        if not re.fullmatch(rf"\d{{{tamanho_cvv}}}", cvv or ""):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"CVV deve ter {tamanho_cvv} dígitos.")
        # O token carrega a regra de teste do sandbox (último grupo do número), nunca o número completo.
        regra = numero[-4:] if numero[-4:] in ("0002", "9995") else "ok"
        return {
            "token": f"tok_{regra}_{secrets.token_hex(12)}",
            "bandeira": marca,
            "final": numero[-4:],
            "validade": f"{mes:02d}/{ano}",
        }

    def cobrar(self, token: str, valor: float) -> ResultadoCobranca:
        transacao = f"ch_{secrets.token_hex(10)}"
        if token.startswith("tok_0002_"):
            return ResultadoCobranca(False, transacao, "Cartão recusado pelo emissor.")
        if token.startswith("tok_9995_"):
            return ResultadoCobranca(False, transacao, "Saldo/limite insuficiente.")
        if valor <= 0:
            return ResultadoCobranca(False, transacao, "Valor inválido.")
        return ResultadoCobranca(True, transacao)

    def criar_pix(self, valor: float) -> tuple[str, str]:
        transacao = f"pix_{secrets.token_hex(10)}"
        return transacao, gerar_pix_copia_cola(valor, transacao.replace("_", "").upper())


gateway = GatewaySandbox()


def _verificar_fatura(fatura: Fatura) -> None:
    if fatura.status == StatusFatura.PAGA:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta fatura já foi paga.")
    if fatura.status == StatusFatura.CANCELADA:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Esta fatura foi cancelada e não pode ser paga.")


def pagar_com_cartao(
    db: Session, fatura: Fatura, pagador: Usuario, numero: str | None, nome: str | None, validade: str | None,
    cvv: str | None, salvar: bool, metodo_salvo_id: int | None,
) -> Pagamento:
    _verificar_fatura(fatura)
    if metodo_salvo_id:
        metodo = db.get(MetodoPagamento, metodo_salvo_id)
        if metodo is None or metodo.usuario_id != pagador.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Cartão salvo não encontrado.")
        dados = {"token": metodo.token_gateway, "bandeira": metodo.bandeira, "final": metodo.final_cartao}
    else:
        dados = gateway.tokenizar(numero or "", validade or "", cvv or "")
    resultado = gateway.cobrar(dados["token"], fatura.valor)
    pagamento = Pagamento(
        fatura_id=fatura.id, metodo=MetodoPagamentoTipo.CARTAO, valor=fatura.valor,
        status=StatusPagamento.APROVADO if resultado.aprovado else StatusPagamento.RECUSADO,
        transacao_id=resultado.transacao_id, final_cartao=dados["final"], bandeira=dados["bandeira"],
        motivo_recusa=resultado.motivo, recorrente=False,
        confirmado_em=agora() if resultado.aprovado else None,
    )
    db.add(pagamento)
    if resultado.aprovado:
        if salvar and not metodo_salvo_id:
            for antigo in db.scalars(select(MetodoPagamento).where(MetodoPagamento.usuario_id == pagador.id)):
                antigo.padrao = False
            db.add(MetodoPagamento(usuario_id=pagador.id, token_gateway=dados["token"], bandeira=dados["bandeira"],
                                   final_cartao=dados["final"], validade=dados["validade"], padrao=True))
        aplicar_fatura_paga(db, fatura)
        notificar(db, pagador, TipoNotificacao.FATURA, "Pagamento aprovado",
                  f"Recebemos o pagamento de {brl(fatura.valor)} ({fatura.descricao}).", link="/app/faturas")
    db.flush()
    return pagamento


def gerar_pix(db: Session, fatura: Fatura) -> Pagamento:
    _verificar_fatura(fatura)
    for anterior in fatura.pagamentos:  # reaproveita PIX pendente com o mesmo valor
        if anterior.metodo == MetodoPagamentoTipo.PIX and anterior.status == StatusPagamento.PENDENTE:
            return anterior
    transacao, codigo = gateway.criar_pix(fatura.valor)
    pagamento = Pagamento(fatura_id=fatura.id, metodo=MetodoPagamentoTipo.PIX, valor=fatura.valor,
                          status=StatusPagamento.PENDENTE, transacao_id=transacao, pix_copia_cola=codigo)
    db.add(pagamento)
    db.flush()
    return pagamento


def confirmar_transacao(db: Session, transacao_id: str, aprovado: bool) -> Pagamento:
    """Processa a confirmação do gateway (webhook) para pagamentos assíncronos (PIX)."""
    pagamento = db.scalar(select(Pagamento).where(Pagamento.transacao_id == transacao_id))
    if pagamento is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transação não encontrada.")
    if pagamento.status != StatusPagamento.PENDENTE:
        return pagamento  # idempotente
    fatura = pagamento.fatura
    if aprovado and fatura.status in (StatusFatura.PENDENTE, StatusFatura.VENCIDA):
        pagamento.status = StatusPagamento.APROVADO
        pagamento.confirmado_em = agora()
        aplicar_fatura_paga(db, fatura)
        if fatura.usuario:
            notificar(db, fatura.usuario, TipoNotificacao.FATURA, "PIX confirmado",
                      f"Recebemos o PIX de {brl(fatura.valor)} ({fatura.descricao}).", link="/app/faturas")
    else:
        pagamento.status = StatusPagamento.RECUSADO
        pagamento.motivo_recusa = "PIX não confirmado" if not aprovado else "Fatura não está mais em aberto"
    db.flush()
    return pagamento


def assinatura_webhook(transacao_id: str, status_: str) -> str:
    return assinar(f"{transacao_id}:{status_}")


def cobrar_recorrente(db: Session, fatura: Fatura, usuario: Usuario) -> bool:
    """Cobrança automática da renovação com o cartão padrão salvo (assinatura recorrente)."""
    metodo = db.scalar(select(MetodoPagamento).where(
        MetodoPagamento.usuario_id == usuario.id, MetodoPagamento.padrao.is_(True)))
    if metodo is None:
        return False
    resultado = gateway.cobrar(metodo.token_gateway, fatura.valor)
    db.add(Pagamento(
        fatura_id=fatura.id, metodo=MetodoPagamentoTipo.CARTAO, valor=fatura.valor,
        status=StatusPagamento.APROVADO if resultado.aprovado else StatusPagamento.RECUSADO,
        transacao_id=resultado.transacao_id, final_cartao=metodo.final_cartao, bandeira=metodo.bandeira,
        motivo_recusa=resultado.motivo, recorrente=True, confirmado_em=agora() if resultado.aprovado else None,
    ))
    if resultado.aprovado:
        aplicar_fatura_paga(db, fatura)
    db.flush()
    return resultado.aprovado
