"""Módulo 1 - Planos, assinaturas, pagamentos e carteirinha (Sprint 04)."""
from datetime import timedelta

from conftest import cadastrar_membro, membro_com_plano, plano_id

from app.core.security import criar_token
from app.core.utils import agora
from app.db import SessionLocal
from app.models import Assinatura, StatusAssinatura
from app.services.pagamentos import (
    assinatura_webhook,
    gerar_pix_copia_cola,
    luhn_valido,
)

CARTAO_OK = {"metodo": "CARTAO", "numero_cartao": "4111111111111111", "nome_titular": "Teste", "validade": "12/30",
             "cvv": "123"}


def test_fluxo_completo_contratacao_pagamento_carteirinha(client):
    headers, _ = cadastrar_membro(client)
    assert client.get("/api/carteirinha", headers=headers).status_code == 404  # sem plano
    r = client.post("/api/assinaturas", json={"plano_id": plano_id(client, "basico")}, headers=headers)
    assert r.status_code == 201
    assert r.json()["assinatura"]["status"] == "PENDENTE_PAGAMENTO"
    fatura_id = r.json()["fatura_id"]
    fatura = client.get(f"/api/faturas/{fatura_id}", headers=headers).json()
    assert fatura["valor"] == 269.7 and fatura["pode_pagar"] is True
    assert client.get("/api/carteirinha", headers=headers).status_code == 404  # ainda não pago

    pagamento = client.post(f"/api/faturas/{fatura_id}/pagar", json=CARTAO_OK, headers=headers).json()
    assert pagamento["status"] == "APROVADO" and pagamento["final_cartao"] == "1111"
    minha = client.get("/api/assinaturas/minha", headers=headers).json()
    assert minha["assinatura"]["status"] == "ATIVA"
    carteirinha = client.get("/api/carteirinha", headers=headers).json()
    assert carteirinha["valida"] and carteirinha["numero"].startswith("FEV") and carteirinha["qr_token"]
    # cartão salvo para recorrência (somente final e bandeira, nunca o número)
    metodos = client.get("/api/metodos-pagamento", headers=headers).json()
    assert metodos[0]["final_cartao"] == "1111" and metodos[0]["bandeira"] == "Visa"
    # fatura paga não pode ser paga de novo
    assert client.post(f"/api/faturas/{fatura_id}/pagar", json=CARTAO_OK, headers=headers).status_code == 409
    # persistência: novo login mantém os dados
    assert client.get("/api/faturas", headers=headers).json()["itens"][0]["status"] == "PAGA"


def test_cartao_recusado_e_validacoes(client):
    headers, _ = cadastrar_membro(client)
    r = client.post("/api/assinaturas", json={"plano_id": plano_id(client, "basico")}, headers=headers)
    fid = r.json()["fatura_id"]
    recusa = client.post(f"/api/faturas/{fid}/pagar", headers=headers,
                         json={**CARTAO_OK, "numero_cartao": "4000000000000002"}).json()
    assert recusa["status"] == "RECUSADO" and "recusado" in recusa["motivo_recusa"].lower()
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]["status"] == "PENDENTE_PAGAMENTO"
    for extra, trecho in [({"numero_cartao": "4111111111111112"}, "Número do cartão inválido"),
                          ({"validade": "01/20"}, "vencido"), ({"validade": "13/30"}, "Mês"),
                          ({"cvv": "1"}, "CVV"), ({"numero_cartao": None}, "Preencha todos")]:
        r = client.post(f"/api/faturas/{fid}/pagar", headers=headers, json={**CARTAO_OK, **extra})
        assert r.status_code == 422 and trecho in r.text, (extra, r.text)


def test_pix_com_confirmacao(client):
    headers, _ = cadastrar_membro(client)
    fid = client.post("/api/assinaturas", json={"plano_id": plano_id(client, "basico")},
                      headers=headers).json()["fatura_id"]
    pix = client.post(f"/api/faturas/{fid}/pagar", headers=headers, json={"metodo": "PIX"}).json()
    assert pix["status"] == "PENDENTE" and pix["pix_copia_cola"].startswith("000201")
    # gerar de novo reaproveita o mesmo PIX
    assert client.post(f"/api/faturas/{fid}/pagar", headers=headers, json={"metodo": "PIX"}).json()["id"] == pix["id"]
    # webhook com assinatura inválida é rejeitado
    r = client.post("/api/pagamentos/webhook", json={"transacao_id": pix["transacao_id"], "status": "APROVADO",
                                                     "assinatura": "falsa"})
    assert r.status_code == 401
    r = client.post("/api/pagamentos/webhook", json={
        "transacao_id": pix["transacao_id"], "status": "APROVADO",
        "assinatura": assinatura_webhook(pix["transacao_id"], "APROVADO")})
    assert r.status_code == 200
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]["status"] == "ATIVA"


