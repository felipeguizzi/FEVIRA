# Testes, bugs e correções – Fevira 1.0.0

## 1. Estratégia

| Tipo | Ferramenta | Quantidade | O que cobre |
|---|---|---|---|
| Funcionais e de regras de negócio (API) | pytest + TestClient | 91 testes | Todos os módulos: autenticação, CRUD, planos, assinaturas, pagamentos, carteirinha, agendamento, parceiro, empresa, rotinas, IA, relatórios, logs, LGPD |
| Validação | pytest | Incluídos acima (dezenas de casos de dados inválidos) | Campos obrigatórios, formatos (CPF, CNPJ, e-mail, CEP, telefone, cartão), limites e regras |
| Permissões | pytest + E2E | 25 combinações perfil × rota | Acessos permitidos e negados por perfil, isolamento entre usuários |
| Navegação (E2E) | Playwright (Chromium) | 30 casos | Fluxos completos dos 4 perfis no navegador, redirecionamentos, menus, layout mobile |
| Desempenho | Cabeçalho `X-Response-Time-ms` | 8 rotas medidas | Tempo de resposta da API |

Como executar:

```bash
cd backend && python -m pytest -v                              # testes da API
python e2e/test_navegacao.py --url http://localhost:8000       # E2E (servidor rodando com banco recém-populado)
```

**Último resultado (29/11/2026):** 91 de 91 testes da API aprovados (cerca de 32 s) e 30 de 30 casos E2E aprovados,
sem erros de JavaScript no console. A lista dos casos E2E está em [evidencias/resultado-e2e.txt](evidencias/resultado-e2e.txt).

## 2. Casos de teste funcionais (principais)

