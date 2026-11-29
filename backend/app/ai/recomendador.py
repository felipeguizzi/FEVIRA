"""Motor de recomendação do Fevira (componente de IA / otimização).

1. **Recomendação de planos** – otimização multicritério: estima a necessidade mensal de consultas
   e exames do usuário (perfil de saúde + histórico real de uso) e pontua cada plano pela cobertura,
   adequação (pronto-socorro, hospitais, especialidades disponíveis na rede) e custo-benefício
   em relação ao orçamento e ao custo particular avulso.

2. **Recomendação de unidades** – modelo híbrido de aprendizado de máquina:
   * filtragem baseada em conteúdo (TF-IDF + similaridade do cosseno entre o perfil do usuário e os
     serviços/descrições das unidades);
   * filtragem colaborativa item-item (similaridade do cosseno na matriz usuários × unidades,
     construída a partir das utilizações e avaliações reais da rede);
   * qualidade (média bayesiana das avaliações) e proximidade geográfica (decaimento exponencial).

Regra RNF10: só são recomendadas unidades cobertas pelo plano do usuário e dados atualizados do banco.
"""
from __future__ import annotations

import math
import unicodedata
from collections import defaultdict
from datetime import timedelta

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.utils import agora, brl, distancia_km, idade_em
from ..models import (
    Agendamento,
    Avaliacao,
    FrequenciaUso,
    Plano,
    Servico,
    StatusAgendamento,
    StatusAssinatura,
    Unidade,
    Usuario,
    Utilizacao,
)
from ..services.assinaturas import assinatura_vigente

# Preços de referência do atendimento particular avulso (média de mercado usada na simulação de custo)
PRECO_CONSULTA_AVULSA = 250.0
PRECO_EXAME_AVULSO = 180.0
PRECO_PRONTO_SOCORRO_AVULSO = 600.0

# Mapeia condições crônicas comuns para especialidades da rede
CONDICAO_PARA_ESPECIALIDADE = {
    "diabetes": ["Endocrinologia", "Exames laboratoriais"],
    "hipertensao": ["Cardiologia", "Eletrocardiograma"],
    "cardiopatia": ["Cardiologia", "Ecocardiograma", "Eletrocardiograma"],
    "asma": ["Pneumologia"],
    "ansiedade": ["Psiquiatria", "Psicologia"],
    "depressao": ["Psiquiatria", "Psicologia"],
    "obesidade": ["Endocrinologia", "Nutrição"],
    "gestacao": ["Ginecologia e Obstetrícia", "Ultrassonografia"],
    "artrite": ["Ortopedia", "Reumatologia"],
    "colesterol": ["Cardiologia", "Exames laboratoriais"],
    "enxaqueca": ["Neurologia"],
    "tireoide": ["Endocrinologia", "Ultrassonografia"],
    "alergia": ["Dermatologia", "Pneumologia"],
}


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return sem_acento.lower().strip()


def _lista(valor: str | None) -> list[str]:
    return [v.strip() for v in (valor or "").split(",") if v.strip()]


# ====================================================================== planos
def estimar_uso(db: Session, usuario: Usuario) -> dict:
    perfil = usuario.perfil_saude
    frequencia = perfil.frequencia_uso if perfil else FrequenciaUso.MEDIA
    condicoes = _lista(perfil.condicoes_cronicas) if perfil else []
    idade = idade_em(usuario.data_nascimento) if usuario.data_nascimento else None

    consultas = {FrequenciaUso.BAIXA: 1.0, FrequenciaUso.MEDIA: 2.0, FrequenciaUso.ALTA: 4.0}[frequencia]
    exames = {FrequenciaUso.BAIXA: 0.5, FrequenciaUso.MEDIA: 1.0, FrequenciaUso.ALTA: 3.0}[frequencia]
    consultas += 0.5 * min(len(condicoes), 4)
    exames += 0.75 * min(len(condicoes), 4)
    if idade is not None and idade >= 60:
        consultas += 1
        exames += 1

    # Histórico real dos últimos 90 dias (consultas e exames realizados ou agendados)
    desde = agora() - timedelta(days=90)
    historico = dict(db.execute(
        select(Servico.categoria, func.count(Agendamento.id))
        .join(Servico, Servico.id == Agendamento.servico_id)
        .where(Agendamento.usuario_id == usuario.id, Agendamento.data_hora >= desde,
               Agendamento.status.in_((StatusAgendamento.REALIZADO, StatusAgendamento.AGENDADO,
                                       StatusAgendamento.FALTOU)))
        .group_by(Servico.categoria)
    ).all())
    hist_consultas = sum(v for k, v in historico.items() if getattr(k, "value", k) == "CONSULTA") / 3
    hist_exames = sum(v for k, v in historico.items() if getattr(k, "value", k) == "EXAME") / 3
    usou_historico = bool(historico)
    if usou_historico:
        consultas = 0.6 * hist_consultas + 0.4 * consultas
        exames = 0.6 * hist_exames + 0.4 * exames

    precisa_ps = bool(condicoes) or (idade is not None and idade >= 60) or frequencia == FrequenciaUso.ALTA
    return {
        "consultas_mes": round(consultas, 1),
        "exames_mes": round(exames, 1),
        "precisa_pronto_socorro": precisa_ps,
        "prefere_hospitais": bool(perfil and perfil.prefere_hospitais),
        "considerou_historico": usou_historico,
        "idade": idade,
        "condicoes": condicoes,
        "frequencia": frequencia.value,
        "orcamento": float(perfil.orcamento_mensal) if perfil and perfil.orcamento_mensal else None,
        "especialidades": _lista(perfil.especialidades_interesse) if perfil else [],
    }


