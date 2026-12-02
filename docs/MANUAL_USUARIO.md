# Manual do Usuário – Fevira

## 1. Apresentação

O **Fevira** dá acesso a hospitais, clínicas e laboratórios particulares por uma mensalidade, sem carência e sem
fidelidade. Você escolhe um plano, recebe a carteirinha digital na hora e usa a rede credenciada para consultas,
exames e, nos planos que incluem, pronto-socorro.

O sistema funciona no navegador do computador e do celular. Também pode ser instalado como aplicativo (veja a
seção 9).

## 2. Público-alvo e perfis de acesso

| Perfil | Quem é | O que faz no Fevira |
|---|---|---|
| Beneficiário | Pessoa física (titular, 18 anos ou mais) ou colaborador de empresa cliente | Contrata o plano, agenda atendimentos, usa a carteirinha, avalia unidades |
| Empresa | Responsável de RH de uma empresa cliente | Contrata o plano corporativo e gerencia colaboradores |
| Unidade parceira | Recepção de hospital, clínica ou laboratório credenciado | Atende os beneficiários, valida a carteirinha e registra atendimentos |
| Administrador | Equipe Fevira | Gerencia a rede, os planos e os usuários, acompanha indicadores e relatórios |

## 3. Acesso e autenticação

### Criar conta

1. Na página inicial, clique em **Criar conta**.
2. Escolha **Para mim** (pessoa física) ou **Para minha empresa**.
3. Preencha os dados. CPF e CNPJ são conferidos automaticamente.
4. Crie uma senha com no mínimo 8 caracteres, contendo letras e números, e confirme.
5. Marque o aceite dos termos e da política de privacidade (LGPD) e clique em **Criar conta**.

Se algum campo estiver incorreto, ele fica destacado em vermelho com a explicação logo abaixo.

![Validações do cadastro](evidencias/s04-validacoes-cadastro.png)

### Entrar

Informe o e-mail e a senha e clique em **Entrar**. Depois de 5 tentativas com senha errada, o acesso fica bloqueado
por 5 minutos. Por segurança, a sessão expira em 8 horas. Colaboradores cadastrados pela empresa recebem uma senha
provisória e devem criar uma senha pessoal em **Meu perfil > Senha** no primeiro acesso.

![Tela de login](evidencias/s03-login.png)

## 4. Beneficiário

### 4.1 Início

Mostra a situação do plano, os próximos agendamentos, o uso das cotas do mês, a economia estimada em relação ao
atendimento particular e um gráfico dos atendimentos por mês. Avisos de fatura em aberto aparecem no topo.

![Início do beneficiário](evidencias/s07-dashboard-beneficiario.png)

### 4.2 Perfil de saúde e recomendações (IA)

Em **Meu perfil > Perfil de saúde**, informe com que frequência usa serviços de saúde, condições crônicas,
especialidades de interesse, orçamento e se prefere hospitais. As informações são opcionais e usadas somente
para personalizar as recomendações.

Em **Recomendações**, a IA mostra:
- o plano ideal, com uma nota de aderência de 0 a 100, a economia estimada e os motivos;
- as unidades mais indicadas para você, sempre entre as cobertas pelo seu plano.

![Perfil de saúde](evidencias/s06-perfil-saude.png)
![Recomendação de plano](evidencias/s06-ia-recomendacoes.png)

### 4.3 Escolher, mudar ou cancelar o plano

Em **Meu plano**:
- **Assinar:** escolha o plano e você será levado ao pagamento. O plano é ativado assim que o pagamento é confirmado.
- **Upgrade:** é liberado na hora, depois que você paga a diferença proporcional aos dias que faltam no período.
- **Downgrade:** vale a partir da próxima renovação. Até lá, você pode desfazer escolhendo o plano atual.
- **Cancelar:** o acesso continua até o fim do período já pago, e você pode desfazer o cancelamento até essa data.

As barras mostram quantas consultas e exames você já usou no mês. As cotas renovam no dia 1º de cada mês.

### 4.4 Pagamento

- **Cartão de crédito:** preencha os dados do cartão. Marque "usar nas próximas mensalidades" para renovar
  automaticamente. Guardamos apenas a bandeira e os 4 últimos dígitos.
- **PIX:** clique em **Gerar código PIX**, copie o código e pague no app do banco. A confirmação ativa o plano.

No ambiente de demonstração não há cobrança real: o cartão `4111 1111 1111 1111` é aprovado, o
`4000 0000 0000 0002` é recusado, e o PIX é confirmado pelo botão **Simular confirmação do banco**.

