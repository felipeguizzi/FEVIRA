# Manual Técnico – Fevira 1.1.1

Este manual descreve a arquitetura, as tecnologias, a organização do código, o banco de dados, a configuração, a
execução e a manutenção do Fevira. As instruções rápidas de instalação estão no [README](../README.md).

## 1. Visão geral da arquitetura

O Fevira é uma aplicação web em três camadas:

1. **Frontend (SPA + PWA):** React 19 com TypeScript, compilado pelo Vite. Roda no navegador e pode ser instalado
   como aplicativo no Android, no iOS e no desktop. Conversa com o backend apenas pela API REST.
2. **Backend (API REST):** Python com FastAPI. Concentra autenticação, controle de permissões, regras de negócio,
   o componente de IA, relatórios, auditoria e rotinas automáticas.
3. **Banco de dados relacional:** SQLite por padrão (arquivo local, sem instalação), acessado via SQLAlchemy ORM.
   A mesma estrutura funciona em PostgreSQL trocando a variável `DATABASE_URL`.

![Arquitetura](diagramas/arquitetura.png)

Integrações externas:
- **Gateway de pagamento:** camada `GatewaySandbox` com a interface de um provedor real (tokenização de cartão,
  cobrança, PIX e webhook com assinatura HMAC), operando em modo sandbox.
- **SMTP (opcional):** envio de e-mails. Sem configuração, os e-mails são apenas registrados no log.
- **OpenStreetMap:** imagens do mapa exibidas no navegador.

Na execução local, o backend também serve o frontend compilado (`frontend/dist`). Assim, todo o sistema roda em uma
única porta (8000).

## 2. Tecnologias, linguagens e bibliotecas

| Camada | Linguagem | Principais bibliotecas (versão testada) |
|---|---|---|
| Backend | Python 3.12+ | FastAPI 0.165, Uvicorn 0.54, SQLAlchemy 2.1, Pydantic 2.13, PyJWT 2.15, bcrypt 5, cryptography 50 |
| IA | Python | scikit-learn 1.9, NumPy 2.5 |
| Relatórios | Python | ReportLab 5 (PDF), openpyxl 3.1 (XLSX), csv (padrão) |
| Testes | Python | pytest 9, httpx (TestClient), Playwright (E2E) |
| Frontend | TypeScript 5.9 | React 19, React Router 7, Recharts 3, Leaflet 1.9 / React-Leaflet 5, qrcode.react 4, Vite 8 |
| Aplicativo Android | Java (gerado pelo Capacitor) | Capacitor 8.6 (core, android, app, filesystem, share), Gradle 8.14, Android SDK 36 (mínimo Android 7.0) |
| Fontes | – | Atkinson Hyperlegible e Bricolage Grotesque (empacotadas localmente via Fontsource) |

As versões exatas estão em `backend/requirements.txt` e em `frontend/package-lock.json`.

## 3. Organização dos módulos e componentes

### Backend (`backend/app`)

| Pasta/arquivo | Responsabilidade |
|---|---|
| `main.py` | Cria a aplicação, middlewares (CORS e cabeçalhos de segurança), tradução das mensagens de erro, Swagger local, frontend estático e inicialização (tabelas, dados iniciais, agendador) |
| `core/config.py` | Configurações lidas do ambiente/`.env` |
| `core/security.py` | Hash de senha (bcrypt), tokens JWT, criptografia Fernet do CPF, HMAC |
| `core/utils.py` | Data/hora de Brasília, validação de CPF/CNPJ, distância (Haversine), formatação de moeda |
| `db.py` / `models.py` | Conexão e as 21 tabelas do sistema |
| `schemas.py` | Validação de entrada e formato de saída (Pydantic), com mensagens em português |
| `deps.py` | Usuário autenticado e controle de acesso por perfil (`exigir_perfis`) |
| `routers/` | Rotas REST: `auth`, `usuarios`, `planos`, `rede`, `financeiro`, `atendimentos`, `comunicacao`, `empresas`, `ia`, `gestao` |
| `services/` | Regras de negócio: `assinaturas`, `pagamentos`, `carteirinha`, `agenda`, `rotinas`, `relatorios`, `notificacoes`, `auditoria`, `serializacao` |
| `ai/` | Componente de IA: `recomendador.py` e `assistente.py` |
| `seed.py` | Dados de demonstração (fictícios) |
| `scripts/` | `backup_db.py` (backup) e `gerar_schema_sql.py` (DDL) |