def _especialidades_desejadas(uso: dict) -> list[str]:
    desejadas = list(uso["especialidades"])
    for condicao in uso["condicoes"]:
        desejadas += CONDICAO_PARA_ESPECIALIDADE.get(normalizar(condicao), [])
    vistos, unicas = set(), []
    for e in desejadas:
        if normalizar(e) not in vistos:
            vistos.add(normalizar(e))
            unicas.append(e)
    return unicas


def recomendar_planos(db: Session, usuario: Usuario) -> dict:
    uso = estimar_uso(db, usuario)
    planos = list(db.scalars(select(Plano).where(Plano.ativo.is_(True)).order_by(Plano.nivel, Plano.preco_mensal)))
    desejadas = _especialidades_desejadas(uso)
    desejadas_norm = {normalizar(e) for e in desejadas}

    # Quantas especialidades desejadas existem na rede acessível a cada nível
    unidades = list(db.scalars(select(Unidade).where(Unidade.ativo.is_(True))))
    disponiveis_por_nivel: dict[int, set[str]] = defaultdict(set)
    for u in unidades:
        for nivel in range(u.nivel_rede, 4):
            disponiveis_por_nivel[nivel].update(normalizar(s.nome) for s in u.servicos)

    custo_avulso = (uso["consultas_mes"] * PRECO_CONSULTA_AVULSA + uso["exames_mes"] * PRECO_EXAME_AVULSO
                    + (0.15 * PRECO_PRONTO_SOCORRO_AVULSO if uso["precisa_pronto_socorro"] else 0))

    resultados = []
    for plano in planos:
        motivos: list[str] = []

        def cobertura(necessidade: float, limite: int | None) -> float:
            if necessidade <= 0:
                return 1.0
            return 1.0 if limite is None else min(limite / necessidade, 1.0)

        c_cons = cobertura(uso["consultas_mes"], plano.limite_consultas_mes)
        c_exam = cobertura(uso["exames_mes"], plano.limite_exames_mes)
        if c_cons >= 1 and c_exam >= 1:
            motivos.append("Cobre toda a sua necessidade estimada de consultas e exames.")
        else:
            motivos.append(f"Cobre cerca de {round(100 * (c_cons + c_exam) / 2)}% do seu uso estimado.")

        extra = 1.0
        if uso["precisa_pronto_socorro"]:
            if plano.inclui_pronto_socorro:
                motivos.append("Inclui pronto-socorro, recomendado para o seu perfil.")
            else:
                extra -= 0.5
                motivos.append("Não inclui pronto-socorro, que é recomendado para o seu perfil.")
        if uso["prefere_hospitais"]:
            if plano.nivel >= 2:
                motivos.append("Dá acesso a hospitais da rede, conforme sua preferência.")
            else:
                extra -= 0.3
        if desejadas_norm:
            acessiveis = desejadas_norm & disponiveis_por_nivel.get(plano.nivel, set())
            fracao_rede = len(acessiveis) / len(desejadas_norm)
            if fracao_rede == 1:
                motivos.append("Todas as especialidades do seu interesse estão na rede deste plano.")
            elif acessiveis:
                motivos.append(f"{len(acessiveis)} de {len(desejadas_norm)} especialidades de interesse disponíveis.")
        else:
            fracao_rede = min(1.0, len(disponiveis_por_nivel.get(plano.nivel, set())) / 20)

        preco = plano.preco_mensal
        if uso["orcamento"]:
            if preco <= uso["orcamento"]:
                custo_score = 1.0 - 0.3 * (preco / uso["orcamento"])
                motivos.append("Dentro do seu orçamento mensal.")
            else:
                excesso = (preco - uso["orcamento"]) / uso["orcamento"]
                custo_score = max(0.0, 0.5 - excesso)
                motivos.append(f"Acima do seu orçamento em {brl(preco - uso['orcamento'])}.")
        else:
            custo_score = max(0.0, 1.0 - preco / 500)

        economia = round(custo_avulso - preco, 2)
        if economia > 0:
            motivos.append(f"Economia estimada de {brl(economia)}/mês em relação ao atendimento particular.")

        pontuacao = 100 * (0.32 * c_cons + 0.23 * c_exam + 0.15 * fracao_rede + 0.15 * max(extra, 0)
                           + 0.15 * custo_score)
        resultados.append({"plano": plano, "pontuacao": round(pontuacao, 1), "motivos": motivos,
                           "custo_estimado_avulso": round(custo_avulso, 2), "economia_estimada": economia})

    resultados.sort(key=lambda r: (-r["pontuacao"], r["plano"].preco_mensal))
    for i, r in enumerate(resultados):
        r["recomendado"] = i == 0
    perfil_considerado = {k: uso[k] for k in ("idade", "frequencia", "condicoes", "orcamento", "especialidades",
                                               "prefere_hospitais")}
    perfil_considerado["especialidades_relacionadas"] = desejadas
    uso_estimado = {k: uso[k] for k in ("consultas_mes", "exames_mes", "precisa_pronto_socorro",
                                         "considerou_historico")}
    return {"perfil_considerado": perfil_considerado, "uso_estimado": uso_estimado, "recomendacoes": resultados}


