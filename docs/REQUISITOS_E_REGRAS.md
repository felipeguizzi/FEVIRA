# Requisitos, casos de uso e regras de negócio – Fevira (versão 1.0.0)

Este documento consolida os requisitos definidos na Sprint 01, o que foi efetivamente implementado e as regras de
negócio vigentes na versão final.

## 1. Requisitos funcionais

| Código | Requisito | Situação | Onde está |
|---|---|---|---|
| RF01 | Cadastro e autenticação de usuários (pessoa física e empresas) | Implementado | `routers/auth.py`, telas Entrar e Criar conta |
| RF02 | Cadastro de hospitais, clínicas e laboratórios parceiros | Implementado (CRUD principal) | `routers/rede.py`, Admin > Rede credenciada |
| RF03 | Catálogo de planos com comparação de coberturas e preços | Implementado | `routers/planos.py`, página inicial e Meu plano |
| RF04 | Contratação e upgrade/downgrade de planos | Implementado | `services/assinaturas.py`, Meu plano |
| RF05 | Carteirinha digital vinculada ao plano ativo | Implementado (QR Code assinado) | `services/carteirinha.py`, Carteirinha |
| RF06 | Busca de unidades por localização/geolocalização | Implementado (filtros, raio, mapa) | `routers/rede.py`, Rede credenciada |
| RF07 | Agendamento de consultas e exames | Implementado | `services/agenda.py`, Unidade > Agendar |
| RF08 | Histórico de utilização na rede | Implementado | `/api/historico`, Histórico de uso |
| RF09 | Pagamentos e assinaturas recorrentes via gateway | Implementado com gateway em modo sandbox | `services/pagamentos.py`, Pagamento |
| RF10 | Avaliação de hospitais e clínicas após o atendimento | Implementado | `/api/avaliacoes`, Agendamentos > Avaliar |
| RF11 | Notificações de agendamentos, vencimentos e novidades | Implementado (no app e por e-mail opcional) | `services/notificacoes.py`, `services/rotinas.py` |
| RF12 | Painel administrativo de parceiros, planos e usuários | Implementado | Área do administrador |
| RF13 | Canal de suporte/chat | Implementado (chamados com conversa) | `routers/comunicacao.py`, Suporte |
| RF14 | Recomendações com IA de planos, centros médicos e serviços | Implementado | `ai/recomendador.py`, Recomendações |

> **Ajuste em relação à Sprint 01:** o documento inicial tinha dois requisitos com o código RF08 (histórico e IA) e
> dois casos de uso UC11. Na versão final, o requisito de IA passou a ser **RF14** e o assistente virtual, **UC12**.

## 2. Requisitos não funcionais

| Código | Requisito | Como foi atendido |
|---|---|---|
| RNF01 | Segurança e LGPD para dados sensíveis | Senhas com bcrypt; CPF criptografado (Fernet) e exibido mascarado; cartões tokenizados; JWT; cabeçalhos de segurança |
| RNF02 | Telas principais em até 3 s | Respostas da API medidas no cabeçalho `X-Response-Time-ms` (tipicamente abaixo de 100 ms com a base de demonstração); frontend compilado e minificado |
| RNF03 | Disponibilidade 24/7 | Servidor ASGI (Uvicorn) com verificação de saúde em `/api/saude`; rotinas resilientes (falhas não derrubam o servidor) |
| RNF04 | Usabilidade: responsiva, intuitiva e acessível | Layout responsivo (menu lateral e barra inferior no celular), fonte Atkinson Hyperlegible, foco visível, rótulos e mensagens claras |
| RNF05 | Escalabilidade | API sem estado (JWT), ORM compatível com PostgreSQL, índices nas colunas de busca |
| RNF06 | Web, Android e iOS | Progressive Web App instalável (manifest e service worker) |
| RNF07 | Backup e recuperação | `python -m scripts.backup_db` (cópia consistente com rotação dos 14 últimos backups) |
| RNF08 | Logs de acesso e transações | Tabela `logs_auditoria` com usuário, ação, entidade, IP e data, consultável pelo administrador |
| RNF09 | Privacidade (LGPD) | Consentimento registrado, exportação de dados (JSON), exclusão por anonimização, relatórios da empresa sem dados de saúde |
| RNF10 | Confiabilidade da IA | Recomendações calculadas na hora com dados atuais do banco e restritas às unidades cobertas pelo plano |
| RNF11 | Manutenibilidade | Camadas separadas (rotas, serviços, IA, modelos), testes automatizados, planos e unidades configuráveis pelo admin |