| ID | Módulo | Caso | Resultado esperado | Obtido |
|---|---|---|---|---|
| CT01 | Autenticação | Login com credenciais válidas | Token JWT e dados do usuário; CPF exibido mascarado | Aprovado |
| CT02 | Autenticação | Login com senha errada | 401 "E-mail ou senha incorretos." | Aprovado |
| CT03 | Autenticação | 6ª tentativa após 5 falhas | 429, bloqueio temporário | Aprovado |
| CT04 | Autenticação | Rotas protegidas sem token / token inválido | 401 "Faça login para continuar." | Aprovado |
| CT05 | Cadastro | Beneficiário válido | 201, notificação de boas-vindas | Aprovado |
| CT06 | Cadastro | E-mail ou CPF duplicados | 409 com mensagem específica | Aprovado |
| CT07 | Cadastro | Empresa com CNPJ válido / duplicado / inválido | 201 / 409 / 422 | Aprovado |
| CT08 | Unidades (CRUD) | Criar, consultar, atualizar, excluir | Operações persistidas; exclusão física sem histórico | Aprovado |
| CT09 | Unidades | Excluir unidade com histórico | Unidade desativada, futuros cancelados | Aprovado |
| CT10 | Rede | Filtros por tipo, especialidade, nível, raio, busca textual, ordenação e paginação | Somente registros compatíveis, ordenados | Aprovado |
| CT11 | Planos | CRUD administrativo e nome duplicado | 201/200; 409 para duplicado | Aprovado |
| CT12 | Assinatura | Contratar → fatura → pagar com cartão aprovado | Assinatura ATIVA, carteirinha emitida, cartão salvo (final 1111) | Aprovado |
| CT13 | Pagamento | Cartão recusado (final 0002) | Pagamento RECUSADO, assinatura continua pendente | Aprovado |
| CT14 | Pagamento | PIX + webhook com assinatura HMAC válida/inválida | Ativação / 401 | Aprovado |
| CT15 | Pagamento | Pagar fatura já paga | 409 | Aprovado |
| CT16 | Assinatura | Upgrade com período cheio e com 15 dias restantes | Cobrança proporcional (≈ R$ 780,00 e R$ 150,00) e troca após pagamento | Aprovado |
| CT17 | Assinatura | Downgrade agendado e desfeito | Próximo plano definido / removido | Aprovado |
| CT18 | Assinatura | Cancelar e reativar | Cancelamento no fim do período / desfeito | Aprovado |
| CT19 | Carteirinha | Validar por QR Code e por número; plano que não cobre; QR expirado | Válida / "não cobre" / "expirado" | Aprovado |
| CT20 | Agendamento | Agendar dentro das regras | 201, cota consumida, notificação | Aprovado |
| CT21 | Agendamento | Sem plano, unidade fora do plano, fora do horário, antecedência, 60 dias, meia hora, serviço inexistente na unidade, domingo | 422 com mensagem específica | Aprovado |
| CT22 | Agendamento | Conflito de horário do usuário e lotação do horário | 409 | Aprovado |
| CT23 | Agendamento | Limite mensal (3 consultas no Básico) | 4ª consulta recusada; exame com cota própria aceito | Aprovado |
| CT24 | Agendamento | Cancelar com menos de 2 h / com antecedência | 422 / cancelado com cota devolvida | Aprovado |
| CT25 | Parceiro | Concluir antes do horário / após | 422 / REALIZADO e histórico gerado | Aprovado |
| CT26 | Avaliação | Avaliar antes do atendimento, nota 6, duplicada | 422 / 422 / 409 | Aprovado |
| CT27 | Check-in | Consulta sem agendamento; com agendamento; pronto-socorro | 422 / registrado / registrado | Aprovado |
| CT28 | Empresa | Plano corporativo, 10 colaboradores, fatura com 10% de desconto, PIX | Colaboradores ATIVOS, carteirinha com nome da empresa | Aprovado |
| CT29 | Empresa | Desvincular colaborador | Benefício cancelado | Aprovado |
| CT30 | Rotinas | Renovação com cartão salvo | Nova fatura paga automaticamente | Aprovado |
| CT31 | Rotinas | Downgrade e cancelamento aplicados na renovação | Plano trocado / assinatura encerrada | Aprovado |
| CT32 | Rotinas | Fatura vencida há mais de 5 dias | Assinatura SUSPENSA, carteirinha inválida, agendamento bloqueado; pagamento reativa | Aprovado |
| CT33 | Rotinas | Lembrete 24 h | Notificação enviada uma única vez | Aprovado |
| CT34 | IA | Recomendação de plano para perfil econômico / de alto uso | Básico / Intermediário ou Premium | Aprovado |
| CT35 | IA | Recomendação de unidades para plano Básico | Somente unidades nível 1, ordenadas por pontuação | Aprovado |
| CT36 | IA | Classificação de 14 frases (inclusive com erros de digitação) | Intenção correta com confiança ≥ 0,30 | Aprovado |
| CT37 | IA | Assistente com pergunta fora do escopo | "nao_entendido" e atalho para o suporte | Aprovado |
| CT38 | Dashboard | Dashboards dos 4 perfis | Dados reais, séries de 6 e 12 meses | Aprovado |
| CT39 | Relatórios | 6 relatórios em JSON e exportação CSV/XLSX/PDF | Arquivos válidos (BOM UTF-8, ZIP, %PDF) | Aprovado |
| CT40 | Relatórios | Filtro por status; período invertido; perfil sem acesso | Linhas filtradas / 422 / 403 | Aprovado |
| CT41 | Logs | Registro e filtro por ação; ausência de senhas no log | Encontrado; nenhuma senha | Aprovado |
| CT42 | LGPD | Exportar dados e excluir conta | JSON completo; login bloqueado; dados anonimizados | Aprovado |
| CT43 | Suporte | Abrir, responder, resolver e reabrir chamado | Status e notificações corretos; outro usuário não acessa | Aprovado |
| CT44 | Notificações | Comunicado do admin, marcar lida e marcar todas | Contador zerado | Aprovado |

## 3. Testes de validação (exemplos)

| Entrada | Mensagem exibida |
|---|---|
| CPF `111.111.111-11` / `123.456.789-00` | "CPF inválido." |
| Senha `curta1` | "A senha deve ter no mínimo 8 caracteres, com letras e números." |
| Data de nascimento de menor de idade | "O titular deve ter 18 anos ou mais." |
| Aceite LGPD desmarcado | "É necessário aceitar os termos de uso e a política de privacidade (LGPD)." |
| Telefone com 4 dígitos | "Telefone deve ter DDD + número (10 ou 11 dígitos)." |
| CPF ausente no JSON | "CPF: Campo obrigatório." |
| Unidade com fechamento antes da abertura | "O horário de fechamento deve ser posterior ao de abertura." |
| Clínica marcada com pronto-socorro 24h | "Somente hospitais podem ter pronto-socorro 24h." |
| Cartão com número inválido (Luhn) / vencido / CVV curto | "Número do cartão inválido." / "Cartão vencido." / "CVV deve ter 3 dígitos." |
| Agendamento às 10:30 | "Os agendamentos são feitos em horários cheios (ex.: 09:00, 14:00)." |
| Nota de avaliação 6 | "Deve ser menor ou igual a 5." |

No frontend, os formulários repetem as principais validações antes do envio (destacando cada campo) e exibem as
mensagens do servidor quando a regra só pode ser verificada no backend.

