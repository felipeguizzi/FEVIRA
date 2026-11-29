"""CRUD principal (unidades credenciadas), planos, pesquisa e filtros (Sprints 03 e 07)."""
from conftest import novo_cnpj


def _unidade_payload(**extra):
    dados = {"nome": "Clínica Teste CRUD", "tipo": "CLINICA", "cnpj": novo_cnpj(), "nivel_rede": 1,
             "descricao": "Unidade criada pelos testes", "endereco": "Rua Teste, 100", "bairro": "Centro",
             "cidade": "São Paulo", "uf": "SP", "cep": "01001-000", "latitude": -23.55, "longitude": -46.63,
             "telefone": "(11) 3333-4444", "email": "teste@clinica.com", "hora_abertura": 8, "hora_fechamento": 18,
             "capacidade_por_horario": 2, "servico_ids": [1, 2]}
    dados.update(extra)
    return dados


def test_crud_unidade(client, admin):
    # Create
    r = client.post("/api/unidades", json=_unidade_payload(), headers=admin)
    assert r.status_code == 201, r.text
    criada = r.json()
    assert criada["cep"] == "01001000" and criada["telefone"] == "1133334444"
    # Read
    r = client.get(f"/api/unidades/{criada['id']}")
    assert r.status_code == 200 and r.json()["nome"] == "Clínica Teste CRUD"
    # Update
    r = client.put(f"/api/unidades/{criada['id']}", headers=admin,
                   json=_unidade_payload(cnpj=criada["cnpj"], nome="Clínica Teste Atualizada", nivel_rede=2))
    assert r.status_code == 200 and r.json()["nivel_rede"] == 2
    # Delete (sem histórico = exclusão física)
    r = client.delete(f"/api/unidades/{criada['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["mensagem"] == "Unidade excluída."
    assert client.get(f"/api/unidades/{criada['id']}").status_code == 404


def test_validacoes_unidade(client, admin):
    casos = [
        ({"cnpj": "00.000.000/0000-00"}, "CNPJ inválido"),
        ({"cep": "123"}, "CEP"),
        ({"hora_abertura": 18, "hora_fechamento": 8}, "fechamento"),
        ({"pronto_socorro_24h": True}, "hospitais"),
        ({"servico_ids": []}, "pelo menos 1"),
        ({"servico_ids": [9999]}, "não existem"),
        ({"nivel_rede": 5}, "menor ou igual a 3"),
    ]
    for extra, trecho in casos:
        r = client.post("/api/unidades", json=_unidade_payload(**extra), headers=admin)
        assert r.status_code == 422, (extra, r.text)
        assert trecho.lower() in r.text.lower(), (extra, r.text)


def test_unidade_com_historico_e_desativada(client, admin):
    unidades = client.get("/api/unidades", params={"q": "Vida Plena"}).json()["itens"]
    r = client.delete(f"/api/unidades/{unidades[0]['id']}", headers=admin)
    assert r.status_code == 200 and "descredenciada" in r.json()["mensagem"]
    assert client.get("/api/unidades", params={"q": "Vida Plena"}).json()["total"] == 0
    # reativa para não afetar outros testes
    u = client.get(f"/api/unidades/{unidades[0]['id']}", headers=admin).json()
    payload = {k: u[k] for k in _unidade_payload() if k in u}
    payload.update(ativo=True, servico_ids=[s["id"] for s in u["servicos"]])
    assert client.put(f"/api/unidades/{u['id']}", headers=admin, json=payload).status_code == 200


def test_pesquisa_e_filtros(client):
    todas = client.get("/api/unidades", params={"por_pagina": 100}).json()
    assert todas["total"] >= 24
    hospitais = client.get("/api/unidades", params={"tipo": "HOSPITAL", "por_pagina": 100}).json()["itens"]
    assert hospitais and all(u["tipo"] == "HOSPITAL" for u in hospitais)
    cardio = client.get("/api/unidades", params={"servico": "Cardiologia", "por_pagina": 100}).json()["itens"]
    assert cardio and all(any(s["nome"] == "Cardiologia" for s in u["servicos"]) for u in cardio)
    nivel1 = client.get("/api/unidades", params={"nivel_max": 1, "por_pagina": 100}).json()["itens"]
    assert all(u["nivel_rede"] == 1 for u in nivel1)
    perto = client.get("/api/unidades", params={"latitude": -23.5654, "longitude": -46.6928, "raio_km": 3,
                                                "ordenar": "distancia", "por_pagina": 100}).json()["itens"]
    assert perto and all(u["distancia_km"] <= 3 for u in perto)
    assert [u["distancia_km"] for u in perto] == sorted(u["distancia_km"] for u in perto)
    busca = client.get("/api/unidades", params={"q": "moema"}).json()["itens"]
    assert busca and all("moema" in (u["nome"] + u["bairro"]).lower() for u in busca)
    pagina2 = client.get("/api/unidades", params={"por_pagina": 5, "pagina": 2}).json()
    assert len(pagina2["itens"]) == 5 and pagina2["pagina"] == 2


def test_planos_publicos_e_comparacao(client):
    planos = client.get("/api/planos").json()
    assert [p["slug"] for p in planos] == ["basico", "intermediario", "premium"]
    assert planos[0]["unidades_disponiveis"] < planos[1]["unidades_disponiveis"] < planos[2]["unidades_disponiveis"]


def test_crud_plano_admin(client, admin):
    dados = {"nome": "Plano Teste", "nivel": 1, "descricao": "Plano criado pelos testes automatizados",
             "preco_mensal": 59.9, "limite_consultas_mes": 1, "limite_exames_mes": 1}
    r = client.post("/api/planos", json=dados, headers=admin)
    assert r.status_code == 201 and r.json()["slug"] == "plano-teste"
    assert client.post("/api/planos", json=dados, headers=admin).status_code == 409
    pid = r.json()["id"]
    r = client.put(f"/api/planos/{pid}", headers=admin, json={**dados, "preco_mensal": 69.9})
    assert r.json()["preco_mensal"] == 69.9
    r = client.post("/api/planos", headers=admin, json={**dados, "nome": "Inválido", "preco_mensal": 0})
    assert r.status_code == 422
    assert client.delete(f"/api/planos/{pid}", headers=admin).json()["mensagem"] == "Plano excluído."


def test_horarios_disponiveis(client):
    u = client.get("/api/unidades", params={"q": "CardioCare"}).json()["itens"][0]
    from conftest import proximo_dia_util
    dia = proximo_dia_util(3)
    horarios = client.get(f"/api/unidades/{u['id']}/horarios", params={"data": dia.date().isoformat()}).json()
    horas = [int(h["data_hora"][11:13]) for h in horarios]
    assert horas and min(horas) >= u["hora_abertura"] and max(horas) < u["hora_fechamento"]