def test_pix_confirmacao_sandbox(client):
    headers, _ = cadastrar_membro(client)
    fid = client.post("/api/assinaturas", json={"plano_id": plano_id(client, "basico")},
                      headers=headers).json()["fatura_id"]
    pix = client.post(f"/api/faturas/{fid}/pagar", headers=headers, json={"metodo": "PIX"}).json()
    r = client.post(f"/api/pagamentos/{pix['id']}/confirmar-sandbox", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "APROVADO"


def test_pix_br_code_crc():
    codigo = gerar_pix_copia_cola(89.9, "TESTE123")
    assert "br.gov.bcb.pix" in codigo and "540589.90" in codigo and len(codigo.split("6304")[-1]) == 4


def test_luhn():
    assert luhn_valido("4111111111111111") and not luhn_valido("4111111111111112")


def test_contratar_novamente_e_trocar_pendente(client):
    headers, _ = membro_com_plano(client, "basico")
    r = client.post("/api/assinaturas", json={"plano_id": plano_id(client, "premium")}, headers=headers)
    assert r.status_code == 409
    # beneficiário com assinatura pendente pode trocar o plano antes de pagar
    h2, _ = cadastrar_membro(client)
    client.post("/api/assinaturas", json={"plano_id": plano_id(client, "basico")}, headers=h2)
    r = client.post("/api/assinaturas", json={"plano_id": plano_id(client, "premium")}, headers=h2)
    assert r.status_code == 201
    faturas = client.get("/api/faturas", headers=h2).json()["itens"]
    assert sorted(f["status"] for f in faturas) == ["CANCELADA", "PENDENTE"]


def test_upgrade_proporcional(client):
    headers, _usuario = membro_com_plano(client, "basico")
    r = client.post("/api/assinaturas/alterar", json={"plano_id": plano_id(client, "premium")}, headers=headers)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["tipo"] == "UPGRADE" and corpo["fatura_id"]
    assert 765 < corpo["valor"] <= 780.0  # (1.049,70 - 269,70) * ~30/30 dias restantes
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]["plano"]["slug"] == "basico"
    client.post(f"/api/faturas/{corpo['fatura_id']}/pagar", json=CARTAO_OK, headers=headers)
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]["plano"]["slug"] == "premium"
    assert client.get("/api/carteirinha", headers=headers).json()["plano"] == "Premium"


def test_upgrade_metade_do_periodo(client):
    headers, usuario = membro_com_plano(client, "basico")
    with SessionLocal() as db:
        a = db.query(Assinatura).filter_by(usuario_id=usuario["id"], status=StatusAssinatura.ATIVA).one()
        a.fim_periodo_em = agora() + timedelta(days=15)
        db.commit()
    valor = client.post("/api/assinaturas/alterar", json={"plano_id": plano_id(client, "intermediario")},
                        headers=headers).json()["valor"]
    assert abs(valor - 150.0) < 1.5  # (569,70 - 269,70) * 15/30


def test_downgrade_agendado_e_desfazer(client):
    headers, _ = membro_com_plano(client, "premium")
    r = client.post("/api/assinaturas/alterar", json={"plano_id": plano_id(client, "basico")}, headers=headers)
    assert r.json()["tipo"] == "DOWNGRADE"
    minha = client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]
    assert minha["plano"]["slug"] == "premium" and minha["proximo_plano"]["slug"] == "basico"
    r = client.post("/api/assinaturas/alterar", json={"plano_id": plano_id(client, "premium")}, headers=headers)
    assert r.json()["tipo"] == "DOWNGRADE_CANCELADO"
    r = client.post("/api/assinaturas/alterar", json={"plano_id": plano_id(client, "premium")}, headers=headers)
    assert r.status_code == 422 and "já está neste plano" in r.text


def test_cancelamento_e_reativacao(client):
    headers, _ = membro_com_plano(client, "basico")
    r = client.post("/api/assinaturas/cancelar", headers=headers)
    assert "continua válido" in r.json()["mensagem"]
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"]["cancelar_no_fim"] is True
    assert client.post("/api/assinaturas/reativar", headers=headers).status_code == 200
    assert client.post("/api/assinaturas/reativar", headers=headers).status_code == 422


def test_cancelar_pendente_e_imediato(client):
    headers, _ = cadastrar_membro(client)
    client.post("/api/assinaturas", json={"plano_id": plano_id(client, "basico")}, headers=headers)
    r = client.post("/api/assinaturas/cancelar", headers=headers)
    assert r.json()["assinatura"] is None
    assert client.get("/api/assinaturas/minha", headers=headers).json()["assinatura"] is None


def test_validacao_carteirinha_pelo_parceiro(client, parceiro):
    headers, _ = membro_com_plano(client, "premium")
    cart = client.get("/api/carteirinha", headers=headers).json()
    for codigo in (cart["qr_token"], cart["numero"]):
        r = client.post("/api/parceiro/validar-carteirinha", json={"codigo": codigo}, headers=parceiro).json()
        assert r["valida"] and r["cobre_esta_unidade"] is True
    # plano básico não cobre o Hospital Aurora (nível 3)
    h_basico, _ = membro_com_plano(client, "basico")
    numero = client.get("/api/carteirinha", headers=h_basico).json()["numero"]
    r = client.post("/api/parceiro/validar-carteirinha", json={"codigo": numero}, headers=parceiro).json()
    assert r["valida"] is False and "não cobre" in r["motivo"]
    # QR Code expirado
    expirado = criar_token(1, tipo="carteirinha", minutos=-1, num=cart["numero"])
    r = client.post("/api/parceiro/validar-carteirinha", json={"codigo": expirado}, headers=parceiro).json()
    assert r["valida"] is False and "expirado" in r["motivo"]
    r = client.post("/api/parceiro/validar-carteirinha", json={"codigo": "FEV9999999999999"}, headers=parceiro).json()
    assert r["valida"] is False


def test_colaborador_nao_altera_plano(client):
    h = client.post("/api/auth/login", json={"email": "colaborador1@techsolucoes.com.br", "senha": "Fevira@123"})
    headers = {"Authorization": f"Bearer {h.json()['access_token']}"}
    for rota, corpo in [("/api/assinaturas/alterar", {"plano_id": 3}), ("/api/assinaturas", {"plano_id": 3})]:
        r = client.post(rota, json=corpo, headers=headers)
        assert r.status_code in (409, 422) and "empresa" in r.text.lower()
    assert client.post("/api/assinaturas/cancelar", headers=headers).status_code == 422
