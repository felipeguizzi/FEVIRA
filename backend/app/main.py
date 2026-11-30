"""Aplicação FastAPI do Fevira."""
from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from .core.config import settings
from .db import SessionLocal, criar_tabelas, engine
from .routers import (
    atendimentos,
    auth,
    comunicacao,
    empresas,
    financeiro,
    gestao,
    ia,
    planos,
    rede,
    usuarios,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("fevira")

DESCRICAO = """
API do **Fevira** — rede de acesso facilitado a hospitais, clínicas e laboratórios particulares por meio de
planos de assinatura flexíveis (Básico, Intermediário e Premium).

**Autenticação:** faça `POST /api/auth/login` e use o `access_token` retornado no botão *Authorize*
(esquema Bearer). Cada rota indica o perfil exigido (ADMIN, MEMBRO, EMPRESA ou PARCEIRO).

**Erros:** as respostas de erro seguem o formato `{"detail": "mensagem"}`; erros de validação trazem também
`erros: [{"campo", "mensagem"}]`.
"""

TAGS = [
    {"name": "Autenticação", "description": "Login, cadastro de beneficiários e empresas, troca de senha."},
    {"name": "Usuários", "description": "Meus dados, perfil de saúde, LGPD e gestão de usuários (admin)."},
    {"name": "Planos", "description": "Catálogo, comparação e CRUD de planos."},
    {"name": "Rede credenciada", "description": "Pesquisa geolocalizada e CRUD de unidades."},
    {"name": "Assinaturas e pagamentos", "description": "Contratação, upgrade/downgrade, faturas, PIX, cartão."},
    {"name": "Atendimentos", "description": "Agendamentos, histórico, avaliações e área do parceiro."},
    {"name": "Notificações e suporte", "description": "Notificações, comunicados e chamados de suporte."},
    {"name": "Empresas", "description": "Plano corporativo e colaboradores."},
    {"name": "Inteligência Artificial", "description": "Recomendações e assistente virtual."},
    {"name": "Gestão", "description": "Dashboard, relatórios/exportação, logs e rotinas."},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    criar_tabelas()
    if os.getenv("AUTO_SEED", "true").lower() in {"1", "true", "sim"}:
        from .models import Plano
        from .seed import popular

        with SessionLocal() as db:
            if db.scalar(select(Plano.id).limit(1)) is None:
                logger.info("Banco vazio: carregando dados iniciais de demonstração...")
                popular(db)
    from .services.rotinas import iniciar_agendador, parar_agendador

    iniciar_agendador()
    yield
    parar_agendador()


app = FastAPI(
    title="Fevira API",
    version=settings.app_version,
    description=DESCRICAO,
    openapi_tags=TAGS,
    lifespan=lifespan,
    docs_url=None,  # servida abaixo com arquivos locais (funciona sem internet na apresentação)
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

_STATIC = Path(__file__).resolve().parent / "static"
app.mount("/api/static", StaticFiles(directory=_STATIC), name="static")


@app.get("/api/docs", include_in_schema=False)
def documentacao_api():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title="Fevira API - Documentação",
        swagger_js_url="/api/static/swagger/swagger-ui-bundle.js",
        swagger_css_url="/api/static/swagger/swagger-ui.css",
        swagger_favicon_url="/api/static/swagger/favicon-32x32.png",
        swagger_ui_parameters={"docExpansion": "none", "persistAuthorization": True, "defaultModelsExpandDepth": 0},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],  # o aplicativo lê o nome dos arquivos exportados
)


@app.middleware("http")
async def cabecalhos_seguranca(request: Request, call_next):
    inicio = time.perf_counter()
    resposta = await call_next(request)
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["X-Frame-Options"] = "DENY"
    resposta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resposta.headers["Permissions-Policy"] = "geolocation=(self), camera=(self)"
    resposta.headers["X-Response-Time-ms"] = f"{(time.perf_counter() - inicio) * 1000:.1f}"
    return resposta


# ---------------------------------------------------------------- tratamento de erros
_MENSAGENS = {
    "missing": "Campo obrigatório.",
    "string_too_short": "Texto muito curto (mínimo de {min_length} caracteres).",
    "string_too_long": "Texto muito longo (máximo de {max_length} caracteres).",
    "too_short": "Informe pelo menos {min_length} item(ns).",
    "too_long": "Informe no máximo {max_length} item(ns).",
    "greater_than": "Deve ser maior que {gt}.",
    "greater_than_equal": "Deve ser maior ou igual a {ge}.",
    "less_than_equal": "Deve ser menor ou igual a {le}.",
    "less_than": "Deve ser menor que {lt}.",
    "int_parsing": "Informe um número inteiro.",
    "float_parsing": "Informe um número válido.",
    "bool_parsing": "Valor deve ser verdadeiro ou falso.",
    "date_parsing": "Data inválida (use AAAA-MM-DD).",
    "date_from_datetime_parsing": "Data inválida (use AAAA-MM-DD).",
    "datetime_parsing": "Data/hora inválida.",
    "datetime_from_date_parsing": "Data/hora inválida.",
    "enum": "Valor inválido. Opções: {expected}.",
    "string_pattern_mismatch": "Formato inválido.",
    "json_invalid": "JSON inválido.",
}

_CAMPOS = {
    "email": "E-mail", "senha": "Senha", "nova_senha": "Nova senha", "cpf": "CPF", "cnpj": "CNPJ",
    "nome": "Nome", "data_nascimento": "Data de nascimento", "telefone": "Telefone", "aceite_lgpd": "Termos LGPD",
    "uf": "UF", "cep": "CEP", "data_hora": "Data e horário", "nota": "Nota", "preco_mensal": "Preço mensal",
}


def _traduzir(erro: dict) -> dict:
    tipo = erro.get("type", "")
    ctx = erro.get("ctx") or {}
    campo = next((str(p) for p in reversed(erro.get("loc", ())) if isinstance(p, str) and p != "body"), "")
    if tipo == "value_error":
        mensagem = str(ctx.get("error", erro.get("msg", "Valor inválido.")))
    elif "email" in erro.get("msg", "").lower() and tipo.startswith("value"):
        mensagem = "E-mail inválido."
    elif tipo in _MENSAGENS:
        try:
            mensagem = _MENSAGENS[tipo].format(**ctx)
        except (KeyError, IndexError):
            mensagem = _MENSAGENS[tipo]
    else:
        mensagem = erro.get("msg", "Valor inválido.")
    if campo == "email" and "email" in erro.get("msg", "").lower():
        mensagem = "E-mail inválido."
    return {"campo": campo, "rotulo": _CAMPOS.get(campo, campo.replace("_", " ").capitalize()), "mensagem": mensagem}


@app.exception_handler(RequestValidationError)
async def erro_validacao(_: Request, exc: RequestValidationError):
    erros = [_traduzir(e) for e in exc.errors()]
    resumo = erros[0]["mensagem"] if len(erros) == 1 else "Verifique os campos destacados."
    if len(erros) == 1 and erros[0]["campo"]:
        resumo = f"{erros[0]['rotulo']}: {erros[0]['mensagem']}"
    return JSONResponse(status_code=422, content={"detail": resumo, "erros": erros})


@app.exception_handler(IntegrityError)
async def erro_integridade(_: Request, exc: IntegrityError):
    logger.warning("Violação de integridade: %s", exc.orig)
    return JSONResponse(status_code=409, content={"detail": "Operação conflita com dados já existentes."})


@app.exception_handler(Exception)
async def erro_inesperado(_: Request, exc: Exception):
    logger.exception("Erro não tratado", exc_info=exc)
    return JSONResponse(status_code=500, content={
        "detail": "Ocorreu um erro inesperado. Tente novamente em instantes; se persistir, contate o suporte."})


# ---------------------------------------------------------------- rotas
for modulo in (auth, usuarios, planos, rede, financeiro, atendimentos, comunicacao, empresas, ia, gestao):
    app.include_router(modulo.router)


@app.get("/api/saude", tags=["Gestão"], summary="Verificação de saúde (API e banco de dados)")
def saude():
    with engine.connect() as conexao:
        conexao.execute(text("SELECT 1"))
    return {"status": "ok", "versao": settings.app_version, "banco": engine.dialect.name}


# ---------------------------------------------------------------- frontend compilado (deploy local)
_dist = settings.frontend_dist
if (_dist / "index.html").exists():
    if (_dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{caminho:path}", include_in_schema=False)
    def spa(caminho: str):
        if caminho.startswith("api/"):
            raise HTTPException(404, "Rota não encontrada.")
        arquivo = (_dist / caminho).resolve()
        if caminho and arquivo.is_file() and _dist.resolve() in arquivo.parents:
            return FileResponse(arquivo)
        return FileResponse(_dist / "index.html")
