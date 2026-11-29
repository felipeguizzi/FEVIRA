"""Componente de Inteligência Artificial: recomendações e assistente virtual."""
import pytest
from conftest import cadastrar_membro, membro_com_plano

from app.ai.assistente import classificar


def test_recomendacao_de_planos_respeita_perfil(client):
    headers, _ = cadastrar_membro(client)
    client.put("/api/me/perfil-saude", headers=headers, json={
        "frequencia_uso": "BAIXA", "condicoes_cronicas": [], "especialidades_interesse": ["Dermatologia"],
        "orcamento_mensal": 100, "prefere_hospitais": False})
    rec = client.get("/api/ia/recomendacoes/planos", headers=headers).json()
    assert rec["recomendacoes"][0]["plano"]["slug"] == "basico"
    assert rec["recomendacoes"][0]["recomendado"] is True
    assert rec["recomendacoes"][0]["motivos"]

    client.put("/api/me/perfil-saude", headers=headers, json={
        "frequencia_uso": "ALTA", "condicoes_cronicas": ["Hipertensão", "Diabetes"],
        "especialidades_interesse": ["Cardiologia", "Endocrinologia"], "orcamento_mensal": 500,
        "prefere_hospitais": True})
    rec = client.get("/api/ia/recomendacoes/planos", headers=headers).json()
    assert rec["recomendacoes"][0]["plano"]["slug"] in ("intermediario", "premium")
    assert rec["uso_estimado"]["precisa_pronto_socorro"] is True
    assert "Eletrocardiograma" in rec["perfil_considerado"]["especialidades_relacionadas"]


def test_recomendacao_de_unidades_somente_cobertas(client):
    """RNF10 - a IA nunca recomenda unidades incompatíveis com a assinatura."""
    headers, _ = membro_com_plano(client, "basico")
    client.patch("/api/me", headers=headers, json={"latitude": -23.5654, "longitude": -46.6928})
    rec = client.get("/api/ia/recomendacoes/unidades", headers=headers, params={"limite": 20}).json()
    assert rec["nivel_maximo"] == 1 and rec["recomendacoes"]
    assert all(r["unidade"]["nivel_rede"] == 1 for r in rec["recomendacoes"])
    assert all(r["unidade"]["coberta_pelo_meu_plano"] for r in rec["recomendacoes"])
    pontuacoes = [r["pontuacao"] for r in rec["recomendacoes"]]
    assert pontuacoes == sorted(pontuacoes, reverse=True)


def test_recomendacao_colaborativa_para_usuario_com_historico(client, maria):
    rec = client.get("/api/ia/recomendacoes/unidades", headers=maria).json()
    assert rec["plano_atual"] == "Premium" and len(rec["recomendacoes"]) == 6
    motivos = " ".join(m for r in rec["recomendacoes"] for m in r["motivos"])
    assert "Cardiologia" in motivos or "Dermatologia" in motivos


@pytest.mark.parametrize("frase,intencao", [
    ("oi, bom dia", "saudacao"), ("qual é o meu plano?", "meu_plano"),
    ("quantas consultas ainda tenho esse mes", "cotas"), ("quero marcar um exame", "como_agendar"),
    ("tem dermatologista perto?", "unidades_proximas"), ("qual plano vc recomenda pra mim", "recomendacao"),
    ("quanto custa cada plano", "comparar_planos"), ("minha fatura está atrasada", "fatura"),
    ("o plano cobre emergência?", "pronto_socorro"), ("tem carencia", "carencia"),
    ("quero falar com um atendente", "suporte"), ("como desmarco a consulta", "cancelar_agendamento"),
    ("meus dados estão protegidos pela lgpd?", "privacidade"), ("carterinha digital", "carteirinha"),
])
def test_classificador_de_intencoes(frase, intencao):
    previsto, confianca = classificar(frase)
    assert previsto == intencao and confianca >= 0.3


def test_assistente_respostas_contextuais(client, maria):
    r = client.post("/api/ia/assistente", headers=maria, json={"mensagem": "Qual é o meu plano?"}).json()
    assert "Premium" in r["resposta"] and r["intencao"] == "meu_plano"
    r = client.post("/api/ia/assistente", headers=maria, json={"mensagem": "tem cardiologista perto?"}).json()
    assert "Cardiologia" in r["resposta"] and "km" in r["resposta"]
    r = client.post("/api/ia/assistente", headers=maria, json={"mensagem": "qual plano é melhor pra mim?"}).json()
    assert "Estimei" in r["resposta"]
    r = client.post("/api/ia/assistente", headers=maria, json={"mensagem": "qual a previsão do tempo amanhã?"}).json()
    assert r["intencao"] == "nao_entendido" and r["acoes"][0]["link"] == "/app/suporte"
    historico = client.get("/api/ia/assistente/historico", headers=maria).json()
    assert historico["itens"][-1]["pergunta"] == "qual a previsão do tempo amanhã?"


def test_assistente_validacao(client, maria):
    assert client.post("/api/ia/assistente", headers=maria, json={"mensagem": ""}).status_code == 422
    assert client.post("/api/ia/assistente", headers=maria, json={"mensagem": "x" * 501}).status_code == 422
