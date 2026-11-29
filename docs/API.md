# Documentação da API – Fevira

A API REST do Fevira é construída com FastAPI e segue a especificação **OpenAPI 3**. Com o servidor em execução:

- **Swagger UI (interativo):** http://localhost:8000/api/docs
- **Especificação OpenAPI (JSON):** http://localhost:8000/api/openapi.json (cópia versionada em [`api/openapi.json`](api/openapi.json))

## Convenções

| Item | Padrão |
|---|---|
| URL base | `http://localhost:8000/api` |
| Formato | JSON (UTF-8). Datas em ISO 8601 (`2026-12-02T10:00:00`, horário de Brasília, sem fuso) |
| Autenticação | `Authorization: Bearer <access_token>`, obtido em `POST /api/auth/login` (validade padrão de 8 horas) |
| Perfis | `ADMIN`, `MEMBRO` (beneficiário), `EMPRESA`, `PARCEIRO` (unidade credenciada). Cada rota valida o perfil |
| Paginação | Parâmetros `pagina` e `por_pagina`; respostas com `total` e `itens` |
| Erros | `{"detail": "mensagem"}`. Erros de validação (422) trazem também `erros: [{"campo", "rotulo", "mensagem"}]` |

### Códigos de status

| Código | Significado |
|---|---|
| 200 / 201 | Sucesso / recurso criado |
| 401 | Não autenticado, token inválido ou expirado |
| 403 | Perfil sem permissão para a funcionalidade |
| 404 | Recurso inexistente ou não pertencente ao usuário |
| 409 | Conflito (e-mail/CPF/CNPJ duplicado, horário já ocupado, fatura já paga) |
| 422 | Dados inválidos ou regra de negócio não atendida (mensagem explica o motivo) |
| 429 | Muitas tentativas de login (bloqueio temporário de 5 minutos) |

## Exemplos de uso

### Login

```http
POST /api/auth/login
Content-Type: application/json

{"email": "maria@fevira.com.br", "senha": "Fevira@123"}
```

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expira_em_minutos": 480,
  "usuario": {"id": 3, "nome": "Maria Eduarda Silva", "email": "maria@fevira.com.br", "perfil": "MEMBRO",
              "deve_trocar_senha": false, "empresa_id": null, "unidade_id": null}
}
```

### Pesquisar unidades por especialidade e distância

```http
GET /api/unidades?servico=Cardiologia&latitude=-23.5654&longitude=-46.6928&raio_km=10&ordenar=distancia
```

Retorna `total`, `pagina`, `por_pagina` e `itens` (cada unidade com serviços, nota média, distância, plano mínimo
e, para usuários autenticados, se é coberta pelo plano).

### Agendar consulta

```http
POST /api/agendamentos
Authorization: Bearer <token>
Content-Type: application/json

{"unidade_id": 7, "servico_id": 2, "data_hora": "2026-12-02T10:00:00", "observacoes": "Primeira consulta"}
```

Erro de regra de negócio (exemplo):

```json
{"detail": "Você atingiu o limite de 3 consultas do plano Básico neste mês."}
```

Erro de validação (exemplo):

```json
{"detail": "Data e horário: Os agendamentos são feitos em horários cheios (ex.: 09:00, 14:00).",
  "erros": [{"campo": "data_hora", "rotulo": "Data e horário",
             "mensagem": "Os agendamentos são feitos em horários cheios (ex.: 09:00, 14:00)."}]}
```

### Pagar fatura com cartão

```http
POST /api/faturas/12/pagar
Authorization: Bearer <token>

{"metodo": "CARTAO", "numero_cartao": "4111111111111111", "nome_titular": "MARIA E SILVA",
 "validade": "12/30", "cvv": "123", "salvar_para_recorrencia": true}
```

Resposta: objeto `Pagamento` com `status` `APROVADO` ou `RECUSADO` (e `motivo_recusa`). O número do cartão nunca é
armazenado: o gateway devolve um token, e o sistema guarda apenas bandeira e 4 últimos dígitos.

### Webhook do gateway de pagamento

```http
POST /api/pagamentos/webhook

