"""Perfil do usuário, LGPD e gestão de usuários pelo administrador (RF12)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import schemas
from ..core.security import descriptografar, hash_senha
from ..core.utils import agora
from ..db import get_db
from ..deps import apenas_admin, ip_cliente, usuario_atual
from ..models import (
    Agendamento,
    Assinatura,
    Avaliacao,
    Fatura,
    InteracaoAssistente,
    MetodoPagamento,
    Perfil,
    PerfilSaude,
    StatusAgendamento,
    StatusAssinatura,
    Unidade,
    Usuario,
    Utilizacao,
)
from ..services import auditoria
from ..services.assinaturas import STATUS_VIGENTES, cancelar_faturas_pendentes
from ..services.serializacao import usuario_detalhe

router = APIRouter(tags=["Usuários"])


@router.patch("/api/me", response_model=schemas.UsuarioDetalhe, summary="Atualizar meus dados")
def atualizar_meus_dados(dados: schemas.AtualizarMeusDados, request: Request,
                         usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    alteracoes = dados.model_dump(exclude_unset=True)
    for campo, valor in alteracoes.items():
        if campo == "nome" and valor is None:
            continue
        setattr(usuario, campo, valor)
    auditoria.registrar(db, "DADOS_ATUALIZADOS", usuario=usuario, entidade="usuario", entidade_id=usuario.id,
                        detalhes={"campos": list(alteracoes)}, ip=ip_cliente(request))
    db.commit()
    db.refresh(usuario)
    return usuario_detalhe(usuario)


@router.put("/api/me/perfil-saude", response_model=schemas.UsuarioDetalhe,
            summary="Atualizar perfil de saúde (usado pela IA)")
def atualizar_perfil_saude(dados: schemas.PerfilSaudeEntrada, usuario: Usuario = Depends(usuario_atual),
                           db: Session = Depends(get_db)):
    if usuario.perfil != Perfil.MEMBRO:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Apenas beneficiários possuem perfil de saúde.")
    perfil = usuario.perfil_saude or PerfilSaude(usuario_id=usuario.id)
    perfil.frequencia_uso = dados.frequencia_uso
    perfil.condicoes_cronicas = ",".join(c.strip() for c in dados.condicoes_cronicas if c.strip())
    perfil.especialidades_interesse = ",".join(e.strip() for e in dados.especialidades_interesse if e.strip())
    perfil.orcamento_mensal = dados.orcamento_mensal
    perfil.prefere_hospitais = dados.prefere_hospitais
    usuario.perfil_saude = perfil
    auditoria.registrar(db, "PERFIL_SAUDE_ATUALIZADO", usuario=usuario, entidade="usuario", entidade_id=usuario.id)
    db.commit()
    db.refresh(usuario)
    return usuario_detalhe(usuario)


@router.get("/api/me/dados", summary="LGPD - exportar todos os meus dados (JSON)")
def exportar_meus_dados(request: Request, usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    def linhas(modelo, filtro):
        return [{c.name: getattr(obj, c.name) for c in modelo.__table__.columns}
                for obj in db.scalars(select(modelo).where(filtro))]

    dados = {
        "gerado_em": agora(),
        "usuario": {**usuario_detalhe(usuario).model_dump(), "cpf": descriptografar(usuario.cpf_criptografado)},
        "assinaturas": linhas(Assinatura, Assinatura.usuario_id == usuario.id),
        "faturas": linhas(Fatura, Fatura.usuario_id == usuario.id),
        "agendamentos": linhas(Agendamento, Agendamento.usuario_id == usuario.id),
        "historico_utilizacao": linhas(Utilizacao, Utilizacao.usuario_id == usuario.id),
        "avaliacoes": linhas(Avaliacao, Avaliacao.usuario_id == usuario.id),
        "interacoes_assistente": linhas(InteracaoAssistente, InteracaoAssistente.usuario_id == usuario.id),
    }
    auditoria.registrar(db, "LGPD_EXPORTACAO", usuario=usuario, entidade="usuario", entidade_id=usuario.id,
                        ip=ip_cliente(request))
    db.commit()
    conteudo = json.dumps(dados, ensure_ascii=False, indent=2, default=str)
    return Response(conteudo, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="meus-dados-fevira-{usuario.id}.json"'})


@router.delete("/api/me", response_model=schemas.Mensagem, summary="LGPD - excluir minha conta (anonimização)")
def excluir_minha_conta(request: Request, usuario: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    if usuario.perfil == Perfil.ADMIN:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Contas de administrador não podem ser excluídas por esta opção.")
    if usuario.perfil == Perfil.EMPRESA:
        ativos = db.scalar(select(func.count(Assinatura.id)).where(
            Assinatura.empresa_id == usuario.empresa_id, Assinatura.status.in_(STATUS_VIGENTES)))
        if ativos:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                "Remova os colaboradores ativos antes de excluir a conta da empresa.")
    for a in db.scalars(select(Assinatura).where(Assinatura.usuario_id == usuario.id,
                                                 Assinatura.status.in_(STATUS_VIGENTES))):
        a.status = StatusAssinatura.CANCELADA
        a.cancelada_em = agora()
        cancelar_faturas_pendentes(db, a)
    for ag in db.scalars(select(Agendamento).where(Agendamento.usuario_id == usuario.id,
                                                   Agendamento.status == StatusAgendamento.AGENDADO)):
        ag.status = StatusAgendamento.CANCELADO
        ag.cancelado_em = agora()
    for m in db.scalars(select(MetodoPagamento).where(MetodoPagamento.usuario_id == usuario.id)):
        db.delete(m)
    usuario.nome = "Usuário removido"
    usuario.email = f"removido-{usuario.id}@anonimizado.fevira"
    usuario.cpf_criptografado = None
    usuario.cpf_hash = None
    usuario.telefone = None
    usuario.data_nascimento = None
    usuario.latitude = usuario.longitude = None
    usuario.ativo = False
    usuario.senha_hash = hash_senha(agora().isoformat() + "x1")
    if usuario.perfil_saude:
        db.delete(usuario.perfil_saude)
    auditoria.registrar(db, "LGPD_EXCLUSAO", usuario=usuario, entidade="usuario", entidade_id=usuario.id,
                        ip=ip_cliente(request))
    db.commit()
    return {"mensagem": "Sua conta foi excluída e seus dados pessoais foram anonimizados."}


# ---------------------------------------------------------------- administração
@router.get("/api/admin/usuarios", response_model=schemas.PaginaUsuarios, summary="Pesquisar usuários (admin)")
def listar_usuarios(
    q: str | None = Query(None, description="Busca por nome ou e-mail"),
    perfil: Perfil | None = None,
    ativo: bool | None = None,
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    _: Usuario = Depends(apenas_admin),
    db: Session = Depends(get_db),
):
    consulta = select(Usuario)
    if q:
        termo = f"%{q.strip().lower()}%"
        consulta = consulta.where(or_(func.lower(Usuario.nome).like(termo), func.lower(Usuario.email).like(termo)))
    if perfil:
        consulta = consulta.where(Usuario.perfil == perfil)
    if ativo is not None:
        consulta = consulta.where(Usuario.ativo.is_(ativo))
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    itens = db.scalars(consulta.order_by(Usuario.nome).offset((pagina - 1) * por_pagina).limit(por_pagina))
    return {"total": total, "itens": [usuario_detalhe(u) for u in itens]}


@router.post("/api/admin/usuarios", response_model=schemas.UsuarioDetalhe, status_code=201,
             summary="Criar administrador ou usuário de unidade parceira (admin)")
def criar_usuario(dados: schemas.AdminCriarUsuario, request: Request, admin: Usuario = Depends(apenas_admin),
                  db: Session = Depends(get_db)):
    if db.scalar(select(Usuario.id).where(Usuario.email == dados.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
    if dados.unidade_id and db.get(Unidade, dados.unidade_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unidade não encontrada.")
    usuario = Usuario(nome=dados.nome, email=dados.email.lower(), senha_hash=hash_senha(dados.senha),
                      perfil=dados.perfil, unidade_id=dados.unidade_id if dados.perfil == Perfil.PARCEIRO else None,
                      deve_trocar_senha=True, consentimento_lgpd_em=None)
    db.add(usuario)
    db.flush()
    auditoria.registrar(db, "USUARIO_CRIADO", usuario=admin, entidade="usuario", entidade_id=usuario.id,
                        detalhes={"perfil": dados.perfil.value}, ip=ip_cliente(request))
    db.commit()
    db.refresh(usuario)
    return usuario_detalhe(usuario)


@router.patch("/api/admin/usuarios/{usuario_id}", response_model=schemas.UsuarioDetalhe,
              summary="Ativar/desativar usuário ou alterar perfil (admin)")
def atualizar_usuario(usuario_id: int, dados: schemas.AdminAtualizarUsuario, request: Request,
                      admin: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado.")
    if usuario.id == admin.id and (dados.ativo is False or (dados.perfil and dados.perfil != Perfil.ADMIN)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Você não pode desativar ou remover o perfil de administrador da sua própria conta.")
    alteracoes = dados.model_dump(exclude_unset=True)
    novo_perfil = alteracoes.get("perfil", usuario.perfil)
    perfis_envolvidos = (novo_perfil, usuario.perfil)
    if ("perfil" in alteracoes and novo_perfil != usuario.perfil
            and (Perfil.MEMBRO in perfis_envolvidos or Perfil.EMPRESA in perfis_envolvidos)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Só é possível alternar entre os perfis ADMIN e PARCEIRO.")
    unidade_id = alteracoes.get("unidade_id", usuario.unidade_id)
    if novo_perfil == Perfil.PARCEIRO and (not unidade_id or db.get(Unidade, unidade_id) is None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Informe uma unidade válida para o parceiro.")
    for campo, valor in alteracoes.items():
        setattr(usuario, campo, valor)
    if novo_perfil != Perfil.PARCEIRO:
        usuario.unidade_id = None
    auditoria.registrar(db, "USUARIO_ATUALIZADO", usuario=admin, entidade="usuario", entidade_id=usuario.id,
                        detalhes=alteracoes, ip=ip_cliente(request))
    db.commit()
    db.refresh(usuario)
    return usuario_detalhe(usuario)
