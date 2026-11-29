"""Configuração dos testes: banco SQLite temporário com os dados de demonstração."""
from __future__ import annotations

import os
import random
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="fevira-testes-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'teste.db').as_posix()}"
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["AUTO_SEED"] = "true"
os.environ["SECRET_KEY"] = "chave-de-teste-fevira-com-32-bytes-ou-mais"

import logging  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.utils import agora  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import gerar_cnpj, gerar_cpf  # noqa: E402

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)
logging.getLogger("fevira").setLevel(logging.WARNING)

_rng = random.Random(99)
_contador = {"n": 0}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login(client: TestClient, email: str, senha: str) -> dict:
    r = client.post("/api/auth/login", json={"email": email, "senha": senha})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return login(client, "admin@fevira.com.br", "Admin@123")


@pytest.fixture(scope="session")
def maria(client):
    return login(client, "maria@fevira.com.br", "Fevira@123")


@pytest.fixture(scope="session")
def empresa(client):
    return login(client, "rh@techsolucoes.com.br", "Empresa@123")


@pytest.fixture(scope="session")
def parceiro(client):
    return login(client, "recepcao@hospitalaurora.com.br", "Parceiro@123")


def novo_cpf() -> str:
    return gerar_cpf(_rng)


def novo_cnpj() -> str:
    return gerar_cnpj(_rng)


def novo_email(prefixo: str = "teste") -> str:
    _contador["n"] += 1
    return f"{prefixo}{_contador['n']}_{_rng.randint(1000, 9999)}@teste.com"


def cadastrar_membro(client: TestClient, **extra) -> tuple[dict, dict]:
    dados = {"nome": "Pessoa de Teste", "email": novo_email(), "senha": "Senha123", "cpf": novo_cpf(),
             "data_nascimento": "1990-05-10", "telefone": "11988887777", "cidade": "São Paulo", "uf": "SP",
             "aceite_lgpd": True, **extra}
    r = client.post("/api/auth/cadastro", json=dados)
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["usuario"]


def plano_id(client: TestClient, slug: str) -> int:
    return next(p["id"] for p in client.get("/api/planos").json() if p["slug"] == slug)


def membro_com_plano(client: TestClient, slug: str = "intermediario") -> tuple[dict, dict]:
    """Cria beneficiário, contrata o plano e paga com cartão aprovado."""
    headers, usuario = cadastrar_membro(client)
    r = client.post("/api/assinaturas", json={"plano_id": plano_id(client, slug)}, headers=headers)
    assert r.status_code == 201, r.text
    pagar = client.post(f"/api/faturas/{r.json()['fatura_id']}/pagar", headers=headers, json={
        "metodo": "CARTAO", "numero_cartao": "4111 1111 1111 1111", "nome_titular": "Pessoa de Teste",
        "validade": "12/30", "cvv": "123"})
    assert pagar.status_code == 200 and pagar.json()["status"] == "APROVADO", pagar.text
    return headers, usuario


def proximo_dia_util(dias: int = 2, hora: int = 10) -> datetime:
    momento = (agora() + timedelta(days=dias)).replace(hour=hora, minute=0, second=0, microsecond=0)
    while momento.weekday() == 6:
        momento += timedelta(days=1)
    return momento


def unidade(client: TestClient, nome_parcial: str) -> dict:
    r = client.get("/api/unidades", params={"q": nome_parcial, "por_pagina": 50})
    return r.json()["itens"][0]


def servico_id(un: dict, nome: str) -> int:
    return next(s["id"] for s in un["servicos"] if s["nome"] == nome)