![Pagamento recusado com mensagem](evidencias/s04-pagamento-recusado.png)

Em **Faturas** ficam todas as cobranças, com filtros por situação, tipo e período. Uma fatura vencida há mais de
5 dias suspende o plano até ser paga.

### 4.5 Carteirinha digital

Apresente a carteirinha na recepção da unidade. O QR Code é renovado sozinho a cada 10 minutos, para que capturas
de tela antigas não funcionem. Sem internet, informe o número da carteirinha e apresente um documento com foto.

![Carteirinha digital](evidencias/s04-carteirinha-qr.png)

### 4.6 Rede credenciada e agendamento

1. Em **Rede credenciada**, busque por nome, bairro ou cidade e filtre por especialidade, tipo e distância.
   Clique em **Usar minha localização** para ver as unidades mais próximas e o mapa.
2. A cor de cada unidade indica o plano necessário: verde para Básico, azul para Intermediário e roxo para Premium.
   Unidades fora do seu plano aparecem esmaecidas.
3. Abra a unidade, escolha a especialidade ou o exame, o dia e um horário com vaga e clique em
   **Confirmar agendamento**.

Regras: agende com pelo menos 1 hora e no máximo 60 dias de antecedência, em horários cheios, dentro do
funcionamento da unidade e dentro das cotas do seu plano.

![Busca na rede](evidencias/s05-rede-filtro-especialidade.png)
![Agendamento](evidencias/s05-agendamento.png)

### 4.7 Meus agendamentos e avaliações

Em **Agendamentos**, veja os próximos atendimentos e os anteriores. É possível **cancelar** até 2 horas antes, e a
cota é devolvida. Depois de um atendimento realizado, use **Avaliar** para dar uma nota de 1 a 5 e deixar um
comentário. As avaliações aparecem para outros beneficiários e melhoram as recomendações.

![Meus agendamentos](evidencias/s05-meus-agendamentos.png)

### 4.8 Histórico de uso

Lista as consultas, os exames e os atendimentos de pronto-socorro registrados pelas unidades, com filtro por tipo e
período.

### 4.9 Assistente virtual

Faça perguntas em linguagem natural, por exemplo: "qual é o meu plano?", "quantas consultas ainda posso fazer?",
"tem dermatologista perto de mim?" ou "como pago com PIX?". O assistente responde com os seus dados e oferece
atalhos para as telas. Quando não entende a pergunta, sugere reformular ou abrir um chamado.

![Assistente virtual](evidencias/s06-assistente-virtual.png)

### 4.10 Suporte e notificações

- **Suporte:** abra um chamado com assunto, categoria e mensagem e acompanhe a conversa com a equipe.
- **Notificações:** confirmações, lembretes de consulta (24 horas antes), avisos de fatura e novidades da rede. O
  número de notificações não lidas aparece no menu.

### 4.11 Meu perfil e privacidade (LGPD)

Em **Meu perfil** você atualiza seus dados, o perfil de saúde e a senha. Na aba **Privacidade (LGPD)** é possível
**baixar todos os seus dados** (arquivo JSON) ou **excluir a conta**. Na exclusão, o plano e os agendamentos futuros
são cancelados e os dados pessoais são anonimizados.

## 5. Empresa

- **Início:** colaboradores ativos, custo mensal estimado com desconto, atendimentos no mês e gráficos de
  utilização e custo.
- **Plano corporativo:** escolha o plano oferecido aos colaboradores. Uma troca vale na próxima renovação de cada um.
- **Colaboradores:**
  1. Clique em **Adicionar colaborador** e informe nome, e-mail, CPF e data de nascimento.
  2. Anote a senha provisória exibida. Ela aparece uma única vez.
  3. Clique em **Gerar fatura de adesão** e pague por cartão ou PIX. Os planos são ativados na confirmação.

  **Desvincular** encerra o benefício na hora.
- **Desconto por volume:** 10% a partir de 10 colaboradores e 15% a partir de 50.
- **Privacidade:** a empresa vê apenas a quantidade de atendimentos de cada colaborador, nunca especialidades ou
  unidades.

![Colaborador cadastrado](evidencias/s08-colaborador-cadastrado.png)
![Painel da empresa](evidencias/s07-dashboard-empresa.png)

## 6. Unidade parceira

- **Início:** agenda do dia, atendimentos do mês, nota média, taxa de faltas e gráfico dos últimos 14 dias.
- **Agenda:** escolha o dia e marque **Compareceu** ou **Faltou** a partir do horário agendado. **Cancelar** avisa o
  beneficiário.
