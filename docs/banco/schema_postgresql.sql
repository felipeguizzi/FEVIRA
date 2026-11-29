-- Fevira - modelo relacional (postgresql)
-- Gerado automaticamente a partir de backend/app/models.py

CREATE TABLE planos (
	id SERIAL NOT NULL, 
	nome VARCHAR(60) NOT NULL, 
	slug VARCHAR(60) NOT NULL, 
	nivel INTEGER NOT NULL, 
	descricao TEXT NOT NULL, 
	preco_mensal NUMERIC(10, 2) NOT NULL, 
	limite_consultas_mes INTEGER, 
	limite_exames_mes INTEGER, 
	inclui_pronto_socorro BOOLEAN NOT NULL, 
	inclui_internacao BOOLEAN NOT NULL, 
	inclui_telemedicina BOOLEAN NOT NULL, 
	destaque BOOLEAN NOT NULL, 
	ativo BOOLEAN NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_plano_nivel CHECK (nivel BETWEEN 1 AND 3), 
	CONSTRAINT ck_plano_preco CHECK (preco_mensal > 0), 
	UNIQUE (nome), 
	UNIQUE (slug)
);


CREATE TABLE servicos (
	id SERIAL NOT NULL, 
	nome VARCHAR(80) NOT NULL, 
	categoria VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nome)
);


CREATE TABLE unidades (
	id SERIAL NOT NULL, 
	nome VARCHAR(120) NOT NULL, 
	tipo VARCHAR(30) NOT NULL, 
	cnpj VARCHAR(14) NOT NULL, 
	nivel_rede INTEGER NOT NULL, 
	descricao TEXT NOT NULL, 
	endereco VARCHAR(160) NOT NULL, 
	bairro VARCHAR(80) NOT NULL, 
	cidade VARCHAR(80) NOT NULL, 
	uf VARCHAR(2) NOT NULL, 
	cep VARCHAR(8) NOT NULL, 
	latitude FLOAT NOT NULL, 
	longitude FLOAT NOT NULL, 
	telefone VARCHAR(20) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	hora_abertura INTEGER NOT NULL, 
	hora_fechamento INTEGER NOT NULL, 
	capacidade_por_horario INTEGER NOT NULL, 
	pronto_socorro_24h BOOLEAN NOT NULL, 
	ativo BOOLEAN NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	atualizado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_unidade_nivel CHECK (nivel_rede BETWEEN 1 AND 3), 
	CONSTRAINT ck_unidade_capacidade CHECK (capacidade_por_horario > 0), 
	UNIQUE (cnpj)
);

CREATE INDEX ix_unidades_cidade ON unidades (cidade);
CREATE INDEX ix_unidades_nome ON unidades (nome);
CREATE INDEX ix_unidades_tipo ON unidades (tipo);

CREATE TABLE empresas (
	id SERIAL NOT NULL, 
	razao_social VARCHAR(150) NOT NULL, 
	nome_fantasia VARCHAR(120) NOT NULL, 
	cnpj VARCHAR(14) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	telefone VARCHAR(20), 
	plano_id INTEGER, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(plano_id) REFERENCES planos (id)
);

CREATE UNIQUE INDEX ix_empresas_cnpj ON empresas (cnpj);

CREATE TABLE unidade_servico (
	unidade_id INTEGER NOT NULL, 
	servico_id INTEGER NOT NULL, 
	PRIMARY KEY (unidade_id, servico_id), 
	FOREIGN KEY(unidade_id) REFERENCES unidades (id) ON DELETE CASCADE, 
	FOREIGN KEY(servico_id) REFERENCES servicos (id) ON DELETE CASCADE
);


