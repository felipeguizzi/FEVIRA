# Fevira

**Uma rede de acesso facilitado a hospitais, clínicas e laboratórios particulares por assinatura mensal.**

O Fevira conecta pessoas sem plano de saúde tradicional (autônomos, freelancers, MEIs e colaboradores de pequenas
empresas) a uma rede credenciada de hospitais, clínicas e laboratórios particulares. Funciona por planos de
assinatura flexíveis (Básico, Intermediário e Premium), sem carência e sem fidelidade. Cada plano dá acesso a um
nível da rede e a uma quantidade mensal de consultas e exames.

Projeto desenvolvido na disciplina **Fábrica de Software** (turma 8NA), integrado ao componente de
Inteligência Artificial da disciplina **Tópicos Avançados**.

> Versão atual: **1.0.0** (Code Freeze da Sprint 12). Veja o [CHANGELOG](CHANGELOG.md).

---

## Objetivo da solução

Ampliar o acesso à saúde particular com uma alternativa intermediária entre o plano de saúde tradicional e a
consulta avulsa. O app permite comparar planos, contratar e pagar online, usar uma carteirinha digital, buscar
unidades por especialidade e distância, agendar consultas e exames, avaliar atendimentos e receber recomendações
personalizadas de uma IA. Tudo isso com controle de acesso por perfil e conformidade com a LGPD.

## Funcionalidades

| Perfil | O que pode fazer |
|---|---|
| **Beneficiário** | Cadastro com CPF, perfil de saúde, comparação e contratação de planos, upgrade/downgrade/cancelamento, pagamento por cartão (com recorrência) ou PIX, carteirinha digital com QR Code, busca da rede com filtros e mapa, agendamento e cancelamento, histórico de uso, avaliações, recomendações e assistente virtual com IA, suporte, notificações, exportação e exclusão de dados (LGPD) |
| **Empresa** | Plano corporativo, cadastro de colaboradores, fatura única com desconto por volume, painel de utilização e relatórios (agregados, sem dados de saúde) |
| **Unidade parceira** | Agenda do dia, validação da carteirinha (QR Code ou número), check-in, registro de comparecimento ou falta, avaliações recebidas, relatórios |
| **Administrador** | Dashboard com indicadores reais, CRUD de unidades e planos, gestão de usuários e empresas, relatórios com exportação (CSV/XLSX/PDF), logs de auditoria, chamados de suporte, comunicados e execução das rotinas automáticas |

