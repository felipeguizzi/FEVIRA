"""Dashboard, relatórios, exportação, pesquisas/filtros, logs, notificações, suporte e LGPD (Sprints 07 e 08)."""
import io
import json

import pytest
from conftest import cadastrar_membro, login, membro_com_plano

TIPOS_ADMIN = ["receita", "inadimplencia", "assinaturas", "utilizacao", "agendamentos", "avaliacoes"]


def test_dashboard_admin_com_dados_reais(client, admin):
    d = client.get("/api/dashboard", headers=admin).json()
    assert d["perfil"] == "ADMIN"
    assert d["kpis"]["beneficiarios_ativos"] > 0 and d["kpis"]["receita_recorrente_mensal"] > 0
    assert len(d["graficos"]["meses"]) == 6 and len(d["graficos"]["receita_mensal"]) == 6
    assert sum(d["graficos"]["receita_mensal"]) > 0
    assert {p["plano"] for p in d["graficos"]["assinaturas_por_plano"]} >= {"Básico", "Intermediário", "Premium"}
    assert len(client.get("/api/dashboard", params={"meses": 12}, headers=admin).json()["graficos"]["meses"]) == 12


def test_dashboards_por_perfil(client, maria, empresa, parceiro):
    m = client.get("/api/dashboard", headers=maria).json()
    assert m["perfil"] == "MEMBRO" and m["assinatura"]["plano"] == "Premium" and m["economia"]["atendimentos"] > 0
    e = client.get("/api/dashboard", headers=empresa).json()
    assert e["perfil"] == "EMPRESA" and e["empresa"]["colaboradores_ativos"] >= 12
    p = client.get("/api/dashboard", headers=parceiro).json()
    assert p["perfil"] == "PARCEIRO" and p["unidade"]["nome"] == "Hospital Aurora Paulista"
    assert len(p["graficos"]["atendimentos_por_dia"]) == 14


@pytest.mark.parametrize("tipo", TIPOS_ADMIN)
def test_relatorios_admin_json(client, admin, tipo):
    r = client.get(f"/api/relatorios/{tipo}", params={"inicio": "2026-01-01"}, headers=admin)
    assert r.status_code == 200, r.text
    rel = r.json()
    assert rel["titulo"] and rel["colunas"] and rel["resumo"]
    if rel["linhas"]:
        assert set(rel["linhas"][0]) == {c["chave"] for c in rel["colunas"]}


@pytest.mark.parametrize("formato,assinatura", [("csv", b"\xef\xbb\xbf"), ("xlsx", b"PK"), ("pdf", b"%PDF")])
def test_exportacao(client, admin, formato, assinatura):
    r = client.get("/api/relatorios/receita", params={"formato": formato, "inicio": "2026-01-01"}, headers=admin)
    assert r.status_code == 200 and r.content.startswith(assinatura)
    assert "attachment" in r.headers["content-disposition"]
    if formato == "xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(r.content))
        assert "Fevira" in wb.active["A1"].value


def test_filtros_de_relatorio(client, admin):
    todos = client.get("/api/relatorios/agendamentos", params={"inicio": "2026-01-01", "fim": "2026-12-31"},
                       headers=admin).json()
    realizados = client.get("/api/relatorios/agendamentos", params={"inicio": "2026-01-01", "fim": "2026-12-31",
                                                                    "status": "REALIZADO"}, headers=admin).json()
    assert 0 < len(realizados["linhas"]) < len(todos["linhas"])
    assert all(linha["status"] == "Realizado" for linha in realizados["linhas"])
    r = client.get("/api/relatorios/agendamentos", params={"inicio": "2026-12-31", "fim": "2026-01-01"}, headers=admin)
    assert r.status_code == 422


def test_relatorios_respeitam_perfil(client, empresa, parceiro):
    assert {r["tipo"] for r in client.get("/api/relatorios", headers=empresa).json()} == \
        {"utilizacao", "receita", "assinaturas"}
    rel = client.get("/api/relatorios/utilizacao", params={"inicio": "2026-01-01"}, headers=parceiro).json()
    assert all(linha["unidade"] == "Hospital Aurora Paulista" for linha in rel["linhas"])
    assert client.get("/api/relatorios/inadimplencia", headers=empresa).status_code == 403
    # LGPD: a empresa recebe apenas a contagem por colaborador, sem serviço/unidade
    rel_empresa = client.get("/api/relatorios/utilizacao", params={"inicio": "2026-01-01"}, headers=empresa).json()
    assert [c["chave"] for c in rel_empresa["colunas"]] == ["colaborador", "atendimentos", "ultimo"]
    assert client.get("/api/relatorios/inexistente", headers=empresa).status_code == 404


def test_logs_de_auditoria(client, admin):
    _membro, _ = cadastrar_membro(client)
    logs = client.get("/api/admin/logs", params={"acao": "CADASTRO_USUARIO"}, headers=admin).json()
    assert logs["total"] >= 1 and logs["itens"][0]["acao"] == "CADASTRO_USUARIO"
    assert "LOGIN" in client.get("/api/admin/logs/acoes", headers=admin).json()
    # dados sensíveis nunca são gravados no log
    todos = client.get("/api/admin/logs", params={"por_pagina": 200}, headers=admin).json()["itens"]
    assert not any("Senha123" in log["detalhes"] for log in todos)


