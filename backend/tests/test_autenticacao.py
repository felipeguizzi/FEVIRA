"""Testes de cadastro, login, validações e controle de perfis (Sprints 03, 04, 08 e 09)."""
from conftest import cadastrar_membro, login, novo_cnpj, novo_cpf, novo_email


def test_saude(client):
    r = client.get("/api/saude")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_login_sucesso_e_me(client):
    h = login(client, "maria@fevira.com.br", "Fevira@123")
    me = client.get("/api/auth/me", headers=h).json()
    assert me["perfil"] == "MEMBRO"
    assert me["cpf_mascarado"].startswith("***.")  # CPF nunca é exposto completo


def test_login_senha_errada(client):
    r = client.post("/api/auth/login", json={"email": "maria@fevira.com.br", "senha": "errada"})
    assert r.status_code == 401
    assert r.json()["detail"] == "E-mail ou senha incorretos."


def test_bloqueio_por_tentativas(client):
    email = novo_email("bloqueio")
    cadastrar_membro(client, email=email)
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": email, "senha": "x"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": email, "senha": "Senha123"})
    assert r.status_code == 429


def test_cadastro_membro_valido(client):
    headers, usuario = cadastrar_membro(client)
    assert usuario["perfil"] == "MEMBRO"
    notificacoes = client.get("/api/notificacoes", headers=headers).json()
    assert any("Bem-vindo" in n["titulo"] for n in notificacoes["itens"])


def _base(**extra):
    dados = {"nome": "Teste Validação", "email": novo_email(), "senha": "Senha123", "cpf": novo_cpf(),
             "data_nascimento": "1990-01-01", "aceite_lgpd": True}
    dados.update(extra)
    return dados


def test_validacoes_cadastro(client):
    casos = [
        ({"cpf": "111.111.111-11"}, "CPF inválido"),
        ({"cpf": "123.456.789-00"}, "CPF inválido"),
        ({"senha": "curta1"}, "mínimo 8 caracteres"),
        ({"senha": "somenteletras"}, "letras e números"),
        ({"email": "email-invalido"}, "E-mail"),
        ({"data_nascimento": "2015-01-01"}, "18 anos"),
        ({"aceite_lgpd": False}, "LGPD"),
        ({"nome": "Jo"}, "nome completo"),
        ({"telefone": "1234"}, "DDD"),
        ({"uf": "XX"}, "UF inválida"),
    ]
    for extra, trecho in casos:
        r = client.post("/api/auth/cadastro", json=_base(**extra))
        assert r.status_code == 422, (extra, r.text)
        assert trecho.lower() in r.text.lower(), (extra, r.json())
        assert "erros" in r.json()


def test_campo_obrigatorio_mensagem_em_portugues(client):
    dados = _base()
    dados.pop("cpf")
    r = client.post("/api/auth/cadastro", json=dados)
    assert r.status_code == 422
    assert r.json()["detail"] == "CPF: Campo obrigatório."


def test_email_e_cpf_duplicados(client):
    cpf = novo_cpf()
    email = novo_email()
    assert client.post("/api/auth/cadastro", json=_base(cpf=cpf, email=email)).status_code == 201
    r = client.post("/api/auth/cadastro", json=_base(email=email))
    assert r.status_code == 409 and "e-mail" in r.json()["detail"]
    r = client.post("/api/auth/cadastro", json=_base(cpf=cpf))
    assert r.status_code == 409 and "CPF" in r.json()["detail"]


def test_cadastro_empresa(client):
    dados = {"razao_social": "Empresa Teste Ltda", "nome_fantasia": "Empresa Teste", "cnpj": novo_cnpj(),
             "responsavel_nome": "Gestora Teste", "email": novo_email("empresa"), "senha": "Senha123",
             "aceite_lgpd": True}
    r = client.post("/api/auth/cadastro-empresa", json=dados)
    assert r.status_code == 201, r.text
    assert r.json()["usuario"]["perfil"] == "EMPRESA"
    r = client.post("/api/auth/cadastro-empresa", json={**dados, "email": novo_email()})
    assert r.status_code == 409  # CNPJ duplicado
    r = client.post("/api/auth/cadastro-empresa", json={**dados, "cnpj": "11.111.111/1111-11", "email": novo_email()})
    assert r.status_code == 422 and "CNPJ inválido" in r.text


def test_rotas_protegidas_sem_token(client):
    for rota in ("/api/auth/me", "/api/dashboard", "/api/carteirinha", "/api/admin/logs"):
        r = client.get(rota)
        assert r.status_code == 401
        assert r.json()["detail"] == "Faça login para continuar."


def test_token_invalido(client):
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer token-falso"})
    assert r.status_code == 401


def test_matriz_de_permissoes(client, admin, maria, empresa, parceiro):
    """Cada perfil acessa apenas as funcionalidades das suas atribuições (Sprint 08)."""
    proibidos = [
        (maria, "get", "/api/admin/usuarios"), (maria, "get", "/api/admin/logs"),
        (maria, "get", "/api/parceiro/agenda"), (maria, "get", "/api/empresa"),
        (empresa, "get", "/api/carteirinha"), (empresa, "get", "/api/admin/logs"),
        (empresa, "post", "/api/agendamentos"), (parceiro, "get", "/api/admin/usuarios"),
        (parceiro, "get", "/api/carteirinha"), (parceiro, "get", "/api/empresa/colaboradores"),
        (admin, "get", "/api/carteirinha"), (admin, "get", "/api/parceiro/agenda"),
        (maria, "post", "/api/unidades"), (maria, "post", "/api/planos"),
        (maria, "get", "/api/relatorios/receita"), (parceiro, "get", "/api/relatorios/receita"),
    ]
    for headers, metodo, rota in proibidos:
        r = client.post(rota, headers=headers, json={}) if metodo == "post" else client.get(rota, headers=headers)
        assert r.status_code == 403, (rota, r.status_code, r.text)
    permitidos = [
        (admin, "/api/admin/usuarios"), (admin, "/api/admin/logs"), (maria, "/api/carteirinha"),
        (empresa, "/api/empresa"), (parceiro, "/api/parceiro/agenda"), (maria, "/api/dashboard"),
        (empresa, "/api/dashboard"), (parceiro, "/api/dashboard"), (admin, "/api/dashboard"),
    ]
    for headers, rota in permitidos:
        assert client.get(rota, headers=headers).status_code == 200, rota


def test_troca_de_senha(client):
    headers, usuario = cadastrar_membro(client)
    r = client.post("/api/auth/trocar-senha", headers=headers, json={"senha_atual": "errada1", "nova_senha": "Nova1234"})
    assert r.status_code == 422
    r = client.post("/api/auth/trocar-senha", headers=headers, json={"senha_atual": "Senha123", "nova_senha": "Nova1234"})
    assert r.status_code == 200
    login(client, usuario["email"], "Nova1234")