**Componente de IA:** recomendação de planos por otimização multicritério (perfil de saúde e histórico real),
recomendação híbrida de unidades com aprendizado de máquina (TF-IDF, filtragem colaborativa, média bayesiana e
proximidade, sempre restrita à cobertura do plano) e assistente virtual em linguagem natural (classificador de
intenções TF-IDF + regressão logística, com scikit-learn). Detalhes no [Manual Técnico](docs/MANUAL_TECNICO.md#7-componente-de-inteligência-artificial).

## Tecnologias utilizadas

| Camada | Tecnologias |
|---|---|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic 2, Uvicorn |
| Banco de dados | SQLite (padrão, sem instalação); estrutura compatível com PostgreSQL |
| Segurança | JWT (PyJWT), bcrypt, criptografia Fernet (CPF), HMAC (webhooks), logs de auditoria |
| IA | scikit-learn, NumPy |
| Relatórios | ReportLab (PDF), openpyxl (XLSX), CSV |
| Frontend | React 19, TypeScript, Vite, React Router, Recharts, Leaflet/OpenStreetMap, PWA (manifest e service worker) |
| Aplicativo Android | Capacitor 8 (APK gerado pelo GitHub Actions) |
| Testes | pytest (91 testes de API/regras), Playwright (30 testes de navegação E2E) |
| Documentação da API | OpenAPI 3 / Swagger UI em `/api/docs` |

## Requisitos para execução

- **Python 3.12 ou superior** ([python.org](https://www.python.org/downloads/)). No Windows, marque "Add Python to PATH" na instalação.
- **Node.js 22 LTS** (ou 20.19+) ([nodejs.org](https://nodejs.org/)), apenas para compilar o frontend.
- Git (opcional, para clonar o repositório).
- Internet apenas para instalar as dependências e para exibir os mapas. Depois de instalado, o sistema funciona localmente.

## Instalação e configuração

```bash
git clone https://github.com/felipeguizzi/FEVIRA.git
cd FEVIRA
```

### 1. Backend (API)

```bash
cd backend
python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
#   (se o PowerShell bloquear o script: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)
# Windows (cmd):         .venv\Scripts\activate.bat
# Linux/macOS:           source .venv/bin/activate
pip install -r requirements.txt
```

No Windows, se o comando `python` não for reconhecido, use `py` no lugar (ex.: `py -m venv .venv`).

Opcional: copie `backend/.env.example` para `backend/.env` e ajuste as variáveis (chave secreta, SMTP etc.).
Sem o `.env`, o sistema usa valores padrão de desenvolvimento.

### 2. Frontend (interface)

Em outro terminal, a partir da pasta do projeto:

```bash
cd frontend
npm install
npm run build
```

O `build` gera a pasta `frontend/dist`, que o backend passa a servir automaticamente.

## Configuração do banco de dados

- Por padrão, o banco **SQLite** é criado automaticamente em `backend/data/fevira.db` na primeira execução, já com
  os **dados de demonstração** (24 unidades fictícias, 3 planos, usuários de todos os perfis e 6 meses de histórico).
- Para recriar o banco do zero com os dados de demonstração:
  ```bash
  cd backend
  python -m app.seed --reset
  ```
- Para usar **PostgreSQL**: instale o driver (`pip install "psycopg[binary]"`) e defina
  `DATABASE_URL=postgresql+psycopg://usuario:senha@localhost:5432/fevira` no `.env`. As tabelas são criadas na
  inicialização. O script DDL está em [`docs/banco/schema_postgresql.sql`](docs/banco/schema_postgresql.sql).
  O ambiente testado e usado na apresentação é o SQLite.
- Backup do banco SQLite: `python -m scripts.backup_db` (mantém os 14 backups mais recentes em `backend/backups/`).

## Como executar

**Modo único (recomendado para demonstração)**, com o frontend já compilado:

```bash
cd backend
python -m uvicorn app.main:app --port 8000
```

Acesse **http://localhost:8000**. A documentação da API fica em **http://localhost:8000/api/docs**.

**Modo desenvolvimento** (com recarga automática do frontend): rode o backend como acima e, em outro terminal:

```bash
cd frontend
npm run dev
```

Acesse **http://localhost:5173**. As chamadas `/api` são encaminhadas para a porta 8000.

### Contas de demonstração

| Perfil | E-mail | Senha |
|---|---|---|
| Beneficiária (Premium, com histórico) | maria@fevira.com.br | Fevira@123 |
| Beneficiário sem plano | carlos@fevira.com.br | Fevira@123 |
| Beneficiária inadimplente (plano suspenso) | livia@fevira.com.br | Fevira@123 |
| Empresa (RH) | rh@techsolucoes.com.br | Empresa@123 |
| Unidade parceira (Hospital Aurora) | recepcao@hospitalaurora.com.br | Parceiro@123 |
| Administrador | admin@fevira.com.br | Admin@123 |

Pagamentos usam um **gateway em modo sandbox** (nenhum valor é cobrado): o cartão `4111 1111 1111 1111` é aprovado
e o `4000 0000 0000 0002` é recusado. O PIX é confirmado pelo botão "Simular confirmação do banco".

### Instalar como aplicativo (PWA)

Com o sistema aberto no Chrome/Edge (computador ou Android), use **Instalar aplicativo** no menu do navegador. No
iPhone (Safari), use **Compartilhar → Adicionar à Tela de Início**. Para instalar pelo celular, o sistema precisa
estar acessível pela rede (por exemplo, `uvicorn app.main:app --host 0.0.0.0`) e, fora do `localhost`, servido via HTTPS.

### Publicação online (demonstração)

O arquivo `render.yaml` publica o Fevira no plano gratuito do [Render](https://render.com), com um endereço
`https://...onrender.com` que abre no navegador do computador e do celular e no aplicativo Android.

1. Crie uma conta no Render entrando com o GitHub (não é preciso cartão de crédito).
2. No painel, clique em **New > Blueprint**, escolha este repositório e clique em **Apply**.
3. Aguarde o primeiro deploy (cerca de 5 minutos) e abra o endereço exibido no serviço **fevira**.

Limitações do plano gratuito: o serviço "dorme" após 15 minutos sem acesso e leva cerca de 1 minuto para acordar no
acesso seguinte; ao acordar, o banco SQLite é recriado com os dados de demonstração (alterações feitas antes são
perdidas). Para uma apresentação, abra o endereço alguns minutos antes. O pagamento continua em modo sandbox
(`FEVIRA_ENV=demonstracao`).

### Aplicativo Android (APK)

O APK é gerado automaticamente pelo GitHub Actions a cada alteração do frontend e fica no branch
[`apk`](https://github.com/felipeguizzi/FEVIRA/tree/apk) (arquivo `Fevira.apk`). Ele traz a interface instalada no
celular e se conecta ao servidor que roda no computador, pela rede Wi-Fi.

1. No computador, inicie o servidor aceitando conexões da rede local:
   ```bash
   cd backend
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   Se o Windows perguntar, permita o acesso do Python em **redes privadas**.
2. Descubra o IP do computador: no Windows, `ipconfig` (campo **Endereço IPv4** da rede Wi-Fi); no macOS,
   `ipconfig getifaddr en0`; no Linux, `hostname -I`.
3. No celular, baixe [Fevira.apk](https://github.com/felipeguizzi/FEVIRA/raw/apk/Fevira.apk), toque no arquivo e
   permita a instalação de apps dessa fonte quando o Android pedir.
4. Abra o Fevira, informe o IP (por exemplo, `192.168.0.10`; a porta 8000 é usada quando nenhuma é informada) e toque
   em **Conectar**. O celular e o computador precisam estar na mesma rede Wi-Fi.

Se o Fevira estiver publicado online (seção anterior), basta informar o endereço do site, como
`fevira.onrender.com`, sem precisar do computador ligado.

O endereço pode ser trocado depois pelo link **Alterar**, na tela de login. Se você criou um `backend/.env`, mantenha
`http://localhost` em `CORS_ORIGINS` (veja o `.env.example`), pois é a origem usada pelo aplicativo.

Para compilar o APK localmente (requer Android Studio ou Android SDK com JDK 21):

```bash
cd frontend
npm run build
npx cap sync android
cd android && ./gradlew assembleDebug    # gera app/build/outputs/apk/debug/app-debug.apk
```

## Testes

```bash
cd backend
python -m pytest                       # 91 testes automatizados da API e das regras de negócio
```

Testes de navegação ponta a ponta (com o servidor rodando e o banco recém-populado):

```bash
pip install playwright && python -m playwright install chromium
python e2e/test_navegacao.py --url http://localhost:8000 --saida docs/evidencias
```

Resultados e casos de teste: [docs/TESTES.md](docs/TESTES.md).

## Estrutura do projeto

```
FEVIRA/
├── backend/
│   ├── app/
│   │   ├── main.py            # aplicação FastAPI, tratamento de erros, Swagger, frontend estático
│   │   ├── models.py          # 21 tabelas (SQLAlchemy)
│   │   ├── schemas.py         # validações de entrada/saída (Pydantic)
│   │   ├── deps.py            # autenticação JWT e controle de perfis
│   │   ├── seed.py            # dados de demonstração
│   │   ├── core/              # configuração, segurança, utilitários (CPF/CNPJ, datas, distância)
│   │   ├── routers/           # rotas REST por módulo (79 endpoints)
│   │   ├── services/          # regras de negócio (assinaturas, pagamentos, agenda, rotinas, relatórios...)
│   │   ├── ai/                # componente de IA (recomendador e assistente)
│   │   └── static/swagger/    # Swagger UI local (funciona sem internet)
│   ├── scripts/               # backup do banco e geração do DDL
│   ├── tests/                 # testes automatizados (pytest)
│   └── requirements.txt
├── frontend/
│   ├── android/               # projeto Android (Capacitor) que gera o APK
│   ├── public/                # ícones, manifest e service worker (PWA)
│   └── src/
│       ├── components/        # layout, mapa, carteirinha, componentes de interface
│       └── pages/             # telas: publico, membro, empresa, parceiro, admin, comum
├── .github/workflows/         # compilação automática do APK
├── e2e/                       # testes de navegação (Playwright)
├── render.yaml                # publicação de demonstração no Render
└── docs/                      # manuais, API, regras, testes, diagramas, banco e evidências
```

## Documentação

- [Manual do Usuário](docs/MANUAL_USUARIO.md)
- [Manual Técnico](docs/MANUAL_TECNICO.md)
- [Documentação da API](docs/API.md) (Swagger em `/api/docs`, especificação em [`docs/api/openapi.json`](docs/api/openapi.json))
- [Requisitos e regras de negócio](docs/REQUISITOS_E_REGRAS.md)
- [Testes, bugs e correções](docs/TESTES.md)
- [Apresentação e vídeos](docs/APRESENTACAO.md)
- Diagramas: [arquitetura](docs/diagramas/arquitetura.png), [classes](docs/diagramas/classes.png),
  [MER](docs/diagramas/mer.png), [modelo relacional](docs/diagramas/relacional.png),
  [navegação](docs/diagramas/navegacao.png)

## Integrantes

| Nome | Papel |
|---|---|
| Felipe Guizzi | Scrum Master e desenvolvedor (turma 8NA) |

## Licença e aviso

Projeto acadêmico. Unidades, empresas e pessoas presentes nos dados de demonstração são fictícias. Pagamentos
ocorrem apenas em ambiente sandbox. Em emergências médicas, ligue 192 (SAMU).