Fluxo de uma requisição: **rota** (valida o schema e o perfil) → **serviço** (aplica as regras e grava auditoria e
notificações) → **ORM** (persistência) → **resposta** serializada.

### Frontend (`frontend/src`)

| Pasta/arquivo | Responsabilidade |
|---|---|
| `main.tsx` / `App.tsx` | Inicialização, rotas e proteção por perfil (`Protegida`, `Somente`) |
| `api.ts` | Cliente HTTP (token, erros padronizados, sessão expirada, download de arquivos) |
| `auth.tsx` | Contexto de autenticação |
| `format.ts` | Formatação (moeda, datas), máscaras e validações (CPF, CNPJ, e-mail, senha) |
| `components/` | Layout (menus por perfil), mapa, carteirinha, lista de planos, componentes de interface (campos, avisos, modal, paginação) |
| `pages/publico` | Início, entrar, criar conta, privacidade |
| `pages/membro` | Início, plano, carteirinha, agendamentos, histórico, recomendações, assistente |
| `pages/empresa` | Painel, colaboradores, plano corporativo |
| `pages/parceiro` | Painel, agenda, check-in, avaliações |
| `pages/admin` | Dashboard, unidades, planos, usuários, empresas, logs, comunicados |
| `pages/comum` | Rede, unidade, pagamento, faturas, relatórios, suporte, notificações, perfil |
| `public/` | Ícones, `manifest.webmanifest` e `sw.js` (PWA) |
| `plataforma.ts` | Recursos do aplicativo Android: endereço do servidor, teste de conexão, entrega de arquivos baixados |
| `android/` + `capacitor.config.json` | Projeto Android (Capacitor 8) que empacota a interface em um APK |

#### Aplicativo Android

O APK contém a interface compilada (`dist`) e é aberto em uma WebView com origem `http://localhost`. As chamadas à API
vão para o endereço informado pelo usuário na tela `/servidor` (guardado no armazenamento local do aplicativo); no
navegador, a API continua na mesma origem da página. Por isso o backend libera `http://localhost` no CORS e expõe o
cabeçalho `Content-Disposition`, usado para nomear os arquivos exportados, que o aplicativo grava em cache e entrega
pelo menu de compartilhamento do Android (plugins `@capacitor/filesystem` e `@capacitor/share`). O botão Voltar segue o
histórico de telas (`@capacitor/app`). O manifesto pede permissão de localização (busca de unidades próximas) e
permite HTTP na rede local. A assinatura usa uma chave de depuração fixa (`android/app/fevira-debug.keystore`, senha
pública `android`), para que novas versões instalem por cima; ela não serve para publicar na Play Store, que exige uma
chave de release mantida fora do repositório.

Na tela `/servidor`, um IP ou nome da rede local sem protocolo vira `http://...:8000`; um domínio público vira
`https://...` (por exemplo, `fevira.onrender.com`). O teste de conexão aguarda até 90 segundos em domínios públicos,
porque um serviço gratuito em repouso demora para acordar.

O workflow `.github/workflows/android.yml` compila o APK a cada alteração em `frontend/` (ou manualmente, em Actions >
APK Android > Run workflow) e publica `Fevira.apk` no branch `apk`, além de guardá-lo como artefato da execução.

## 4. Estrutura do banco de dados

São 21 tabelas, com chaves primárias inteiras, chaves estrangeiras com regras de exclusão (`CASCADE` ou
`SET NULL`), restrições `UNIQUE` e `CHECK` (nível 1–3, preço positivo, nota 1–5, capacidade positiva) e índices nas
colunas usadas em buscas e filtros. No SQLite, a integridade referencial é ativada com `PRAGMA foreign_keys=ON`.

