"""Plano corporativo (UC09) e rotinas automáticas: renovação, inadimplência e lembretes (RN05/RN06/RF11)."""
from datetime import timedelta

from conftest import (
    login,
    membro_com_plano,
    novo_cnpj,
    novo_cpf,
    novo_email,
    plano_id,
    proximo_dia_util,
    servico_id,
    unidade,
)

from app.core.utils import agora, hoje
from app.db import SessionLocal
from app.models import Agendamento, Assinatura, Fatura, StatusAssinatura, StatusFatura
from app.services import rotinas


def _nova_empresa(client):
    dados = {"razao_social": "Empresa Rotinas Ltda", "nome_fantasia": "Rotinas SA", "cnpj": novo_cnpj(),
             "responsavel_nome": "Gestor Teste", "email": novo_email("gestor"), "senha": "Senha123", "aceite_lgpd": True}
    r = client.post("/api/auth/cadastro-empresa", json=dados)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _colaborador(client, headers, **extra):
    dados = {"nome": "Colaborador Teste", "email": novo_email("colab"), "cpf": novo_cpf(),
             "data_nascimento": "1992-02-02", **extra}
    return client.post("/api/empresa/colaboradores", json=dados, headers=headers)


def test_fluxo_corporativo_completo(client):
    h = _nova_empresa(client)
    r = _colaborador(client, h)
    assert r.status_code == 422 and "Defina o plano" in r.text
    assert client.put("/api/empresa/plano", json={"plano_id": plano_id(client, "intermediario")},
                      headers=h).status_code == 200
    criados = [_colaborador(client, h).json() for _ in range(10)]
    assert all(c["status_assinatura"] == "PENDENTE_PAGAMENTO" and c["senha_temporaria"] for c in criados)
    empresa = client.get("/api/empresa", headers=h).json()
    assert empresa["colaboradores_total"] == 10 and empresa["desconto_percentual"] == 10
    fatura = client.post("/api/empresa/faturas/gerar", headers=h).json()
    assert abs(fatura["valor"] - 10 * 569.70 * 0.9) < 0.01
    assert client.post("/api/empresa/faturas/gerar", headers=h).status_code == 422  # não duplica
    pix = client.post(f"/api/faturas/{fatura['fatura_id']}/pagar", headers=h, json={"metodo": "PIX"}).json()
    client.post(f"/api/pagamentos/{pix['id']}/confirmar-sandbox", headers=h)
    colaboradores = client.get("/api/empresa/colaboradores", headers=h).json()
    assert all(c["status_assinatura"] == "ATIVA" for c in colaboradores)
    # colaborador acessa com a senha temporária e já tem carteirinha válida
    hc = login(client, criados[0]["email"], criados[0]["senha_temporaria"])
    me = client.get("/api/auth/me", headers=hc).json()
    assert me["deve_trocar_senha"] is True and me["empresa_nome"] == "Rotinas SA"
    assert client.get("/api/carteirinha", headers=hc).json()["empresa"] == "Rotinas SA"
    # desvincular colaborador cancela o benefício
    r = client.delete(f"/api/empresa/colaboradores/{criados[0]['usuario_id']}", headers=h)
    assert r.status_code == 200
    assert client.get("/api/carteirinha", headers=hc).status_code == 404
    # validações e duplicidades
    assert _colaborador(client, h, cpf="12345678900").status_code == 422
    assert _colaborador(client, h, email=criados[1]["email"]).status_code == 409


def test_empresa_nao_acessa_colaborador_de_outra(client, empresa):
    h = _nova_empresa(client)
    client.put("/api/empresa/plano", json={"plano_id": plano_id(client, "basico")}, headers=h)
    colab = _colaborador(client, h).json()
    assert client.delete(f"/api/empresa/colaboradores/{colab['usuario_id']}", headers=empresa).status_code == 404


def test_renovacao_com_cobranca_recorrente(client):
    headers, usuario = membro_com_plano(client, "basico")
    with SessionLocal() as db:
        a = db.query(Assinatura).filter_by(usuario_id=usuario["id"], status=StatusAssinatura.ATIVA).one()
        a.fim_periodo_em = agora() - timedelta(minutes=1)
        db.commit()
        rotinas.renovar_assinaturas(db)
        db.commit()
        db.refresh(a)
        assert a.status == StatusAssinatura.ATIVA and a.fim_periodo_em > agora()
    faturas = client.get("/api/faturas", headers=headers).json()["itens"]
    assert len(faturas) == 2 and all(f["status"] == "PAGA" for f in faturas)  # renovação cobrada no cartão salvo