## 3. Casos de uso

| Código | Caso de uso | Ator |
|---|---|---|
| UC01 | Cadastrar usuário e selecionar plano | Beneficiário |
| UC02 | Comparar planos | Visitante/Beneficiário |
| UC03 | Buscar unidade credenciada por localização | Visitante/Beneficiário |
| UC04 | Agendar consulta ou exame | Beneficiário |
| UC05 | Utilizar carteirinha digital no atendimento presencial | Beneficiário e Parceiro |
| UC06 | Efetuar pagamento/assinatura | Beneficiário/Empresa |
| UC07 | Avaliar atendimento | Beneficiário |
| UC08 | Cadastrar hospital/clínica parceiro | Administrador |
| UC09 | Contratar plano corporativo | Empresa |
| UC10 | Consultar histórico de utilização e faturas | Beneficiário/Empresa |
| UC11 | Receber recomendações da IA | Beneficiário |
| UC12 | Consultar informações com o assistente virtual | Beneficiário |

## 4. Regras de negócio

**RN01 – Planos e níveis de rede.** Cada unidade pertence a um nível de rede (1, 2 ou 3), e um plano de nível N
acessa as unidades de nível menor ou igual a N.

| Plano | Nível | Mensalidade | Consultas/mês | Exames/mês | Pronto-socorro | Internação | Telemedicina |
|---|---|---|---|---|---|---|---|
| Básico | 1 | R$ 269,70 | 3 | 2 | Não | Não | Sim |
| Intermediário | 2 | R$ 569,70 | 6 | 6 | Sim | Não | Sim |
| Premium | 3 | R$ 1.049,70 | Ilimitadas | 15 | Sim | Sim | Sim |

**RN02 – Sem carência.** A assinatura é ativada no pagamento da primeira fatura. Cada período dura um mês (até o mesmo
dia do mês seguinte).

**RN03 – Uma assinatura por beneficiário.** Escolher outro plano antes de pagar a adesão substitui a assinatura
pendente, e a fatura anterior é cancelada.

**RN04 – Upgrade e downgrade.** O upgrade é liberado após o pagamento da diferença proporcional:
`(preço novo − preço atual) × dias restantes ÷ 30`. Se o valor for menor que R$ 1,00, é aplicado sem cobrança. O
downgrade é agendado para a próxima renovação e pode ser desfeito antes dela.

**RN05 – Cancelamento.** Um plano ativo continua válido até o fim do período pago, e o cancelamento pode ser desfeito
até lá. Assinaturas pendentes ou suspensas são canceladas na hora, junto com as faturas em aberto. Não há multa.

**RN06 – Renovação recorrente.** No fim do período, o sistema gera a mensalidade e cobra automaticamente o cartão
salvo. Sem cartão salvo, ou com cobrança recusada, a fatura fica em aberto com vencimento em 3 dias.

**RN07 – Inadimplência.** Fatura não paga até o vencimento passa a "Vencida". Depois de 5 dias de tolerância, a
assinatura é suspensa: a carteirinha fica inválida e não é possível agendar. O pagamento reativa o plano na hora.

