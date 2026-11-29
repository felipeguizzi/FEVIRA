"""Catálogo e comparação de planos (RF03 / UC02) e CRUD administrativo de planos."""
from __future__ import annotations

import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..db import get_db
from ..deps import apenas_admin, ip_cliente
from ..models import Assinatura, Plano, Unidade, Usuario
from ..services import auditoria
from ..services.assinaturas import STATUS_VIGENTES

router = APIRouter(prefix="/api/planos", tags=["Planos"])


def _slug(nome: str) -> str:
    base = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", base).strip("-")


def _saida(db: Session, plano: Plano) -> schemas.PlanoSaida:
    total = db.scalar(select(func.count(Unidade.id)).where(Unidade.ativo.is_(True), Unidade.nivel_rede <= plano.nivel))
    return schemas.PlanoSaida.model_validate(plano).model_copy(update={"unidades_disponiveis": total or 0})


@router.get("", response_model=list[schemas.PlanoSaida], summary="Listar planos (público)")
def listar(incluir_inativos: bool = False, db: Session = Depends(get_db)):
    consulta = select(Plano).order_by(Plano.nivel, Plano.preco_mensal)
    if not incluir_inativos:
        consulta = consulta.where(Plano.ativo.is_(True))
    return [_saida(db, p) for p in db.scalars(consulta)]


@router.get("/{plano_id}", response_model=schemas.PlanoSaida, summary="Detalhar plano")
def detalhar(plano_id: int, db: Session = Depends(get_db)):
    plano = db.get(Plano, plano_id)
    if plano is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plano não encontrado.")
    return _saida(db, plano)


@router.post("", response_model=schemas.PlanoSaida, status_code=201, summary="Criar plano (admin)")
def criar(dados: schemas.PlanoEntrada, request: Request, admin: Usuario = Depends(apenas_admin),
          db: Session = Depends(get_db)):
    if db.scalar(select(Plano.id).where(func.lower(Plano.nome) == dados.nome.strip().lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um plano com este nome.")
    plano = Plano(**dados.model_dump(), slug=_slug(dados.nome))
    plano.nome = dados.nome.strip()
    db.add(plano)
    db.flush()
    auditoria.registrar(db, "PLANO_CRIADO", usuario=admin, entidade="plano", entidade_id=plano.id,
                        detalhes={"nome": plano.nome, "preco": plano.preco_mensal}, ip=ip_cliente(request))
    db.commit()
    return _saida(db, plano)


@router.put("/{plano_id}", response_model=schemas.PlanoSaida, summary="Atualizar plano (admin)")
def atualizar(plano_id: int, dados: schemas.PlanoEntrada, request: Request, admin: Usuario = Depends(apenas_admin),
              db: Session = Depends(get_db)):
    plano = db.get(Plano, plano_id)
    if plano is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plano não encontrado.")
    duplicado = db.scalar(select(Plano.id).where(func.lower(Plano.nome) == dados.nome.strip().lower(),
                                                 Plano.id != plano_id))
    if duplicado:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um plano com este nome.")
    antes = {"preco": plano.preco_mensal, "ativo": plano.ativo}
    for campo, valor in dados.model_dump().items():
        setattr(plano, campo, valor)
    plano.nome = dados.nome.strip()
    plano.slug = _slug(plano.nome)
    auditoria.registrar(db, "PLANO_ATUALIZADO", usuario=admin, entidade="plano", entidade_id=plano.id,
                        detalhes={"antes": antes, "depois": {"preco": plano.preco_mensal, "ativo": plano.ativo}},
                        ip=ip_cliente(request))
    db.commit()
    return _saida(db, plano)


@router.delete("/{plano_id}", response_model=schemas.Mensagem, summary="Excluir ou desativar plano (admin)")
def excluir(plano_id: int, request: Request, admin: Usuario = Depends(apenas_admin), db: Session = Depends(get_db)):
    plano = db.get(Plano, plano_id)
    if plano is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plano não encontrado.")
    em_uso = db.scalar(select(func.count(Assinatura.id)).where(Assinatura.plano_id == plano_id))
    vigentes = db.scalar(select(func.count(Assinatura.id)).where(
        Assinatura.plano_id == plano_id, Assinatura.status.in_(STATUS_VIGENTES)))
    if em_uso:
        # Mantém o histórico: o plano deixa de ser vendido, mas assinaturas vigentes continuam válidas.
        plano.ativo = False
        mensagem = (f"O plano possui histórico de assinaturas ({vigentes} vigentes) e foi desativado para novas "
                    "contratações.")
        acao = "PLANO_DESATIVADO"
    else:
        db.delete(plano)
        mensagem = "Plano excluído."
        acao = "PLANO_EXCLUIDO"
    auditoria.registrar(db, acao, usuario=admin, entidade="plano", entidade_id=plano_id, ip=ip_cliente(request))
    db.commit()
    return {"mensagem": mensagem}
