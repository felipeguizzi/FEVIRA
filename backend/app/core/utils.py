"""Funções utilitárias: data/hora local, validação de documentos e geolocalização."""
from __future__ import annotations

import math
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from .config import settings

_TZ = ZoneInfo(settings.timezone)


def agora() -> datetime:
    """Data e hora atuais no fuso de São Paulo, sem tzinfo (padrão do banco)."""
    return datetime.now(_TZ).replace(tzinfo=None, microsecond=0)


def hoje() -> date:
    return agora().date()


def somente_digitos(valor: str | None) -> str:
    return re.sub(r"\D", "", valor or "")


def cpf_valido(cpf: str) -> bool:
    """Valida CPF pelos dígitos verificadores (rejeita sequências repetidas)."""
    numeros = somente_digitos(cpf)
    if len(numeros) != 11 or numeros == numeros[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(numeros[i]) * (tamanho + 1 - i) for i in range(tamanho))
        digito = (soma * 10) % 11 % 10
        if digito != int(numeros[tamanho]):
            return False
    return True


def cnpj_valido(cnpj: str) -> bool:
    """Valida CNPJ pelos dígitos verificadores."""
    numeros = somente_digitos(cnpj)
    if len(numeros) != 14 or numeros == numeros[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, *pesos1]
    for pesos, pos in ((pesos1, 12), (pesos2, 13)):
        soma = sum(int(numeros[i]) * pesos[i] for i in range(len(pesos)))
        resto = soma % 11
        digito = 0 if resto < 2 else 11 - resto
        if digito != int(numeros[pos]):
            return False
    return True


def formatar_cpf(cpf: str) -> str:
    n = somente_digitos(cpf)
    return f"{n[:3]}.{n[3:6]}.{n[6:9]}-{n[9:]}" if len(n) == 11 else cpf


def mascarar_cpf(cpf: str | None) -> str | None:
    """Exibe apenas parte do CPF (LGPD - minimização de dados)."""
    n = somente_digitos(cpf)
    if len(n) != 11:
        return None
    return f"***.{n[3:6]}.{n[6:9]}-**"


def formatar_cnpj(cnpj: str) -> str:
    n = somente_digitos(cnpj)
    return f"{n[:2]}.{n[2:5]}.{n[5:8]}/{n[8:12]}-{n[12:]}" if len(n) == 14 else cnpj


def senha_forte(senha: str) -> bool:
    """Mínimo 8 caracteres, com pelo menos uma letra e um número."""
    return (
        len(senha) >= 8
        and re.search(r"[A-Za-z]", senha) is not None
        and re.search(r"\d", senha) is not None
    )


def idade_em(data_nascimento: date, referencia: date | None = None) -> int:
    ref = referencia or hoje()
    return ref.year - data_nascimento.year - (
        (ref.month, ref.day) < (data_nascimento.month, data_nascimento.day)
    )


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância entre dois pontos (fórmula de Haversine)."""
    raio = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * raio * math.asin(math.sqrt(a)), 2)


def competencia(data: date | datetime) -> str:
    """Competência no formato AAAA-MM."""
    return f"{data.year:04d}-{data.month:02d}"


def adicionar_meses(data: datetime, meses: int) -> datetime:
    """Soma meses mantendo o dia (ajusta para o último dia do mês quando necessário)."""
    mes = data.month - 1 + meses
    ano = data.year + mes // 12
    mes = mes % 12 + 1
    dias_no_mes = [31, 29 if (ano % 4 == 0 and (ano % 100 != 0 or ano % 400 == 0)) else 28,
                   31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mes - 1]
    return data.replace(year=ano, month=mes, day=min(data.day, dias_no_mes))


def dinheiro(valor: float) -> float:
    return round(float(valor) + 1e-9, 2)


def brl(valor: float) -> str:
    """Formata em reais no padrão brasileiro: R$ 1.234,56."""
    texto = f"{float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"
