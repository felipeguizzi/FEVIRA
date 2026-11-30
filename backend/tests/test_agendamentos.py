"""Módulo 2 - Rede credenciada, agendamentos, histórico e avaliações (Sprint 05)."""
from datetime import timedelta

from conftest import (
    cadastrar_membro,
    membro_com_plano,
    proximo_dia_util,
    servico_id,
    unidade,
)

from app.core.utils import agora
from app.db import SessionLocal
from app.models import Agendamento


def _agendar(client, headers, un, servico, momento, **extra):
    return client.post("/api/agendamentos", headers=headers, json={
        "unidade_id": un["id"], "servico_id": servico_id(un, servico), "data_hora": momento.isoformat(), **extra})


def test_agendamento_com_sucesso_e_listagem(client):
    headers, _ = membro_com_plano(client, "intermediario")
    un = unidade(client, "CardioCare")
    momento = proximo_dia_util(2, 9)
    r = _agendar(client, headers, un, "Cardiologia", momento, observacoes="Primeira consulta")
    assert r.status_code == 201, r.text
    ag = r.json()
    assert ag["status"] == "AGENDADO" and ag["pode_cancelar"] is True
    futuros = client.get("/api/agendamentos", params={"periodo": "futuros"}, headers=headers).json()
    assert futuros["total"] == 1
    cotas = {c["categoria"]: c for c in client.get(
        "/api/cotas", params={"referencia": momento.date().isoformat()}, headers=headers).json()}
    assert cotas["CONSULTA"]["usados"] == 1 and cotas["CONSULTA"]["restantes"] == 5


def test_regras_de_agendamento(client):
    sem_plano, _ = cadastrar_membro(client)
    un = unidade(client, "CardioCare")
    r = _agendar(client, sem_plano, un, "Cardiologia", proximo_dia_util())
    assert r.status_code == 422 and "plano ativo" in r.text

    basico, _ = membro_com_plano(client, "basico")
    r = _agendar(client, basico, un, "Cardiologia", proximo_dia_util())  # CardioCare é nível 2
    assert r.status_code == 422 and "não cobre esta unidade" in r.text

    headers, _ = membro_com_plano(client, "intermediario")
    casos = [
        (proximo_dia_util(2, 22), "fora do funcionamento"),
        (agora() + timedelta(minutes=20), "antecedência"),
        (proximo_dia_util(70), "até 60 dias"),
    ]
    for momento, trecho in casos:
        momento = momento.replace(minute=0, second=0, microsecond=0)
        r = _agendar(client, headers, un, "Cardiologia", momento)
        assert r.status_code == 422 and trecho in r.text, (momento, r.text)
    r = client.post("/api/agendamentos", headers=headers, json={
        "unidade_id": un["id"], "servico_id": servico_id(un, "Cardiologia"),
        "data_hora": proximo_dia_util().replace(minute=30).isoformat()})
    assert r.status_code == 422 and "horários cheios" in r.text
    outro = unidade(client, "Olhar Claro")
    r = client.post("/api/agendamentos", headers=headers, json={
        "unidade_id": un["id"], "servico_id": servico_id(outro, "Oftalmologia"),
        "data_hora": proximo_dia_util().isoformat()})
    assert r.status_code == 422 and "não é oferecido" in r.text


def test_domingo_fechado_para_clinicas(client):
    headers, _ = membro_com_plano(client, "intermediario")
    un = unidade(client, "CardioCare")
    domingo = proximo_dia_util(2)
    while domingo.weekday() != 6:
        domingo += timedelta(days=1)
    r = _agendar(client, headers, un, "Cardiologia", domingo)
    assert r.status_code == 422 and "domingos" in r.text


def test_conflito_capacidade_e_cota(client):
    headers, _ = membro_com_plano(client, "basico")  # 3 consultas/mês
    un = unidade(client, "Olhar Claro")
    momento = proximo_dia_util(3, 10)
    assert _agendar(client, headers, un, "Oftalmologia", momento).status_code == 201
    r = _agendar(client, headers, un, "Clínica Geral", momento)
    assert r.status_code == 409 and "mesmo horário" in r.text
    # capacidade do horário (4 vagas): outros 3 beneficiários lotam o horário
    for _ in range(3):
        h, _ = membro_com_plano(client, "basico")
        assert _agendar(client, h, un, "Oftalmologia", momento).status_code == 201
    h, _ = membro_com_plano(client, "basico")
    r = _agendar(client, h, un, "Oftalmologia", momento)
    assert r.status_code == 409 and "vagas" in r.text


def test_limite_mensal_de_consultas(client):
    headers, _ = membro_com_plano(client, "basico")  # 3 consultas/mês
    un = unidade(client, "Bem-Estar Mooca")
    dia = proximo_dia_util(3)
    for hora in (9, 10, 11):
        assert _agendar(client, headers, un, "Clínica Geral", dia.replace(hour=hora)).status_code == 201
    r = _agendar(client, headers, un, "Cardiologia", dia.replace(hour=12))
    assert r.status_code == 422 and "limite de 3 consultas" in r.text
    # exames têm cota própria (2/mês no Básico)
    lab = unidade(client, "Exata Diagnósticos Centro")
    assert _agendar(client, headers, lab, "Exames laboratoriais", dia.replace(hour=13)).status_code == 201


