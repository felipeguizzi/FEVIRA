"""Testes de navegação ponta a ponta (E2E) do Fevira com Playwright.

Percorre os principais fluxos de cada perfil no navegador, verifica menus, redirecionamentos,
permissões e mensagens, e salva capturas de tela usadas como evidências na documentação.

Pré-requisitos:
    pip install playwright && python -m playwright install chromium
    Servidor em execução com dados de demonstração recém-carregados (python -m app.seed --reset)

Uso:
    python e2e/test_navegacao.py --url http://127.0.0.1:8000 --saida docs/evidencias
"""
from __future__ import annotations

import argparse
import random
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

RESULTADOS: list[tuple[str, bool, str]] = []


def gerar_cpf() -> str:
    base = [random.randint(0, 9) for _ in range(9)]
    d1 = (sum(n * p for n, p in zip(base, range(10, 1, -1), strict=False)) * 10) % 11 % 10
    d2 = (sum(n * p for n, p in zip(base + [d1], range(11, 1, -1), strict=False)) * 10) % 11 % 10
    return "".join(map(str, base + [d1, d2]))


class Roteiro:
    def __init__(self, page: Page, url: str, saida: Path):
        self.page, self.url, self.saida = page, url.rstrip("/"), saida
        self.erros_console: list[str] = []
        page.on("console", lambda m: self.erros_console.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.erros_console.append(f"JS: {e}"))

    def caso(self, nome: str, funcao) -> None:
        inicio = time.time()
        try:
            funcao()
            RESULTADOS.append((nome, True, f"{time.time() - inicio:.1f}s"))
            print(f"  [OK]    {nome}")
        except Exception as exc:  # noqa: BLE001
            RESULTADOS.append((nome, False, str(exc).splitlines()[0][:160]))
            print(f"  [FALHA] {nome}: {exc}")
            self.foto(f"falha-{re.sub(r'[^a-z0-9]+', '-', nome.lower())[:40]}")

    def ir(self, caminho: str) -> None:
        self.page.goto(self.url + caminho)
        self.page.wait_for_load_state("networkidle")

    def foto(self, nome: str, inteira: bool = False) -> None:
        self.page.wait_for_timeout(700)
        self.page.screenshot(path=str(self.saida / f"{nome}.png"), full_page=inteira)

    def entrar(self, email: str, senha: str) -> None:
        self.ir("/login")
        self.page.fill("#email", email)
        self.page.fill("#senha", senha)
        self.page.click("form button:has-text('Entrar')")
        self.page.wait_for_url(re.compile(r".*/app.*"))
        self.page.wait_for_load_state("networkidle")

    def sair(self) -> None:
        self.page.evaluate("localStorage.clear()")
        self.ir("/login")