## 4. Testes de navegação (E2E)

Os 30 casos percorrem: página inicial, redirecionamento de rota protegida, login inválido, validações e cadastro,
perfil de saúde e recomendação, contratação com cartão recusado e aprovado, busca e agendamento, cancelamento com
confirmação, assistente virtual, bloqueio de área administrativa para beneficiário, navegação pelo menu, dashboards
dos 4 perfis, histórico, faturas, carteirinha, check-in, agenda e avaliações do parceiro, cadastro de colaborador
com fatura corporativa e PIX, CRUD de unidade, relatórios com filtros e downloads de PDF e Excel, logs, planos,
usuários, chamados, Swagger e o layout mobile (barra inferior e carteirinha).

## 5. Desempenho (RNF02)

Medição na base de demonstração (cerca de 50 beneficiários ativos, 24 unidades e 6 meses de histórico):

| Rota | Tempo (ms) |
|---|---|
| `GET /api/dashboard` (admin) | 17,7 |
| `GET /api/unidades` | 6,9 |
| `GET /api/relatorios/receita` | 43,5 |
| `GET /api/admin/logs` | 6,8 |
| `GET /api/faturas` | 13,3 |
| `GET /api/ia/recomendacoes/unidades` | 28,6 |
| `GET /api/ia/recomendacoes/planos` | 16,6 |

Todas bem abaixo do limite de 3 segundos definido no RNF02.

## 6. Bugs encontrados e correções

| ID | Encontrado em | Descrição | Correção | Situação |
|---|---|---|---|---|
| BUG-01 | Testes da API (agendamento) | O uso de cotas considerava apenas o mês atual; agendamentos para o mês seguinte não apareciam no saldo daquele mês | Parâmetro `referencia` em `GET /api/cotas`; a regra de limite já usava o mês do atendimento | Corrigido |
| BUG-02 | Revisão LGPD | O relatório de utilização da empresa mostrava serviço e unidade de cada atendimento do colaborador (dado de saúde) | Relatório da empresa passou a ser agregado (quantidade e data do último atendimento por colaborador) | Corrigido |
| BUG-03 | Testes sem internet | Fontes carregadas do Google Fonts não apareciam sem conexão | Fontes empacotadas localmente (Fontsource), o que também beneficia o PWA | Corrigido |
| BUG-04 | Teste E2E (Swagger) | A documentação da API dependia de CDN e ficava em branco sem internet | Swagger UI servido localmente em `/api/static/swagger` | Corrigido |
| BUG-05 | Console do navegador | Ao abrir o site sem login, o app chamava `/api/auth/me` e gerava erro 401 no console | A sessão só é consultada quando existe token | Corrigido |
| BUG-06 | Revisão visual | Painéis lado a lado desalinhados (margem herdada) e menu lateral sem altura total em páginas longas | Ajuste de CSS (margem só entre painéis empilhados; fundo do menu na grade) | Corrigido |
| BUG-07 | Dados de demonstração | A beneficiária inadimplente tinha período pago futuro e fatura vencida ao mesmo tempo (estado impossível) | Seed gera o ciclo correto: última mensalidade recusada, vencida e assinatura suspensa | Corrigido |
| BUG-08 | E2E (pagamento) | Mensagem "Cartão recusado pelo emissor.." com ponto duplicado | Ajuste na composição da mensagem | Corrigido |
| BUG-09 | E2E (notificações) | Valores nas mensagens do servidor com ponto decimal ("R$ 341.82") | Função `brl()` no padrão brasileiro ("R$ 341,82") em todas as mensagens | Corrigido |
| BUG-10 | Agendamento | Mensagem de erro permanecia visível depois que o usuário corrigia a escolha | O erro é limpo ao escolher serviço ou horário | Corrigido |
| BUG-11 | Verificação de dependências | `numpy` 2.5 não instala em Python 3.11; `uvicorn[standard]` trazia dependências desnecessárias | Requisito mínimo definido como Python 3.12; uso do `uvicorn` sem extras; instalação verificada para Windows e macOS | Corrigido |

**Pendências conhecidas (limitações justificadas):**
- Pagamentos rodam em gateway **sandbox**: a integração com um provedor real exige contrato e credenciais
  comerciais. A arquitetura está pronta (interface do gateway e webhook assinado).
- O mapa depende de internet (imagens do OpenStreetMap). Sem conexão, a lista de unidades e as distâncias
  continuam funcionando.
- A leitura do QR Code pela câmera depende do leitor da recepção. A tela de check-in aceita o código colado ou o
  número da carteirinha digitado.