**RN08 – Agendamento.** Exige plano ativo, unidade ativa e coberta pelo plano, e serviço oferecido pela unidade.
O horário deve ser cheio, com pelo menos 1 hora e no máximo 60 dias de antecedência, e dentro do funcionamento da
unidade (domingos fechados, exceto unidades com pronto-socorro 24h). Também é preciso haver vaga no horário
(capacidade por horário) e não ter outro agendamento no mesmo horário. Com cancelamento agendado, a data precisa
ser anterior ao fim do plano.

**RN09 – Cotas mensais.** Consultas e exames contam separadamente, no mês da data do atendimento. Consomem cota
os agendamentos "Agendado", "Realizado" e "Falta". Cancelados não consomem.

**RN10 – Cancelamento de agendamento.** O beneficiário cancela até 2 horas antes, e a cota é devolvida. A unidade
pode cancelar a qualquer momento, e o beneficiário é notificado.

**RN11 – Conclusão do atendimento.** A unidade registra "Realizado" ou "Falta" a partir de 30 minutos antes do
horário. "Realizado" gera o registro no histórico de utilização e libera a avaliação.

**RN12 – Check-in com carteirinha.** A carteirinha precisa ser válida e cobrir a unidade. Consulta ou exame exige
agendamento do beneficiário para o mesmo dia naquela unidade. Pronto-socorro dispensa agendamento, mas exige plano
com pronto-socorro e unidade com atendimento 24h.

**RN13 – Carteirinha digital.** É emitida na ativação do plano, com número no formato FEV + 13 dígitos. O QR Code
contém um token assinado (JWT) válido por 10 minutos, renovado automaticamente na tela, o que impede o uso de
capturas antigas. A carteirinha é inválida com o plano suspenso ou sem plano.

**RN14 – Avaliações.** Apenas atendimentos realizados podem ser avaliados, uma única vez cada, com nota de 1 a 5 e
comentário opcional de até 500 caracteres.

**RN15 – Plano corporativo.**
- A empresa define o plano antes de cadastrar colaboradores.
- Cada colaborador recebe uma senha provisória, que deve trocar no primeiro acesso.
- A fatura de adesão cobre os colaboradores pendentes, com desconto por volume de 10% (a partir de 10 colaboradores)
  ou 15% (a partir de 50).
- O colaborador não altera nem cancela o próprio plano.
- Desvincular um colaborador cancela o benefício na hora.
- Uma troca do plano da empresa vale na próxima renovação de cada colaborador ativo (pendentes mudam imediatamente).
- Um CPF com plano individual vigente não pode ser vinculado.

**RN16 – Cadastro.** O CPF precisa ser válido (dígitos verificadores) e único. O e-mail também é único. O titular
deve ter 18 anos ou mais. A senha precisa ter 8 ou mais caracteres, com letras e números. O aceite da LGPD é
obrigatório. Empresas informam um CNPJ válido e único.

**RN17 – Acesso.** Depois de 5 tentativas de login inválidas, o e-mail fica bloqueado por 5 minutos. A sessão dura
8 horas. Cada perfil acessa apenas as funcionalidades das suas atribuições.

**RN18 – Privacidade.** O usuário pode exportar seus dados e excluir a conta. A exclusão anonimiza os dados pessoais
e cancela plano, agendamentos futuros e cartões salvos. A empresa vê apenas a quantidade de atendimentos de cada
colaborador, nunca especialidades ou unidades.

**RN19 – Descredenciamento.** Uma unidade com histórico é desativada (não excluída), seus agendamentos futuros são
cancelados e os beneficiários são avisados. Um plano com assinaturas é desativado para novas vendas.

**RN20 – Notificações.**
- Confirmações de agendamento, pagamento, ativação, upgrade e suporte.
- Lembrete 24 horas antes do atendimento.
- Aviso de fatura que vence no dia seguinte.
- Aviso de fatura vencida e de suspensão do plano.

Os avisos automáticos não são duplicados.

**RN21 – IA.** As recomendações consideram somente unidades cobertas pelo plano ativo. Quando a confiança do
assistente fica abaixo de 30%, ele pede que o usuário reformule a pergunta e indica o suporte humano.