def executar(url: str, saida: Path, headless: bool = True) -> int:
    saida.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            navegador = p.chromium.launch(headless=headless)
        except Exception:  # noqa: BLE001 - usa o Chrome instalado se o Chromium do Playwright não existir
            navegador = p.chromium.launch(headless=headless, channel="chrome")
        contexto = navegador.new_context(viewport={"width": 1366, "height": 860}, locale="pt-BR",
                                         timezone_id="America/Sao_Paulo")
        r = Roteiro(contexto.new_page(), url, saida)
        pg = r.page

        print("\n== Páginas públicas")
        r.caso("Página inicial exibe planos", lambda: (r.ir("/"), expect(pg.locator(".plano")).to_have_count(3),
                                                      r.foto("s01-pagina-inicial", True)))
        r.caso("Rota protegida redireciona para login", lambda: (
            r.ir("/app/carteirinha"), expect(pg).to_have_url(re.compile(r".*/login")), r.foto("s03-login")))
        r.caso("Login inválido mostra mensagem", lambda: (
            pg.fill("#email", "maria@fevira.com.br"), pg.fill("#senha", "errada"),
            pg.click("form button:has-text('Entrar')"),
            expect(pg.locator(".aviso-erro")).to_contain_text("E-mail ou senha incorretos")))

        def cadastro_validacoes():
            r.ir("/cadastro")
            pg.fill("#nome", "Jo")
            pg.fill("#cpf", "11111111111")
            pg.fill("#email", "invalido")
            pg.fill("#senha", "abc")
            pg.click("form button:has-text('Criar conta')")
            expect(pg.locator(".erro-campo").first).to_be_visible()
            expect(pg.locator("text=CPF inválido")).to_be_visible()
            expect(pg.locator("text=É necessário aceitar")).to_be_visible()
            r.foto("s04-validacoes-cadastro", True)
        r.caso("Cadastro valida campos (CPF, e-mail, senha, LGPD)", cadastro_validacoes)

        email_novo = f"e2e{int(time.time())}@teste.com"

        def cadastro_ok():
            r.ir("/cadastro")
            pg.fill("#nome", "Teste Navegação Automatizada")
            pg.fill("#cpf", gerar_cpf())
            pg.fill("#data_nascimento", "1990-04-15")
            pg.fill("#email", email_novo)
            pg.fill("#telefone", "11988887777")
            pg.fill("#senha", "Senha123")
            pg.fill("#confirmar", "Senha123")
            pg.check("#aceite")
            pg.click("form button:has-text('Criar conta')")
            pg.wait_for_url(re.compile(r".*/app/perfil.*"))
            expect(pg.locator("text=Conta criada")).to_be_visible()
        r.caso("Cadastro de beneficiário com sucesso", cadastro_ok)

        def perfil_saude():
            pg.click("text=Com frequência")
            pg.click("button.chip:has-text('Hipertensão')")
            pg.click("button.chip:has-text('Cardiologia')")
            pg.fill("#orcamento", "300")
            r.foto("s06-perfil-saude", True)
            pg.click("button:has-text('Salvar e ver recomendações')")
            pg.wait_for_url(re.compile(r".*/app/recomendacoes"))
            expect(pg.locator("h2", has_text="Plano ideal")).to_be_visible()
            r.foto("s06-ia-recomendacoes", True)
        r.caso("Perfil de saúde e recomendação da IA", perfil_saude)

        def contratar_e_pagar():
            r.ir("/app/planos")
            pg.click("button:has-text('Assinar o Intermediário')")
            pg.wait_for_url(re.compile(r".*/app/pagamento/\d+"))
            pg.fill("#numero", "4000 0000 0000 0002")
            pg.fill("#nome", "TESTE E2E")
            pg.fill("#validade", "12/30")
            pg.fill("#cvv", "123")
            pg.click("button:has-text('Pagar')")
            expect(pg.locator(".aviso-erro")).to_contain_text("recusado")
            r.foto("s04-pagamento-recusado")
            pg.fill("#numero", "4111 1111 1111 1111")
            pg.click("button:has-text('Pagar')")
            pg.wait_for_url(re.compile(r".*/app/carteirinha"))
            expect(pg.locator(".carteirinha")).to_be_visible()
            r.foto("s04-carteirinha-ativa")
        r.caso("Contratar plano, cartão recusado e aprovado, carteirinha emitida", contratar_e_pagar)

        def agendar():
            r.ir("/app/rede?servico=Cardiologia")
            expect(pg.locator(".cartao-unidade").first).to_be_visible()
            r.foto("s05-rede-filtro-especialidade")
            pg.click(".cartao-unidade:has-text('CardioCare')")
            pg.wait_for_url(re.compile(r".*/app/unidades/\d+"))
            pg.click("button:has-text('Confirmar agendamento')")
            expect(pg.locator(".aviso-erro")).to_contain_text("Escolha a especialidade")
            pg.select_option("#servico", label="Cardiologia")
            opcoes = pg.locator("#dia option")
            pg.select_option("#dia", opcoes.nth(2).get_attribute("value"))
            pg.locator(".horario").first.wait_for()
            pg.locator(".horario").first.click()
            r.foto("s05-agendamento", True)
            pg.click("button:has-text('Confirmar agendamento')")
            pg.wait_for_url(re.compile(r".*/app/agendamentos"))
            expect(pg.locator(".lista li").first).to_contain_text("Cardiologia")
            r.foto("s05-meus-agendamentos")
        r.caso("Buscar na rede e agendar consulta", agendar)

        def cancelar():
            pg.click("button:has-text('Cancelar')")
            pg.click(".modal button:has-text('Confirmar')")
            expect(pg.locator(".toast").last).to_contain_text("cancelado")
        r.caso("Cancelar agendamento com confirmação", cancelar)

        def assistente():
            r.ir("/app/assistente")
            pg.fill("#pergunta", "tem cardiologista perto de mim?")
            pg.press("#pergunta", "Enter")
            expect(pg.locator(".balao.ia").last).to_contain_text("Cardiologia")
            pg.fill("#pergunta", "qual é o meu plano?")
            pg.press("#pergunta", "Enter")
            expect(pg.locator(".balao.ia").last).to_contain_text("Intermediário")
            r.foto("s06-assistente-virtual")
        r.caso("Assistente virtual responde com dados do usuário", assistente)

        def permissao_membro():
            r.ir("/app/admin/logs")
            expect(pg.locator("text=Acesso não permitido")).to_be_visible()
            r.foto("s08-permissao-negada")
        r.caso("Beneficiário não acessa área administrativa", permissao_membro)

        def navegacao_menu_membro():
            for rotulo, rota in [("Faturas", "/app/faturas"), ("Histórico de uso", "/app/historico"),
                                 ("Suporte", "/app/suporte"), ("Notificações", "/app/notificacoes"),
                                 ("Meu perfil", "/app/perfil"), ("Início", "/app")]:
                pg.click(f".menu a.item:has-text('{rotulo}')")
                expect(pg).to_have_url(re.compile(re.escape(rota) + r"$"))
        r.caso("Navegação pelo menu do beneficiário", navegacao_menu_membro)
        r.sair()

        print("\n== Beneficiária com histórico (Maria)")
        r.entrar("maria@fevira.com.br", "Fevira@123")
        r.caso("Dashboard do beneficiário", lambda: (expect(pg.locator("h1")).to_contain_text("Olá, Maria"),
                                                     pg.wait_for_timeout(1500), r.foto("s07-dashboard-beneficiario", True)))
        r.caso("Histórico e faturas", lambda: (r.ir("/app/historico"), r.foto("s05-historico"),
                                              r.ir("/app/faturas"), r.foto("s04-faturas")))
        r.caso("Recomendações de unidades (IA)", lambda: (r.ir("/app/recomendacoes"),
                                                          expect(pg.locator(".cartao-unidade").first).to_be_visible(),
                                                          r.foto("s06-ia-unidades", True)))

        def carteirinha_maria():
            r.ir("/app/carteirinha")
            expect(pg.locator(".ct-numero")).to_be_visible()
            r.foto("s04-carteirinha-qr")
        r.caso("Carteirinha com QR Code", carteirinha_maria)
        numero_maria = pg.locator("ul.lista span.numero").first.inner_text().strip()
        r.sair()

        print("\n== Unidade parceira")
        r.entrar("recepcao@hospitalaurora.com.br", "Parceiro@123")
        r.caso("Dashboard da unidade", lambda: (pg.wait_for_timeout(1500), r.foto("s07-dashboard-parceiro", True)))

        def checkin():
            r.ir("/app/parceiro/checkin")
            pg.fill("#codigo", numero_maria)
            pg.click("button:has-text('Validar carteirinha')")
            expect(pg.locator(".aviso-ok")).to_contain_text("Carteirinha válida")
            pg.click("button:has-text('Registrar atendimento')")
            expect(pg.locator(".aviso-ok")).to_contain_text("registrado")
            r.foto("s05-checkin-carteirinha")
        r.caso("Check-in com carteirinha (consulta agendada hoje)", checkin)
        r.caso("Agenda e avaliações da unidade", lambda: (r.ir("/app/parceiro/agenda"), r.foto("s05-agenda-parceiro"),
                                                          r.ir("/app/parceiro/avaliacoes"), r.foto("s05-avaliacoes-parceiro")))
        r.sair()

        print("\n== Empresa")
        r.entrar("rh@techsolucoes.com.br", "Empresa@123")
        r.caso("Dashboard da empresa", lambda: (pg.wait_for_timeout(1500), r.foto("s07-dashboard-empresa", True)))

        def colaborador():
            r.ir("/app/empresa/colaboradores")
            pg.click("button:has-text('Adicionar colaborador')")
            pg.fill("#c-nome", "Colaborador Navegação")
            pg.fill("#c-email", f"colab{int(time.time())}@techsolucoes.com.br")
            pg.fill("#c-cpf", gerar_cpf())
            pg.fill("#c-nasc", "1995-03-03")
            pg.click(".modal button:has-text('Cadastrar')")
            expect(pg.locator(".modal .aviso-ok")).to_contain_text("Senha provisória")
            r.foto("s08-colaborador-cadastrado")
            pg.click(".modal button:has-text('Concluir')")
            pg.click("button:has-text('Gerar fatura de adesão')")
            pg.wait_for_url(re.compile(r".*/app/pagamento/\d+"))
            pg.click("button[role=tab]:has-text('PIX')")
            pg.click("button:has-text('Gerar código PIX')")
            expect(pg.locator(".pix-codigo")).to_be_visible()
            r.foto("s08-fatura-corporativa-pix")
            pg.click("button:has-text('Simular confirmação do banco')")
            pg.wait_for_url(re.compile(r".*/app/empresa/colaboradores"))
            r.foto("s08-colaboradores", True)
        r.caso("Cadastrar colaborador, gerar fatura corporativa e pagar via PIX", colaborador)
        r.sair()

        print("\n== Administrador")
        r.entrar("admin@fevira.com.br", "Admin@123")
        r.caso("Dashboard administrativo", lambda: (pg.wait_for_timeout(2000), r.foto("s07-dashboard-admin", True)))

        def crud_unidade():
            r.ir("/app/admin/unidades")
            r.foto("s03-crud-unidades")
            pg.click("button:has-text('Cadastrar unidade')")
            pg.click(".modal button:has-text('Cadastrar unidade')")
            expect(pg.locator(".modal .aviso-erro")).to_contain_text("Corrija")
            r.foto("s04-validacoes-unidade")
            pg.fill("#u-nome", "Clínica Teste E2E")
            pg.fill("#u-cnpj", "11222333000181")
            pg.fill("#u-endereco", "Rua Exemplo, 123")
            pg.fill("#u-bairro", "Centro")
            pg.fill("#u-cep", "01001000")
            pg.fill("#u-latitude", "-23.55")
            pg.fill("#u-longitude", "-46.63")
            pg.fill("#u-telefone", "1133334444")
            pg.fill("#u-email", "contato@teste-e2e.com")
            pg.click(".modal button.chip:has-text('Clínica Geral')")
            pg.click(".modal button:has-text('Cadastrar unidade')")
            expect(pg.locator(".toast").last).to_contain_text("cadastrada")
            pg.fill("#q", "Teste E2E")
            expect(pg.locator("tbody tr")).to_have_count(1)
            pg.click("tbody button:has-text('Editar')")
            pg.fill("#u-nome", "Clínica Teste E2E Editada")
            pg.click(".modal button:has-text('Salvar alterações')")
            expect(pg.locator(".toast").last).to_contain_text("atualizada")
            pg.fill("#q", "Editada")
            pg.click("tbody button:has-text('Descredenciar')")
            pg.click(".modal button:has-text('Confirmar')")
            expect(pg.locator(".toast").last).to_contain_text("excluída")
        r.caso("CRUD de unidade (criar, validar, editar, excluir)", crud_unidade)

        def relatorios():
            r.ir("/app/relatorios")
            expect(pg.locator(".indicador").first).to_be_visible()
            r.foto("s07-relatorio-receita", True)
            pg.select_option("#r-tipo", "agendamentos")
            pg.select_option("#r-status", "REALIZADO")
            pg.wait_for_timeout(1200)
            r.foto("s07-relatorio-filtros")
            with pg.expect_download() as download:
                pg.click("button:has-text('PDF')")
            assert download.value.suggested_filename.endswith(".pdf")
            with pg.expect_download() as download:
                pg.click("button:has-text('Excel')")
            assert download.value.suggested_filename.endswith(".xlsx")
        r.caso("Relatórios com filtros e exportação PDF/XLSX", relatorios)
        r.caso("Logs de auditoria", lambda: (r.ir("/app/admin/logs"), expect(pg.locator("tbody tr").first).to_be_visible(),
                                             r.foto("s07-logs-auditoria")))
        r.caso("Gestão de planos e usuários", lambda: (r.ir("/app/admin/planos"), r.foto("s03-planos-admin"),
                                                       r.ir("/app/admin/usuarios"), r.foto("s08-usuarios-admin")))
        r.caso("Chamados de suporte", lambda: (r.ir("/app/suporte"), r.foto("s06-suporte-admin")))
        r.caso("Documentação da API (Swagger)", lambda: (r.ir("/api/docs"), pg.wait_for_selector(".swagger-ui .title"),
                                                         r.foto("s10-swagger")))

        print("\n== Mobile (PWA)")
        movel = navegador.new_context(viewport={"width": 390, "height": 844}, locale="pt-BR", is_mobile=True,
                                      has_touch=True, timezone_id="America/Sao_Paulo")
        rm = Roteiro(movel.new_page(), url, saida)
        rm.entrar("maria@fevira.com.br", "Fevira@123")
        rm.caso("Layout mobile com barra de navegação", lambda: (expect(rm.page.locator(".barra-movel")).to_be_visible(),
                                                                 rm.page.wait_for_timeout(1500), rm.foto("s06-mobile-inicio")))
        rm.caso("Carteirinha no celular", lambda: (rm.page.click(".barra-movel a:has-text('Carteirinha')"),
                                                    rm.foto("s06-mobile-carteirinha", True)))
        navegador.close()

        ignorar = ("tile.openstreetmap", "ERR_TUNNEL", "ERR_NAME_NOT_RESOLVED", "401", "422", "409", "403",
                   "ERR_INTERNET_DISCONNECTED", "Failed to load resource")
        erros_js = [e for e in r.erros_console + rm.erros_console if not any(i in e for i in ignorar)]

    total, ok = len(RESULTADOS), sum(1 for _, s, _ in RESULTADOS if s)
    print(f"\nResultado: {ok}/{total} casos aprovados. Erros de JavaScript: {len(erros_js)}")
    for e in erros_js[:10]:
        print("   ", e)
    (saida / "resultado-e2e.txt").write_text(
        "\n".join(f"{'OK   ' if s else 'FALHA'} | {n} | {d}" for n, s, d in RESULTADOS)
        + f"\n\n{ok}/{total} aprovados; erros de JavaScript: {len(erros_js)}\n", encoding="utf-8")
    return 0 if ok == total and not erros_js else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--saida", default="docs/evidencias")
    parser.add_argument("--mostrar", action="store_true", help="Abre o navegador visível")
    args = parser.parse_args()
    sys.exit(executar(args.url, Path(args.saida), headless=not args.mostrar))