| Grupo | Tabelas |
|---|---|
| Pessoas e acesso | `usuarios`, `perfis_saude`, `empresas` |
| Catálogo e rede | `planos`, `servicos`, `unidades`, `unidade_servico` (N:N) |
| Financeiro | `assinaturas`, `faturas`, `itens_fatura`, `pagamentos`, `metodos_pagamento` |
| Atendimento | `carteirinhas`, `agendamentos`, `utilizacoes`, `avaliacoes` |
| Comunicação e IA | `notificacoes`, `tickets`, `mensagens_ticket`, `interacoes_assistente` |
| Auditoria | `logs_auditoria` |

- Modelo conceitual (MER): [diagramas/mer.png](diagramas/mer.png)
- Modelo relacional completo: [diagramas/relacional.png](diagramas/relacional.png)
- Diagrama de classes: [diagramas/classes.png](diagramas/classes.png)
- Scripts DDL: [banco/schema_sqlite.sql](banco/schema_sqlite.sql) e [banco/schema_postgresql.sql](banco/schema_postgresql.sql)
  (gerados com `python -m scripts.gerar_schema_sql`)

**Dados sensíveis:** o CPF é salvo criptografado (`cpf_criptografado`). Um hash HMAC (`cpf_hash`) garante a
unicidade sem expor o número. As senhas ficam apenas como hash bcrypt. Dos cartões, apenas o token do gateway, a
bandeira e os 4 últimos dígitos.

## 5. Requisitos de ambiente e dependências

- Python 3.12 ou superior e Node.js 22 LTS (ou 20.19+).
- Sistemas testados: Linux (Python 3.13). As dependências do backend têm pacotes binários para Windows (x64) e
  macOS (Apple Silicon) com Python 3.12 a 3.14 (verificado com `pip download` para essas plataformas).
- Espaço em disco: cerca de 400 MB (ambiente virtual e `node_modules`).

## 6. Instalação, configuração e execução

Os passos detalhados estão no README. Em resumo:

```bash
cd backend && python -m venv .venv && <ativar o ambiente> && pip install -r requirements.txt
cd ../frontend && npm install && npm run build
cd ../backend && python -m uvicorn app.main:app --port 8000
```

### Variáveis de ambiente (`backend/.env`)

O modelo está em `backend/.env.example`. Nunca versione o arquivo `.env` (ele já está no `.gitignore`).

| Variável | Padrão | Descrição |
|---|---|---|
| `FEVIRA_ENV` | `development` | Em `production`, desativa a confirmação de PIX simulada |
| `DATABASE_URL` | SQLite em `backend/data/fevira.db` | URL SQLAlchemy do banco |
| `SECRET_KEY` | valor de desenvolvimento | Assina os tokens JWT e o hash do CPF. **Troque em produção** e não altere depois, pois o hash do CPF depende dela |
| `DATA_ENCRYPTION_KEY` | derivada da `SECRET_KEY` | Chave Fernet para criptografar o CPF |
| `ACCESS_TOKEN_MINUTES` | `480` | Duração da sessão |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Origens permitidas no modo de desenvolvimento |
| `AUTO_SEED` | `true` | Carrega os dados de demonstração quando o banco está vazio |
| `SCHEDULER_ENABLED` / `SCHEDULER_INTERVAL_MINUTES` | `true` / `10` | Rotinas automáticas |
| `PAYMENT_WEBHOOK_SECRET` | valor de desenvolvimento | Segredo HMAC do webhook de pagamento |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | vazio | Envio de e-mails (opcional) |

### Rotinas automáticas

Uma thread em segundo plano executa a cada 10 minutos (e também pelo botão "Executar rotinas agora" do administrador):

1. **Renovação:** fecha os períodos vencidos, aplica downgrades e cancelamentos agendados, gera as mensalidades e
   tenta a cobrança recorrente no cartão salvo (empresas recebem uma fatura corporativa única).