{"transacao_id": "pix_9f1c...", "status": "APROVADO", "assinatura": "<HMAC-SHA256 de 'transacao_id:status'>"}
```

A assinatura é calculada com `PAYMENT_WEBHOOK_SECRET`. Assinaturas inválidas recebem 401. O processamento é idempotente.

### Assistente virtual (IA)

```http
POST /api/ia/assistente
Authorization: Bearer <token>

{"mensagem": "tem cardiologista perto de mim?"}
```

```json
{"resposta": "Unidades com Cardiologia cobertas pelo seu plano mais próximas de você:\n• Hospital Aurora Paulista (Bela Vista) – 3.9 km ...",
  "intencao": "unidades_proximas", "confianca": 0.873, "sugestoes": [],
  "acoes": [{"rotulo": "Ver no mapa e agendar", "link": "/app/rede?servico=Cardiologia"}]}
```

### Exportar relatório

```http
GET /api/relatorios/receita?inicio=2026-06-01&fim=2026-11-30&formato=pdf
Authorization: Bearer <token de administrador>
```

`formato` aceita `json`, `csv`, `xlsx` ou `pdf`. Os relatórios disponíveis variam por perfil (`GET /api/relatorios`).

## Endpoints (79)

### Autenticação

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/api/auth/login` | Login com e-mail e senha |
| `POST` | `/api/auth/cadastro` | Cadastro de beneficiário (pessoa física) |
| `POST` | `/api/auth/cadastro-empresa` | Cadastro de empresa (plano corporativo) |
| `GET` | `/api/auth/me` | Dados do usuário autenticado |
| `POST` | `/api/auth/trocar-senha` | Alterar a própria senha |

### Usuários

| Método | Rota | Descrição |
|---|---|---|
| `DELETE` | `/api/me` | LGPD - excluir minha conta (anonimização) |
| `PATCH` | `/api/me` | Atualizar meus dados |
| `PUT` | `/api/me/perfil-saude` | Atualizar perfil de saúde (usado pela IA) |
| `GET` | `/api/me/dados` | LGPD - exportar todos os meus dados (JSON) |
| `GET` | `/api/admin/usuarios` | Pesquisar usuários (admin) |
| `POST` | `/api/admin/usuarios` | Criar administrador ou usuário de unidade parceira (admin) |
| `PATCH` | `/api/admin/usuarios/{usuario_id}` | Ativar/desativar usuário ou alterar perfil (admin) |

### Planos

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/planos` | Listar planos (público) |
| `POST` | `/api/planos` | Criar plano (admin) |
| `GET` | `/api/planos/{plano_id}` | Detalhar plano |
| `PUT` | `/api/planos/{plano_id}` | Atualizar plano (admin) |
| `DELETE` | `/api/planos/{plano_id}` | Excluir ou desativar plano (admin) |

### Rede credenciada

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/servicos` | Especialidades e exames |
| `GET` | `/api/unidades` | Pesquisar unidades credenciadas |
| `POST` | `/api/unidades` | Cadastrar unidade parceira (admin) |
| `GET` | `/api/unidades/{unidade_id}` | Detalhar unidade |
| `PUT` | `/api/unidades/{unidade_id}` | Atualizar unidade (admin) |
| `DELETE` | `/api/unidades/{unidade_id}` | Descredenciar unidade (admin) |
| `GET` | `/api/unidades/{unidade_id}/horarios` | Horários disponíveis em um dia |
| `GET` | `/api/unidades/{unidade_id}/avaliacoes` | Avaliações da unidade |