def test_downgrade_aplicado_na_renovacao(client):
    headers, usuario = membro_com_plano(client, "premium")
    client.post("/api/assinaturas/alterar", json={"plano_id": plano_id(client, "basico")}, headers=headers)
    with SessionLocal() as db:
        a = db.query(Assinatura).filter_by(usuario_id=usuario["id"], status=StatusAssinatura.ATIVA).one()
        a.fim_periodo_em = agora() - timedelta(minutes=1)
        db.commit()
        rotinas.renovar_assinaturas(db)
        db.commit()
    minha = client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]
    assert minha["plano"]["slug"] == "basico" and minha["proximo_plano"] is None
    ultima = client.get("/api/faturas", headers=headers).json()["itens"][0]
    assert ultima["valor"] == 269.7


def test_cancelamento_efetivado_na_renovacao(client):
    headers, usuario = membro_com_plano(client, "basico")
    client.post("/api/assinaturas/cancelar", headers=headers)
    with SessionLocal() as db:
        a = db.query(Assinatura).filter_by(usuario_id=usuario["id"], status=StatusAssinatura.ATIVA).one()
        a.fim_periodo_em = agora() - timedelta(minutes=1)
        db.commit()
        rotinas.renovar_assinaturas(db)
        db.commit()
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"] is None


def test_inadimplencia_suspende_e_pagamento_reativa(client, parceiro):
    headers, usuario = membro_com_plano(client, "premium")
    for m in client.get("/api/metodos-pagamento", headers=headers).json():
        client.delete(f"/api/metodos-pagamento/{m['id']}", headers=headers)  # sem cartão: renovação não é cobrada
    with SessionLocal() as db:
        a = db.query(Assinatura).filter_by(usuario_id=usuario["id"], status=StatusAssinatura.ATIVA).one()
        a.fim_periodo_em = agora() - timedelta(minutes=1)
        db.commit()
        rotinas.renovar_assinaturas(db)
        db.commit()
        fatura = db.query(Fatura).filter_by(usuario_id=usuario["id"], status=StatusFatura.PENDENTE).one()
        fatura.vencimento = hoje() - timedelta(days=6)  # venceu há 6 dias (> 5 de tolerância)
        db.commit()
        resultado = rotinas.processar_inadimplencia(db)
        db.commit()
        fid = fatura.id
    assert resultado["faturas_vencidas"] >= 1 and resultado["assinaturas_suspensas"] >= 1
    cart = client.get("/api/carteirinha", headers=headers).json()
    assert cart["valida"] is False and cart["status_assinatura"] == "SUSPENSA"
    r = client.post("/api/parceiro/validar-carteirinha", json={"codigo": cart["numero"]}, headers=parceiro).json()
    assert r["valida"] is False and "suspensa" in r["motivo"]
    un = unidade(client, "CardioCare")
    r = client.post("/api/agendamentos", headers=headers, json={
        "unidade_id": un["id"], "servico_id": servico_id(un, "Cardiologia"),
        "data_hora": proximo_dia_util().isoformat()})
    assert r.status_code == 422 and "suspensa" in r.text
    client.post(f"/api/faturas/{fid}/pagar", headers=headers, json={
        "metodo": "CARTAO", "numero_cartao": "5555555555554444", "nome_titular": "Teste", "validade": "10/31",
        "cvv": "321"})
    assert client.get("/api/carteirinha", headers=headers).json()["valida"] is True


def test_lembrete_24h(client):
    headers, _usuario = membro_com_plano(client, "intermediario")
    un = unidade(client, "CardioCare")
    ag = client.post("/api/agendamentos", headers=headers, json={
        "unidade_id": un["id"], "servico_id": servico_id(un, "Cardiologia"),
        "data_hora": proximo_dia_util(5, 9).isoformat()}).json()
    with SessionLocal() as db:
        db.get(Agendamento, ag["id"]).data_hora = agora() + timedelta(hours=5)
        db.commit()
        assert rotinas.lembrar_agendamentos(db) >= 1
        db.commit()
        assert rotinas.lembrar_agendamentos(db) == 0  # não duplica
    titulos = [n["titulo"] for n in client.get("/api/notificacoes", headers=headers).json()["itens"]]
    assert "Lembrete de agendamento" in titulos


def test_executar_rotinas_pelo_admin(client, admin, maria):
    r = client.post("/api/admin/rotinas/executar", headers=admin)
    assert r.status_code == 200 and "renovacoes" in r.json()
    assert client.post("/api/admin/rotinas/executar", headers=maria).status_code == 403