# ====================================================================== unidades
def _texto_unidade(u: Unidade) -> str:
    return normalizar(" ".join([u.tipo.value, u.nome, u.descricao, u.bairro] + [s.nome for s in u.servicos]))


def _matriz_interacoes(db: Session, unidade_ids: list[int]) -> tuple[np.ndarray, list[int]]:
    """Matriz usuários × unidades com peso implícito (utilizações) e explícito (avaliações)."""
    indice = {uid: j for j, uid in enumerate(unidade_ids)}
    pesos: dict[tuple[int, int], float] = defaultdict(float)
    for usuario_id, unidade_id, total in db.execute(
            select(Utilizacao.usuario_id, Utilizacao.unidade_id, func.count(Utilizacao.id))
            .group_by(Utilizacao.usuario_id, Utilizacao.unidade_id)):
        if unidade_id in indice:
            pesos[(usuario_id, unidade_id)] += math.log1p(total)
    for usuario_id, unidade_id, nota in db.execute(
            select(Avaliacao.usuario_id, Avaliacao.unidade_id, func.avg(Avaliacao.nota))
            .group_by(Avaliacao.usuario_id, Avaliacao.unidade_id)):
        if unidade_id in indice:
            pesos[(usuario_id, unidade_id)] += (float(nota) - 3) / 2  # -1 (ruim) a +1 (ótima)
    usuarios = sorted({u for u, _ in pesos})
    linha = {u: i for i, u in enumerate(usuarios)}
    matriz = np.zeros((len(usuarios), len(unidade_ids)))
    for (u, unidade_id), peso in pesos.items():
        matriz[linha[u], indice[unidade_id]] = peso
    return matriz, usuarios