- **Check-in:**
  1. Digite o número da carteirinha ou cole o código lido do QR Code e clique em **Validar carteirinha**.
  2. O sistema informa se a carteirinha é válida e se cobre a sua unidade.
  3. Escolha o tipo de atendimento e clique em **Registrar atendimento**. Consultas e exames exigem agendamento no
     dia; pronto-socorro não exige.
- **Avaliações:** notas e comentários dos beneficiários, com filtro por nota.

![Check-in pela carteirinha](evidencias/s05-checkin-carteirinha.png)

## 7. Administrador

- **Dashboard:** beneficiários ativos, receita recorrente, recebimentos, agendamentos, nota da rede,
  inadimplência, chamados abertos e uso do assistente de IA, com gráficos de 3, 6 ou 12 meses.
- **Rede credenciada:** cadastre, edite ou descredencie unidades (nível, serviços, horários, vagas por horário,
  localização). Unidades com histórico são desativadas, não apagadas.
- **Planos:** preço, limites mensais, coberturas, destaque e disponibilidade.
- **Usuários:** pesquisa por nome, e-mail, perfil e situação; criação de acessos para administradores e unidades
  parceiras; desativação e reativação.
- **Empresas:** clientes corporativos, colaboradores e valores.
- **Relatórios:** receita, inadimplência, assinaturas, utilização, agendamentos e satisfação, com filtros e
  exportação em CSV, Excel e PDF.
- **Logs de auditoria:** quem fez o quê e quando, com pesquisa e filtros.
- **Chamados:** responda e encerre chamados de suporte.
- **Comunicados:** envie novidades da rede para todos os usuários ou para um perfil.
- **Executar rotinas agora:** processa na hora as renovações, as suspensões por atraso e os lembretes. Elas também
  rodam automaticamente a cada 10 minutos.

![Dashboard administrativo](evidencias/s07-dashboard-admin.png)
![Relatórios](evidencias/s07-relatorio-receita.png)

## 8. Mensagens e situações comuns

| Situação | Mensagem | O que fazer |
|---|---|---|
| Campo obrigatório vazio ou inválido | Campo destacado com a explicação | Corrigir o campo indicado |
| CPF ou e-mail já cadastrado | "Já existe uma conta com este CPF/e-mail." | Entrar com a conta existente |
| Agendar sem plano ativo | "Você precisa de um plano ativo para agendar..." | Contratar ou pagar a fatura |
| Unidade fora do plano | "O plano X não cobre esta unidade..." | Escolher outra unidade ou fazer upgrade |
| Cota do mês esgotada | "Você atingiu o limite de N consultas..." | Aguardar o próximo mês ou fazer upgrade |
| Horário lotado | "Não há mais vagas neste horário." | Escolher outro horário |
| Cancelar em cima da hora | "O cancelamento deve ser feito com pelo menos 2 horas de antecedência." | Comparecer ou avisar a unidade |
| Cartão recusado | "Pagamento recusado: ..." | Usar outro cartão ou PIX |
| Plano suspenso | "Sua assinatura está suspensa por falta de pagamento." | Pagar a fatura vencida |
| Página sem permissão | "Acesso não permitido" | Usar uma conta com o perfil adequado |
| Sessão expirada | "Sua sessão expirou. Entre novamente." | Fazer login de novo |

## 9. Instalar no celular ou no computador

- **Aplicativo Android (APK):** baixe o arquivo `Fevira.apk` (link no README do projeto), toque nele e permita a
  instalação. Na primeira abertura, informe o endereço do site do Fevira (por exemplo, `fevira.onrender.com`) ou do
  computador onde ele está em execução (por exemplo, `192.168.0.10`, com o celular na mesma rede Wi-Fi) e toque em
  **Conectar**. Para trocar o
  endereço depois, use o link **Alterar** na tela de login. Relatórios e dados exportados abrem o menu do Android para
  você escolher onde salvar ou com qual aplicativo abrir.
- **Android ou computador (Chrome/Edge):** menu do navegador > **Instalar aplicativo**.
- **iPhone (Safari):** botão Compartilhar > **Adicionar à Tela de Início**.

No celular, o menu principal fica na barra inferior, e o botão **Mais** abre as demais opções.

![Fevira no celular](evidencias/s06-mobile-inicio.png)

Se o aplicativo mostrar "Não foi possível conectar ao servidor do Fevira", confira se o computador está ligado, se o
servidor foi iniciado com `--host 0.0.0.0` e se o celular está na mesma rede Wi-Fi.

## 10. Emergências

O Fevira não substitui o atendimento de emergência. Em caso de risco de vida, ligue **192 (SAMU)**.