def test_cancelamento_prazo_de_2h(client):
    headers, _ = membro_com_plano(client, "intermediario")
    un = unidade(client, "CardioCare")
    ag = _agendar(client, headers, un, "Cardiologia", proximo_dia_util(2, 11)).json()
    with SessionLocal() as db:
        db.get(Agendamento, ag["id"]).data_hora = agora() + timedelta(hours=1)
        db.commit()
    r = client.post(f"/api/agendamentos/{ag['id']}/cancelar", headers=headers)
    assert r.status_code == 422 and "2 horas" in r.text
    ag2 = _agendar(client, headers, un, "Cardiologia", proximo_dia_util(3, 11)).json()
    r = client.post(f"/api/agendamentos/{ag2['id']}/cancelar", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "CANCELADO"
    ref = proximo_dia_util(3, 11).date().isoformat()
    cotas = {c["categoria"]: c for c in client.get("/api/cotas", params={"referencia": ref}, headers=headers).json()}
    usados_ag1 = 1 if (agora() + timedelta(hours=1)).month == proximo_dia_util(3, 11).month else 0
    assert cotas["CONSULTA"]["usados"] == usados_ag1  # o cancelado dentro do prazo devolveu a cota


def test_fluxo_parceiro_concluir_e_avaliar(client, parceiro):
    headers, _usuario = membro_com_plano(client, "premium")
    hospital = unidade(client, "Aurora")
    ag = _agendar(client, headers, hospital, "Cardiologia", proximo_dia_util(2, 10)).json()
    # não pode avaliar antes do atendimento
    r = client.post("/api/avaliacoes", headers=headers, json={"agendamento_id": ag["id"], "nota": 5})
    assert r.status_code == 422
    # parceiro não pode concluir antes do horário
    r = client.post(f"/api/parceiro/agendamentos/{ag['id']}/concluir", json={"status": "REALIZADO"}, headers=parceiro)
    assert r.status_code == 422
    with SessionLocal() as db:
        db.get(Agendamento, ag["id"]).data_hora = agora() - timedelta(minutes=10)
        db.commit()
    r = client.post(f"/api/parceiro/agendamentos/{ag['id']}/concluir", json={"status": "REALIZADO"}, headers=parceiro)
    assert r.status_code == 200 and r.json()["status"] == "REALIZADO"
    historico = client.get("/api/historico", headers=headers).json()
    assert historico[0]["descricao"] == "Cardiologia"
    r = client.post("/api/avaliacoes", headers=headers, json={"agendamento_id": ag["id"], "nota": 6})
    assert r.status_code == 422
    r = client.post("/api/avaliacoes", headers=headers, json={"agendamento_id": ag["id"], "nota": 5,
                                                              "comentario": "Ótimo atendimento"})
    assert r.status_code == 201
    r = client.post("/api/avaliacoes", headers=headers, json={"agendamento_id": ag["id"], "nota": 4})
    assert r.status_code == 409
    recebidas = client.get("/api/parceiro/avaliacoes", headers=parceiro).json()
    assert any(a["comentario"] == "Ótimo atendimento" for a in recebidas)


def test_checkin_com_carteirinha(client, parceiro):
    headers, _ = membro_com_plano(client, "premium")
    hospital = unidade(client, "Aurora")
    numero = client.get("/api/carteirinha", headers=headers).json()["numero"]
    r = client.post("/api/parceiro/checkin", headers=parceiro,
                    json={"codigo": numero, "tipo": "CONSULTA", "descricao": "Consulta"})
    assert r.status_code == 422 and "não possui consulta agendada" in r.text
    ag = _agendar(client, headers, hospital, "Clínica Geral", proximo_dia_util(2, 10)).json()
    with SessionLocal() as db:
        db.get(Agendamento, ag["id"]).data_hora = agora().replace(minute=0, second=0)
        db.commit()
    r = client.post("/api/parceiro/checkin", headers=parceiro,
                    json={"codigo": numero, "tipo": "CONSULTA", "descricao": "Clínica Geral"})
    assert r.status_code == 201, r.text
    assert client.get(f"/api/agendamentos/{ag['id']}", headers=headers).json()["status"] == "REALIZADO"
    # pronto-socorro sem agendamento (Premium inclui PS, Aurora é 24h)
    r = client.post("/api/parceiro/checkin", headers=parceiro,
                    json={"codigo": numero, "tipo": "PRONTO_SOCORRO", "descricao": "Dor abdominal"})
    assert r.status_code == 201


def test_parceiro_cancela_e_agenda(client, parceiro):
    headers, _ = membro_com_plano(client, "premium")
    hospital = unidade(client, "Aurora")
    momento = proximo_dia_util(4, 14)
    ag = _agendar(client, headers, hospital, "Neurologia", momento).json()
    agenda = client.get("/api/parceiro/agenda", params={"data": momento.date().isoformat()}, headers=parceiro).json()
    assert any(a["id"] == ag["id"] for a in agenda["itens"])
    r = client.post(f"/api/parceiro/agendamentos/{ag['id']}/cancelar", headers=parceiro)
    assert r.status_code == 200
    notificacoes = client.get("/api/notificacoes", headers=headers).json()["itens"]
    assert any("cancelado pela unidade" in n["mensagem"] for n in notificacoes)
    # parceiro não acessa agendamento de outra unidade
    outro, _ = membro_com_plano(client, "premium")
    ag_outro = _agendar(client, outro, unidade(client, "CardioCare"), "Cardiologia", momento).json()
    r = client.post(f"/api/parceiro/agendamentos/{ag_outro['id']}/cancelar", headers=parceiro)
    assert r.status_code == 404


def test_usuario_nao_ve_agendamento_de_outro(client):
    h1, _ = membro_com_plano(client, "intermediario")
    h2, _ = membro_com_plano(client, "intermediario")
    ag = _agendar(client, h1, unidade(client, "CardioCare"), "Cardiologia", proximo_dia_util(5, 13)).json()
    assert client.get(f"/api/agendamentos/{ag['id']}", headers=h2).status_code == 404
    assert client.post(f"/api/agendamentos/{ag['id']}/cancelar", headers=h2).status_code == 404