2. **Inadimplência:** marca faturas vencidas e suspende assinaturas após 5 dias de tolerância.
3. **Lembretes:** avisa os beneficiários 24 horas antes dos atendimentos.
4. **Vencimentos:** avisa as faturas que vencem no dia seguinte.

## 7. Componente de Inteligência Artificial

O componente de IA (desenvolvido com a disciplina de Tópicos Avançados) fica em `backend/app/ai` e tem três partes.

### 7.1 Recomendação de planos (otimização multicritério)

1. **Estimativa de uso mensal:** usa a frequência declarada (baixa: 1 consulta e 0,5 exame; média: 2 e 1; alta: 4 e 3),
   soma 0,5 consulta e 0,75 exame por condição crônica (até 4) e mais 1 de cada para quem tem 60 anos ou mais.
2. **Histórico real:** se o beneficiário teve agendamentos nos últimos 90 dias, a estimativa final combina 60% do
   uso real com 40% do perfil declarado.
3. **Pontuação de cada plano (0 a 100):**
   - 32% cobertura de consultas
   - 23% cobertura de exames
   - 15% especialidades de interesse disponíveis na rede do plano (inclui as derivadas das condições crônicas, por
     exemplo hipertensão → cardiologia e eletrocardiograma)
   - 15% adequação (pronto-socorro para perfis de risco, hospitais para quem prefere)
   - 15% custo em relação ao orçamento
4. **Comparação com o particular:** o resultado mostra a economia estimada em relação ao atendimento avulso
   (referência: consulta R$ 250, exame R$ 180, pronto-socorro R$ 600) e os motivos em linguagem simples.

### 7.2 Recomendação de unidades (aprendizado de máquina híbrido, scikit-learn)

- **Conteúdo:** `TfidfVectorizer` (unigramas e bigramas) sobre o texto de cada unidade (tipo, nome, descrição,
  bairro e serviços), comparado por similaridade do cosseno com o perfil do usuário (especialidades de interesse,
  condições e serviços já usados).
- **Filtragem colaborativa item-item:** matriz usuários × unidades com peso implícito (log das utilizações) e
  explícito (avaliações de −1 a +1). A similaridade do cosseno entre unidades prevê o interesse pelas unidades que
  o usuário ainda não usou.
- **Qualidade:** média bayesiana das avaliações (evita favorecer unidades com poucas notas).
- **Proximidade:** `exp(−distância/8 km)`, com a distância calculada pela fórmula de Haversine.
- **Combinação:** 35% conteúdo, 25% colaborativa, 25% qualidade e 15% proximidade. Os pesos são renormalizados quando
  não há localização ou histórico.
- **Restrição (RNF10):** apenas unidades cobertas pelo plano ativo entram no resultado.

### 7.3 Assistente virtual (processamento de linguagem natural)

- **Pré-processamento:** minúsculas e remoção de acentos e pontuação.
- **Classificação de intenção:** `Pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5)),
  LogisticRegression(C=12))`, treinado com 171 frases de exemplo distribuídas em 20 intenções (plano, cotas, agendamentos,
  rede próxima, recomendação, faturas, carteirinha, pronto-socorro, carência, LGPD, empresa, suporte etc.). Os
  n-gramas de caracteres tornam o modelo tolerante a erros de digitação ("carterinha", "obg").
- **Extração de entidades:** especialidades e tipos de unidade ("cardiologista", "laboratório").
- **Resposta contextual:** consulta os dados reais do usuário (plano, cotas, próximos agendamentos, faturas,
  unidades próximas cobertas, recomendação) e devolve atalhos para as telas.
- **Limite de confiança:** abaixo de 30%, pede reformulação e oferece o suporte humano.
- **Registro:** todas as interações ficam em `interacoes_assistente`. O dashboard mostra as intenções mais
  frequentes e a taxa de perguntas compreendidas.