CREATE TABLE usuarios (
	id SERIAL NOT NULL, 
	nome VARCHAR(120) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	senha_hash VARCHAR(100) NOT NULL, 
	perfil VARCHAR(30) NOT NULL, 
	cpf_criptografado TEXT, 
	cpf_hash VARCHAR(64), 
	telefone VARCHAR(20), 
	data_nascimento DATE, 
	cidade VARCHAR(80), 
	uf VARCHAR(2), 
	latitude FLOAT, 
	longitude FLOAT, 
	ativo BOOLEAN NOT NULL, 
	deve_trocar_senha BOOLEAN NOT NULL, 
	consentimento_lgpd_em TIMESTAMP WITHOUT TIME ZONE, 
	empresa_id INTEGER, 
	unidade_id INTEGER, 
	ultimo_login_em TIMESTAMP WITHOUT TIME ZONE, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	atualizado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (cpf_hash), 
	FOREIGN KEY(empresa_id) REFERENCES empresas (id) ON DELETE SET NULL, 
	FOREIGN KEY(unidade_id) REFERENCES unidades (id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX ix_usuarios_email ON usuarios (email);
CREATE INDEX ix_usuarios_empresa_id ON usuarios (empresa_id);
CREATE INDEX ix_usuarios_perfil ON usuarios (perfil);

CREATE TABLE agendamentos (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	unidade_id INTEGER NOT NULL, 
	servico_id INTEGER NOT NULL, 
	data_hora TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	observacoes TEXT NOT NULL, 
	lembrete_enviado BOOLEAN NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	cancelado_em TIMESTAMP WITHOUT TIME ZONE, 
	concluido_em TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	FOREIGN KEY(unidade_id) REFERENCES unidades (id), 
	FOREIGN KEY(servico_id) REFERENCES servicos (id)
);

CREATE INDEX ix_agendamento_unidade_data ON agendamentos (unidade_id, data_hora);
CREATE INDEX ix_agendamentos_data_hora ON agendamentos (data_hora);
CREATE INDEX ix_agendamentos_status ON agendamentos (status);
CREATE INDEX ix_agendamentos_usuario_id ON agendamentos (usuario_id);

CREATE TABLE assinaturas (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	plano_id INTEGER NOT NULL, 
	empresa_id INTEGER, 
	status VARCHAR(30) NOT NULL, 
	inicio_em TIMESTAMP WITHOUT TIME ZONE, 
	fim_periodo_em TIMESTAMP WITHOUT TIME ZONE, 
	proximo_plano_id INTEGER, 
	cancelar_no_fim BOOLEAN NOT NULL, 
	cancelada_em TIMESTAMP WITHOUT TIME ZONE, 
	suspensa_em TIMESTAMP WITHOUT TIME ZONE, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	FOREIGN KEY(plano_id) REFERENCES planos (id), 
	FOREIGN KEY(empresa_id) REFERENCES empresas (id) ON DELETE SET NULL, 
	FOREIGN KEY(proximo_plano_id) REFERENCES planos (id)
);

CREATE INDEX ix_assinaturas_empresa_id ON assinaturas (empresa_id);
CREATE INDEX ix_assinaturas_status ON assinaturas (status);
CREATE INDEX ix_assinaturas_usuario_id ON assinaturas (usuario_id);

CREATE TABLE carteirinhas (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	numero VARCHAR(20) NOT NULL, 
	emitida_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (usuario_id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	UNIQUE (numero)
);


CREATE TABLE faturas (
	id SERIAL NOT NULL, 
	usuario_id INTEGER, 
	empresa_id INTEGER, 
	tipo VARCHAR(30) NOT NULL, 
	descricao VARCHAR(200) NOT NULL, 
	competencia VARCHAR(7) NOT NULL, 
	valor NUMERIC(10, 2) NOT NULL, 
	vencimento DATE NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	paga_em TIMESTAMP WITHOUT TIME ZONE, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_fatura_valor CHECK (valor >= 0), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE SET NULL, 
	FOREIGN KEY(empresa_id) REFERENCES empresas (id) ON DELETE SET NULL
);

CREATE INDEX ix_faturas_competencia ON faturas (competencia);
CREATE INDEX ix_faturas_empresa_id ON faturas (empresa_id);
CREATE INDEX ix_faturas_status ON faturas (status);
CREATE INDEX ix_faturas_usuario_id ON faturas (usuario_id);

CREATE TABLE interacoes_assistente (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	pergunta TEXT NOT NULL, 
	resposta TEXT NOT NULL, 
	intencao VARCHAR(40) NOT NULL, 
	confianca FLOAT NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE
);

CREATE INDEX ix_interacoes_assistente_usuario_id ON interacoes_assistente (usuario_id);

CREATE TABLE logs_auditoria (
	id SERIAL NOT NULL, 
	usuario_id INTEGER, 
	acao VARCHAR(60) NOT NULL, 
	entidade VARCHAR(40), 
	entidade_id INTEGER, 
	detalhes TEXT NOT NULL, 
	ip VARCHAR(45), 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE SET NULL
);

CREATE INDEX ix_logs_auditoria_acao ON logs_auditoria (acao);
CREATE INDEX ix_logs_auditoria_criado_em ON logs_auditoria (criado_em);
CREATE INDEX ix_logs_auditoria_entidade ON logs_auditoria (entidade);
CREATE INDEX ix_logs_auditoria_usuario_id ON logs_auditoria (usuario_id);

CREATE TABLE metodos_pagamento (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	token_gateway VARCHAR(80) NOT NULL, 
	bandeira VARCHAR(20) NOT NULL, 
	final_cartao VARCHAR(4) NOT NULL, 
	validade VARCHAR(7) NOT NULL, 
	padrao BOOLEAN NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	UNIQUE (token_gateway)
);

CREATE INDEX ix_metodos_pagamento_usuario_id ON metodos_pagamento (usuario_id);

CREATE TABLE notificacoes (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	tipo VARCHAR(30) NOT NULL, 
	titulo VARCHAR(120) NOT NULL, 
	mensagem TEXT NOT NULL, 
	link VARCHAR(120), 
	lida BOOLEAN NOT NULL, 
	chave VARCHAR(120), 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	UNIQUE (chave)
);

CREATE INDEX ix_notificacoes_criado_em ON notificacoes (criado_em);
CREATE INDEX ix_notificacoes_lida ON notificacoes (lida);
CREATE INDEX ix_notificacoes_usuario_id ON notificacoes (usuario_id);

CREATE TABLE perfis_saude (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	frequencia_uso VARCHAR(30) NOT NULL, 
	condicoes_cronicas TEXT NOT NULL, 
	especialidades_interesse TEXT NOT NULL, 
	orcamento_mensal NUMERIC(10, 2), 
	prefere_hospitais BOOLEAN NOT NULL, 
	atualizado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (usuario_id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE
);


CREATE TABLE tickets (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	assunto VARCHAR(120) NOT NULL, 
	categoria VARCHAR(40) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	atualizado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE
);

CREATE INDEX ix_tickets_status ON tickets (status);
CREATE INDEX ix_tickets_usuario_id ON tickets (usuario_id);

CREATE TABLE avaliacoes (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	unidade_id INTEGER NOT NULL, 
	agendamento_id INTEGER NOT NULL, 
	nota INTEGER NOT NULL, 
	comentario TEXT NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_avaliacao_nota CHECK (nota BETWEEN 1 AND 5), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	FOREIGN KEY(unidade_id) REFERENCES unidades (id), 
	UNIQUE (agendamento_id), 
	FOREIGN KEY(agendamento_id) REFERENCES agendamentos (id) ON DELETE CASCADE
);

CREATE INDEX ix_avaliacoes_unidade_id ON avaliacoes (unidade_id);
CREATE INDEX ix_avaliacoes_usuario_id ON avaliacoes (usuario_id);

CREATE TABLE itens_fatura (
	id SERIAL NOT NULL, 
	fatura_id INTEGER NOT NULL, 
	assinatura_id INTEGER NOT NULL, 
	plano_id INTEGER NOT NULL, 
	descricao VARCHAR(200) NOT NULL, 
	valor NUMERIC(10, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_item_valor CHECK (valor >= 0), 
	FOREIGN KEY(fatura_id) REFERENCES faturas (id) ON DELETE CASCADE, 
	FOREIGN KEY(assinatura_id) REFERENCES assinaturas (id) ON DELETE CASCADE, 
	FOREIGN KEY(plano_id) REFERENCES planos (id)
);

CREATE INDEX ix_itens_fatura_assinatura_id ON itens_fatura (assinatura_id);
CREATE INDEX ix_itens_fatura_fatura_id ON itens_fatura (fatura_id);

CREATE TABLE mensagens_ticket (
	id SERIAL NOT NULL, 
	ticket_id INTEGER NOT NULL, 
	autor_id INTEGER NOT NULL, 
	texto TEXT NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(ticket_id) REFERENCES tickets (id) ON DELETE CASCADE, 
	FOREIGN KEY(autor_id) REFERENCES usuarios (id) ON DELETE CASCADE
);

CREATE INDEX ix_mensagens_ticket_ticket_id ON mensagens_ticket (ticket_id);

CREATE TABLE pagamentos (
	id SERIAL NOT NULL, 
	fatura_id INTEGER NOT NULL, 
	metodo VARCHAR(30) NOT NULL, 
	valor NUMERIC(10, 2) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	transacao_id VARCHAR(60) NOT NULL, 
	final_cartao VARCHAR(4), 
	bandeira VARCHAR(20), 
	pix_copia_cola TEXT, 
	motivo_recusa VARCHAR(120), 
	recorrente BOOLEAN NOT NULL, 
	criado_em TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	confirmado_em TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(fatura_id) REFERENCES faturas (id) ON DELETE CASCADE, 
	UNIQUE (transacao_id)
);

CREATE INDEX ix_pagamentos_fatura_id ON pagamentos (fatura_id);

CREATE TABLE utilizacoes (
	id SERIAL NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	unidade_id INTEGER NOT NULL, 
	agendamento_id INTEGER, 
	tipo VARCHAR(30) NOT NULL, 
	descricao VARCHAR(160) NOT NULL, 
	data TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	registrado_por_id INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE, 
	FOREIGN KEY(unidade_id) REFERENCES unidades (id), 
	UNIQUE (agendamento_id), 
	FOREIGN KEY(agendamento_id) REFERENCES agendamentos (id) ON DELETE SET NULL, 
	FOREIGN KEY(registrado_por_id) REFERENCES usuarios (id) ON DELETE SET NULL
);

CREATE INDEX ix_utilizacoes_data ON utilizacoes (data);
CREATE INDEX ix_utilizacoes_unidade_id ON utilizacoes (unidade_id);
CREATE INDEX ix_utilizacoes_usuario_id ON utilizacoes (usuario_id);