def test_pesquisa_de_usuarios(client, admin):
    r = client.get("/api/admin/usuarios", params={"q": "maria", "perfil": "MEMBRO"}, headers=admin).json()
    assert r["total"] >= 1 and all(u["perfil"] == "MEMBRO" for u in r["itens"])
    parceiros = client.get("/api/admin/usuarios", params={"perfil": "PARCEIRO"}, headers=admin).json()
    assert parceiros["itens"][0]["unidade_nome"] == "Hospital Aurora Paulista"


def test_admin_cria_parceiro_e_desativa_usuario(client, admin):
    r = client.post("/api/admin/usuarios", headers=admin, json={
        "nome": "Recepção Teste", "email": "recepcao.teste@clinica.com", "senha": "Senha123", "perfil": "PARCEIRO"})
    assert r.status_code == 422 and "vinculados a uma unidade" in r.text
    r = client.post("/api/admin/usuarios", headers=admin, json={
        "nome": "Recepção Teste", "email": "recepcao.teste@clinica.com", "senha": "Senha123", "perfil": "PARCEIRO",
        "unidade_id": 2})
    assert r.status_code == 201 and r.json()["deve_trocar_senha"] is True
    h = login(client, "recepcao.teste@clinica.com", "Senha123")
    assert client.get("/api/parceiro/agenda", headers=h).status_code == 200
    novo = r.json()["id"]
    assert client.patch(f"/api/admin/usuarios/{novo}", json={"ativo": False}, headers=admin).json()["ativo"] is False
    r = client.post("/api/auth/login", json={"email": "recepcao.teste@clinica.com", "senha": "Senha123"})
    assert r.status_code == 403
    me = client.get("/api/auth/me", headers=admin).json()
    r = client.patch(f"/api/admin/usuarios/{me['id']}", json={"ativo": False}, headers=admin)
    assert r.status_code == 422


def test_notificacoes_e_comunicado(client, admin):
    headers, _ = cadastrar_membro(client)
    r = client.post("/api/admin/notificacoes", headers=admin, json={
        "titulo": "Nova unidade", "mensagem": "Hospital novo na rede!", "perfil": "MEMBRO"})
    assert r.status_code == 200 and "enviado" in r.json()["mensagem"]
    notif = client.get("/api/notificacoes", headers=headers).json()
    assert notif["nao_lidas"] >= 2
    primeira = notif["itens"][0]
    client.post(f"/api/notificacoes/{primeira['id']}/lida", headers=headers)
    client.post("/api/notificacoes/lidas", headers=headers)
    assert client.get("/api/notificacoes", headers=headers).json()["nao_lidas"] == 0


def test_suporte_conversa(client, admin):
    headers, _ = cadastrar_membro(client)
    t = client.post("/api/suporte/tickets", headers=headers, json={
        "assunto": "Dúvida sobre carteirinha", "categoria": "Carteirinha", "mensagem": "Como uso o QR Code?"}).json()
    assert t["status"] == "ABERTO" and len(t["mensagens"]) == 1
    r = client.post(f"/api/suporte/tickets/{t['id']}/mensagens", headers=admin, json={"texto": "Mostre na recepção."})
    assert r.json()["status"] == "EM_ATENDIMENTO"
    assert any(n["titulo"] == "Resposta do suporte"
               for n in client.get("/api/notificacoes", headers=headers).json()["itens"])
    r = client.patch(f"/api/suporte/tickets/{t['id']}", headers=admin, json={"status": "RESOLVIDO"})
    assert r.json()["status"] == "RESOLVIDO"
    # usuário responde -> chamado reabre
    r = client.post(f"/api/suporte/tickets/{t['id']}/mensagens", headers=headers, json={"texto": "Obrigado!"})
    assert r.json()["status"] == "ABERTO"
    outro, _ = cadastrar_membro(client)
    assert client.get(f"/api/suporte/tickets/{t['id']}", headers=outro).status_code == 404
    assert client.post("/api/suporte/tickets", headers=headers, json={"assunto": "abc", "mensagem": "x"}).status_code == 422


def test_lgpd_exportar_e_excluir(client, admin):
    headers, usuario = membro_com_plano(client, "basico")
    r = client.get("/api/me/dados", headers=headers)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    dados = json.loads(r.content)
    assert dados["usuario"]["email"] == usuario["email"] and len(dados["usuario"]["cpf"]) == 11
    assert dados["assinaturas"] and dados["faturas"]
    r = client.delete("/api/me", headers=headers)
    assert r.status_code == 200
    r = client.post("/api/auth/login", json={"email": usuario["email"], "senha": "Senha123"})
    assert r.status_code == 401
    anon = client.get("/api/admin/usuarios", params={"q": f"removido-{usuario['id']}"}, headers=admin).json()
    assert anon["itens"][0]["nome"] == "Usuário removido" and anon["itens"][0]["cpf_mascarado"] is None


def test_perfil_saude_e_dados(client):
    headers, _ = cadastrar_membro(client)
    r = client.put("/api/me/perfil-saude", headers=headers, json={
        "frequencia_uso": "ALTA", "condicoes_cronicas": ["Asma"], "especialidades_interesse": ["Pneumologia"],
        "orcamento_mensal": 200, "prefere_hospitais": False})
    assert r.json()["perfil_saude"]["condicoes_cronicas"] == ["Asma"]
    r = client.patch("/api/me", headers=headers, json={"telefone": "123"})
    assert r.status_code == 422
    r = client.patch("/api/me", headers=headers, json={"cidade": "Campinas", "uf": "sp"})
    assert r.json()["uf"] == "SP"