### Assinaturas e pagamentos

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/assinaturas/minha` | Minha assinatura e uso do mês |
| `POST` | `/api/assinaturas` | Contratar plano |
| `POST` | `/api/assinaturas/alterar` | Upgrade ou downgrade de plano |
| `POST` | `/api/assinaturas/cancelar` | Cancelar assinatura (vale até o fim do período pago) |
| `POST` | `/api/assinaturas/reativar` | Desfazer cancelamento agendado |
| `GET` | `/api/cotas` | Uso das cotas do mês |
| `GET` | `/api/faturas` | Faturas (com filtros) |
| `GET` | `/api/faturas/{fatura_id}` | Detalhar fatura (com itens e pagamentos) |
| `POST` | `/api/faturas/{fatura_id}/pagar` | Pagar fatura com cartão ou PIX |
| `POST` | `/api/pagamentos/{pagamento_id}/confirmar-sandbox` | Sandbox: simula o aviso do banco confirmando um PIX |
| `POST` | `/api/pagamentos/webhook` | Webhook do gateway de pagamento (assinatura HMAC) |
| `GET` | `/api/metodos-pagamento` | Cartões salvos para cobrança recorrente |
| `DELETE` | `/api/metodos-pagamento/{metodo_id}` | Remover cartão salvo |
| `GET` | `/api/carteirinha` | Minha carteirinha digital |

### Atendimentos

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/agendamentos` | Meus agendamentos |
| `POST` | `/api/agendamentos` | Agendar consulta ou exame |
| `POST` | `/api/agendamentos/{agendamento_id}/cancelar` | Cancelar agendamento (até 2h antes) |
| `GET` | `/api/historico` | Histórico de utilização |
| `POST` | `/api/avaliacoes` | Avaliar atendimento realizado |
| `GET` | `/api/parceiro/agenda` | Agenda da unidade |
| `POST` | `/api/parceiro/agendamentos/{agendamento_id}/concluir` | Registrar comparecimento (REALIZADO) ou falta (FALTOU) |
| `POST` | `/api/parceiro/agendamentos/{agendamento_id}/cancelar` | Cancelar agendamento pela unidade |
| `POST` | `/api/parceiro/validar-carteirinha` | Validar carteirinha (QR Code ou número) |
| `POST` | `/api/parceiro/checkin` | Check-in presencial com a carteirinha |
| `GET` | `/api/parceiro/avaliacoes` | Avaliações recebidas pela unidade |
| `GET` | `/api/parceiro/atendimentos` | Atendimentos registrados na unidade |
| `GET` | `/api/agendamentos/{agendamento_id}` | Detalhar agendamento |

### Notificações e suporte

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/notificacoes` | Minhas notificações |
| `POST` | `/api/notificacoes/{notificacao_id}/lida` | Marcar notificação como lida |
| `POST` | `/api/notificacoes/lidas` | Marcar todas como lidas |
| `POST` | `/api/admin/notificacoes` | Enviar comunicado (novidades da rede) - admin |
| `GET` | `/api/suporte/tickets` | Chamados de suporte |
| `POST` | `/api/suporte/tickets` | Abrir chamado |
| `GET` | `/api/suporte/tickets/{ticket_id}` | Conversa do chamado |
| `PATCH` | `/api/suporte/tickets/{ticket_id}` | Alterar status do chamado (admin) |
| `POST` | `/api/suporte/tickets/{ticket_id}/mensagens` | Enviar mensagem no chamado |

### Empresas

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/empresa` | Dados da minha empresa |
| `PUT` | `/api/empresa/plano` | Definir plano corporativo |
| `GET` | `/api/empresa/colaboradores` | Colaboradores vinculados |
| `POST` | `/api/empresa/colaboradores` | Cadastrar colaborador |
| `DELETE` | `/api/empresa/colaboradores/{usuario_id}` | Desvincular colaborador (cancela o benefício) |
| `POST` | `/api/empresa/faturas/gerar` | Gerar fatura de adesão dos colaboradores pendentes |
| `GET` | `/api/admin/empresas` | Empresas clientes (admin) |

### Inteligência Artificial

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/ia/recomendacoes/planos` | Plano ideal para o meu perfil |
| `GET` | `/api/ia/recomendacoes/unidades` | Unidades recomendadas (cobertas pelo meu plano) |
| `POST` | `/api/ia/assistente` | Conversar com o assistente virtual |
| `GET` | `/api/ia/assistente/historico` | Histórico da conversa com o assistente |

### Gestão

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/dashboard` | Dashboard do usuário (conteúdo varia por perfil) |
| `GET` | `/api/relatorios` | Relatórios disponíveis para o meu perfil |
| `GET` | `/api/relatorios/{tipo}` | Gerar relatório (JSON, CSV, XLSX ou PDF) |
| `GET` | `/api/admin/logs` | Logs de auditoria (admin) |
| `GET` | `/api/admin/logs/acoes` | Tipos de ação registrados (admin) |
| `POST` | `/api/admin/rotinas/executar` | Executar rotinas automáticas agora (admin) |
| `GET` | `/api/saude` | Verificação de saúde (API e banco de dados) |
