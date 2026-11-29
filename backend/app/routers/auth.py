"""Autenticação e cadastro (RF01 / UC01)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..core.config import settings
from ..core.security import (
    criar_token,
    criptografar,
    hash_busca,
    hash_senha,
    verificar_senha,
)
from ..core.utils import agora
from ..db import get_db
from ..deps import ip_cliente, usuario_atual
from ..models import Empresa, Perfil, PerfilSaude, TipoNotificacao, Usuario
from ..services import auditoria
from ..services.notificacoes import notificar
from ..services.serializacao import usuario_detalhe

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])

# Proteção contra força bruta: bloqueia o e-mail após N tentativas falhas em sequência.
_tentativas: dict[str, list[float]] = defaultdict(list)
_lock = threading.Lock()


def _bloqueado(email: str) -> bool:
    janela = settings.login_block_minutes * 60
    with _lock:
        recentes = [t for t in _tentativas[email] if time.time() - t < janela]
        _tentativas[email] = recentes
        return len(recentes) >= settings.login_max_attempts


def _registrar_falha(email: str) -> None:
    with _lock:
        _tentativas[email].append(time.time())


def _limpar_falhas(email: str) -> None:
    with _lock:
        _tentativas.pop(email, None)


def _token(usuario: Usuario) -> schemas.TokenSaida:
    return schemas.TokenSaida(
        access_token=criar_token(usuario.id, perfil=usuario.perfil.value),
        expira_em_minutos=settings.access_token_minutes,
        usuario=schemas.UsuarioResumo.model_validate(usuario),
    )


def _email_em_uso(db: Session, email: str) -> bool:
    return db.scalar(select(Usuario.id).where(Usuario.email == email.lower())) is not None


@router.post("/login", response_model=schemas.TokenSaida, summary="Login com e-mail e senha")
def login(dados: schemas.LoginEntrada, request: Request, db: Session = Depends(get_db)):
    email = dados.email.lower()
    if _bloqueado(email):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Muitas tentativas de login. Tente novamente em {settings.login_block_minutes} minutos.")
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario is None or not verificar_senha(dados.senha, usuario.senha_hash):
        _registrar_falha(email)
        auditoria.registrar(db, "LOGIN_FALHOU", usuario=usuario, entidade="usuario",
                            detalhes={"email": email}, ip=ip_cliente(request))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    if not usuario.ativo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sua conta está desativada. Entre em contato com o suporte.")
    _limpar_falhas(email)
    usuario.ultimo_login_em = agora()
    auditoria.registrar(db, "LOGIN", usuario=usuario, entidade="usuario", entidade_id=usuario.id,
                        ip=ip_cliente(request))
    db.commit()
    return _token(usuario)


@router.post("/cadastro", response_model=schemas.TokenSaida, status_code=201,
             summary="Cadastro de beneficiário (pessoa física)")
def cadastrar_membro(dados: schemas.CadastroMembro, request: Request, db: Session = Depends(get_db)):
    if _email_em_uso(db, dados.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
    cpf_hash = hash_busca(dados.cpf)
    if db.scalar(select(Usuario.id).where(Usuario.cpf_hash == cpf_hash)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este CPF.")
    usuario = Usuario(
        nome=dados.nome, email=dados.email.lower(), senha_hash=hash_senha(dados.senha), perfil=Perfil.MEMBRO,
        cpf_criptografado=criptografar(dados.cpf), cpf_hash=cpf_hash, telefone=dados.telefone,
        data_nascimento=dados.data_nascimento, cidade=dados.cidade, uf=dados.uf, consentimento_lgpd_em=agora(),
    )
    usuario.perfil_saude = PerfilSaude()
    db.add(usuario)
    db.flush()
    auditoria.registrar(db, "CADASTRO_USUARIO", usuario=usuario, entidade="usuario", entidade_id=usuario.id,
                        detalhes={"perfil": "MEMBRO"}, ip=ip_cliente(request))
    notificar(db, usuario, TipoNotificacao.SISTEMA, "Bem-vindo(a) ao Fevira!",
              "Sua conta foi criada. Escolha um plano para começar a usar a rede credenciada.", link="/app/planos")
    db.commit()
    return _token(usuario)


@router.post("/cadastro-empresa", response_model=schemas.TokenSaida, status_code=201,
             summary="Cadastro de empresa (plano corporativo)")
def cadastrar_empresa(dados: schemas.CadastroEmpresa, request: Request, db: Session = Depends(get_db)):
    if _email_em_uso(db, dados.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
    if db.scalar(select(Empresa.id).where(Empresa.cnpj == dados.cnpj)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma empresa cadastrada com este CNPJ.")
    empresa = Empresa(razao_social=dados.razao_social.strip(), nome_fantasia=dados.nome_fantasia.strip(),
                      cnpj=dados.cnpj, email=dados.email.lower(), telefone=dados.telefone)
    db.add(empresa)
    db.flush()
    usuario = Usuario(nome=dados.responsavel_nome, email=dados.email.lower(), senha_hash=hash_senha(dados.senha),
                      perfil=Perfil.EMPRESA, empresa_id=empresa.id, telefone=dados.telefone,
                      consentimento_lgpd_em=agora())
    db.add(usuario)
    db.flush()
    auditoria.registrar(db, "CADASTRO_EMPRESA", usuario=usuario, entidade="empresa", entidade_id=empresa.id,
                        ip=ip_cliente(request))
    notificar(db, usuario, TipoNotificacao.SISTEMA, "Empresa cadastrada",
              "Defina o plano corporativo e cadastre seus colaboradores.", link="/app/empresa")
    db.commit()
    return _token(usuario)


@router.get("/me", response_model=schemas.UsuarioDetalhe, summary="Dados do usuário autenticado")
def me(usuario: Usuario = Depends(usuario_atual)):
    return usuario_detalhe(usuario)


@router.post("/trocar-senha", response_model=schemas.Mensagem, summary="Alterar a própria senha")
def trocar_senha(dados: schemas.TrocaSenha, request: Request, usuario: Usuario = Depends(usuario_atual),
                 db: Session = Depends(get_db)):
    if not verificar_senha(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A senha atual está incorreta.")
    usuario.senha_hash = hash_senha(dados.nova_senha)
    usuario.deve_trocar_senha = False
    auditoria.registrar(db, "SENHA_ALTERADA", usuario=usuario, entidade="usuario", entidade_id=usuario.id,
                        ip=ip_cliente(request))
    db.commit()
    return {"mensagem": "Senha alterada com sucesso."}