O modelo é treinado na primeira pergunta (menos de 1 segundo) e mantido em memória. Para incluir uma intenção,
adicione frases em `EXEMPLOS` e uma função de resposta em `_MANIPULADORES` (`ai/assistente.py`).

## 8. APIs

São 79 endpoints REST documentados em OpenAPI. A referência completa, com exemplos, está em [API.md](API.md) e no
Swagger (`/api/docs`).

## 9. Segurança

- **Autenticação JWT** (HS256) com expiração. Login bloqueado por 5 minutos após 5 falhas seguidas.
- **Autorização** por perfil em todas as rotas, aplicada no backend. O frontend também esconde menus e páginas sem
  permissão, mas a proteção real fica no servidor.
- **Isolamento de dados:** cada beneficiário só acessa os próprios agendamentos, faturas e chamados. As unidades
  acessam apenas a própria agenda. Recursos de terceiros respondem 404.
- **Validação** de todos os dados de entrada (Pydantic), com mensagens claras.
- **Cabeçalhos de segurança:** `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`.
- **Logs de auditoria** sem dados sensíveis (senha, CPF, cartão e CVV são mascarados).
- **Erros inesperados** retornam mensagem genérica, e o detalhe técnico fica apenas no log do servidor.

## 10. Testes

- `backend/tests` (pytest): 91 testes de API, regras de negócio, validações, permissões, rotinas, relatórios e IA.
  Execute com `python -m pytest` na pasta `backend`. Eles usam um banco temporário próprio.
- `e2e/test_navegacao.py` (Playwright): 30 testes de navegação ponta a ponta com os quatro perfis, inclusive no
  layout mobile. Também geram as capturas de tela de `docs/evidencias`.
- Análise estática: `python -m ruff check .` na pasta `backend` (regras em `backend/ruff.toml`; instale com
  `pip install ruff`). O frontend é verificado pelo TypeScript estrito durante `npm run build`.

Detalhes e resultados: [TESTES.md](TESTES.md).

#### Publicação de demonstração (Render)

`render.yaml` descreve um serviço web gratuito no Render (runtime Python, que também tem Node): o build instala as
dependências do backend e compila o frontend; o start executa o Uvicorn na porta `$PORT`, servindo API e telas. O
Render gera `SECRET_KEY` e `PAYMENT_WEBHOOK_SECRET`; `FEVIRA_ENV=demonstracao` mantém o pagamento sandbox ativo. Como o
disco do plano gratuito é efêmero, o banco SQLite é recriado com os dados de demonstração a cada início (`AUTO_SEED`).
Para dados persistentes, use um PostgreSQL gerenciado e informe `DATABASE_URL`.

## 11. Manutenção e continuidade

- **Novo plano ou unidade:** pela área do administrador (não exige código).
- **Nova regra de negócio:** implemente em `services/`, exponha em `routers/`, adicione testes em `backend/tests`
  e atualize [REQUISITOS_E_REGRAS.md](REQUISITOS_E_REGRAS.md).
- **Nova tela:** crie em `frontend/src/pages`, registre a rota em `App.tsx` e o item de menu em
  `components/Layout.tsx`.
- **Alterações no banco:** o sistema cria as tabelas novas automaticamente. Para alterar tabelas existentes em
  produção, recomenda-se adotar migrações com Alembic. Em desenvolvimento, use `python -m app.seed --reset`.
- **Gateway real:** implemente uma classe com os métodos `tokenizar`, `cobrar` e `criar_pix` (mesma interface do
  `GatewaySandbox`) e configure o webhook do provedor para `POST /api/pagamentos/webhook`.
- **Produção:** defina `FEVIRA_ENV=production`, uma `SECRET_KEY` forte e a `DATA_ENCRYPTION_KEY`. Use PostgreSQL,
  HTTPS (proxy reverso como Nginx), backups agendados e SMTP.
- **Diagramas:** as fontes Mermaid ficam em `docs/diagramas/*.mmd`. Para gerar os PNGs:
  `python docs/diagramas/gerar_diagramas.py --mermaid <caminho do mermaid.min.js>`.