def recomendar_unidades(db: Session, usuario: Usuario, latitude: float | None = None,
                        longitude: float | None = None, limite: int = 6) -> dict:
    assinatura = assinatura_vigente(db, usuario.id)
    plano = assinatura.plano if assinatura and assinatura.status == StatusAssinatura.ATIVA else None
    nivel_maximo = plano.nivel if plano else 1
    lat = latitude if latitude is not None else usuario.latitude
    lng = longitude if longitude is not None else usuario.longitude

    unidades = list(db.scalars(select(Unidade).where(Unidade.ativo.is_(True)).order_by(Unidade.id)))
    if not unidades:
        return {"plano_atual": plano.nome if plano else None, "nivel_maximo": nivel_maximo, "itens": []}
    ids = [u.id for u in unidades]

    # ---- conteúdo (TF-IDF)
    uso = estimar_uso(db, usuario)
    desejadas = _especialidades_desejadas(uso)
    usados = [nome for (nome,) in db.execute(
        select(Servico.nome).join(Agendamento, Agendamento.servico_id == Servico.id)
        .where(Agendamento.usuario_id == usuario.id, Agendamento.status == StatusAgendamento.REALIZADO))]
    consulta_usuario = normalizar(" ".join(desejadas + usados + (["hospital"] if uso["prefere_hospitais"] else [])))
    vetorizador = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    docs = vetorizador.fit_transform([_texto_unidade(u) for u in unidades] + [consulta_usuario or "clinica geral"])
    conteudo = cosine_similarity(docs[-1], docs[:-1]).ravel()
    if conteudo.max() > 0:
        conteudo = conteudo / conteudo.max()

    # ---- colaborativa item-item
    matriz, usuarios_matriz = _matriz_interacoes(db, ids)
    colaborativo = np.zeros(len(ids))
    if usuario.id in usuarios_matriz and matriz.shape[0] > 1:
        similaridade_itens = cosine_similarity(matriz.T)
        np.fill_diagonal(similaridade_itens, 0)
        perfil_usuario = matriz[usuarios_matriz.index(usuario.id)]
        colaborativo = similaridade_itens @ np.clip(perfil_usuario, 0, None)
        if colaborativo.max() > 0:
            colaborativo = colaborativo / colaborativo.max()

    # ---- qualidade (média bayesiana)
    stats = dict((uid, (float(m), int(n))) for uid, m, n in db.execute(
        select(Avaliacao.unidade_id, func.avg(Avaliacao.nota), func.count(Avaliacao.id))
        .group_by(Avaliacao.unidade_id)))
    media_global = (sum(m * n for m, n in stats.values()) / sum(n for _, n in stats.values())) if stats else 4.0
    peso_previo = 5
    qualidade = np.array([
        ((peso_previo * media_global + stats[u.id][0] * stats[u.id][1]) / (peso_previo + stats[u.id][1])
         if u.id in stats else media_global)
        for u in unidades
    ])
    qualidade_norm = (qualidade - 1) / 4

    # ---- proximidade
    distancias = [distancia_km(lat, lng, u.latitude, u.longitude) if lat is not None and lng is not None else None
                  for u in unidades]
    proximidade = np.array([math.exp(-d / 8) if d is not None else 0 for d in distancias])

    pesos = {"conteudo": 0.35, "colaborativo": 0.25, "qualidade": 0.25, "proximidade": 0.15}
    if lat is None or lng is None:
        pesos["proximidade"] = 0
    if not colaborativo.any():
        pesos["colaborativo"] = 0
    soma = sum(pesos.values())
    pontuacoes = (pesos["conteudo"] * conteudo + pesos["colaborativo"] * colaborativo
                  + pesos["qualidade"] * qualidade_norm + pesos["proximidade"] * proximidade) / soma

    desejadas_norm = {normalizar(e) for e in desejadas}
    candidatos = []
    for i, u in enumerate(unidades):
        if u.nivel_rede > nivel_maximo:  # RNF10 - nunca recomendar fora da cobertura
            continue
        motivos = []
        em_comum = [s.nome for s in u.servicos if normalizar(s.nome) in desejadas_norm]
        if em_comum:
            motivos.append("Oferece " + ", ".join(em_comum[:3]) + ", alinhado ao seu perfil.")
        if colaborativo[i] > 0.3:
            motivos.append("Beneficiários com histórico parecido com o seu também utilizaram esta unidade.")
        if u.id in stats and stats[u.id][1] >= 1:
            motivos.append(f"Avaliação média {stats[u.id][0]:.1f}/5 ({stats[u.id][1]} avaliações).")
        if distancias[i] is not None:
            motivos.append(f"A {distancias[i]:.1f} km da sua localização.")
        if not motivos:
            motivos.append("Unidade coberta pelo seu plano.")
        candidatos.append((float(pontuacoes[i]), u, distancias[i], motivos))

    candidatos.sort(key=lambda c: -c[0])
    return {
        "plano_atual": plano.nome if plano else None,
        "nivel_maximo": nivel_maximo,
        "itens": [{"unidade": u, "pontuacao": round(100 * p, 1), "distancia": d, "motivos": m}
                  for p, u, d, m in candidatos[:limite]],
    }
