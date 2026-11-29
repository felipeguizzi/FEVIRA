"""Endpoints do componente de Inteligência Artificial (RF08-IA / UC11 / UC12)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..ai.assistente import SUGESTOES_PADRAO, responder
from ..ai.recomendador import recomendar_planos, recomendar_unidades
from ..db import get_db
from ..deps import apenas_membro, ip_cliente
from ..models import InteracaoAssistente, Usuario
from ..services import auditoria
from ..services.serializacao import (
    estatisticas_avaliacao,
    planos_por_nivel,
    unidade_saida,
)
from .planos import _saida as plano_saida

router = APIRouter(prefix="/api/ia", tags=["Inteligência Artificial"])


@router.get("/recomendacoes/planos", response_model=schemas.RecomendacoesPlanosSaida,
            summary="Plano ideal para o meu perfil")
def planos_recomendados(usuario: Usuario = Depends(apenas_membro), db: Session = Depends(get_db)):
    resultado = recomendar_planos(db, usuario)
    return {
        "perfil_considerado": resultado["perfil_considerado"],
        "uso_estimado": resultado["uso_estimado"],
        "recomendacoes": [
            {**{k: v for k, v in r.items() if k != "plano"}, "plano": plano_saida(db, r["plano"])}
            for r in resultado["recomendacoes"]
        ],
    }


@router.get("/recomendacoes/unidades", response_model=schemas.RecomendacoesUnidadesSaida,
            summary="Unidades recomendadas (cobertas pelo meu plano)")
def unidades_recomendadas(
    latitude: float | None = Query(None, ge=-90, le=90),
    longitude: float | None = Query(None, ge=-180, le=180),
    limite: int = Query(6, ge=1, le=20),
    usuario: Usuario = Depends(apenas_membro),
    db: Session = Depends(get_db),
):
    resultado = recomendar_unidades(db, usuario, latitude, longitude, limite)
    ids = [i["unidade"].id for i in resultado["itens"]]
    stats = estatisticas_avaliacao(db, ids)
    minimos = planos_por_nivel(db)
    return {
        "plano_atual": resultado["plano_atual"],
        "nivel_maximo": resultado["nivel_maximo"],
        "recomendacoes": [
            {"unidade": unidade_saida(i["unidade"], stats, i["distancia"], resultado["nivel_maximo"], minimos),
             "pontuacao": i["pontuacao"], "motivos": i["motivos"]}
            for i in resultado["itens"]
        ],
    }


@router.post("/assistente", response_model=schemas.RespostaAssistente, summary="Conversar com o assistente virtual")
def assistente(dados: schemas.PerguntaAssistente, request: Request, usuario: Usuario = Depends(apenas_membro),
               db: Session = Depends(get_db)):
    resposta = responder(db, usuario, dados.mensagem.strip())
    db.add(InteracaoAssistente(usuario_id=usuario.id, pergunta=dados.mensagem.strip()[:500],
                               resposta=resposta["resposta"], intencao=resposta["intencao"],
                               confianca=resposta["confianca"]))
    auditoria.registrar(db, "ASSISTENTE_CONSULTA", usuario=usuario, entidade="ia",
                        detalhes={"intencao": resposta["intencao"]}, ip=ip_cliente(request))
    db.commit()
    return resposta


@router.get("/assistente/historico", summary="Histórico da conversa com o assistente")
def historico_assistente(limite: int = Query(30, ge=1, le=100), usuario: Usuario = Depends(apenas_membro),
                         db: Session = Depends(get_db)):
    itens = list(db.scalars(select(InteracaoAssistente).where(InteracaoAssistente.usuario_id == usuario.id)
                            .order_by(InteracaoAssistente.id.desc()).limit(limite)))
    return {
        "sugestoes": SUGESTOES_PADRAO,
        "itens": [{"id": i.id, "pergunta": i.pergunta, "resposta": i.resposta, "intencao": i.intencao,
                   "criado_em": i.criado_em} for i in reversed(itens)],
    }
