"""Modelo de dados do Fevira (mapeamento objeto-relacional)."""
from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.utils import agora
from .db import Base


def _enum(cls: type[enum.Enum], length: int = 30) -> Enum:
    return Enum(cls, native_enum=False, length=length, validate_strings=True,
                values_callable=lambda e: [m.value for m in e])


# ============================================================ enumerações
class Perfil(str, enum.Enum):
    ADMIN = "ADMIN"
    MEMBRO = "MEMBRO"
    EMPRESA = "EMPRESA"
    PARCEIRO = "PARCEIRO"


class TipoUnidade(str, enum.Enum):
    HOSPITAL = "HOSPITAL"
    CLINICA = "CLINICA"
    LABORATORIO = "LABORATORIO"


class CategoriaServico(str, enum.Enum):
    CONSULTA = "CONSULTA"
    EXAME = "EXAME"


class StatusAssinatura(str, enum.Enum):
    PENDENTE_PAGAMENTO = "PENDENTE_PAGAMENTO"
    ATIVA = "ATIVA"
    SUSPENSA = "SUSPENSA"
    CANCELADA = "CANCELADA"


class TipoFatura(str, enum.Enum):
    MENSALIDADE = "MENSALIDADE"
    UPGRADE = "UPGRADE"
    CORPORATIVA = "CORPORATIVA"


class StatusFatura(str, enum.Enum):
    PENDENTE = "PENDENTE"
    PAGA = "PAGA"
    VENCIDA = "VENCIDA"
    CANCELADA = "CANCELADA"


class MetodoPagamentoTipo(str, enum.Enum):
    CARTAO = "CARTAO"
    PIX = "PIX"


class StatusPagamento(str, enum.Enum):
    PENDENTE = "PENDENTE"
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"


class StatusAgendamento(str, enum.Enum):
    AGENDADO = "AGENDADO"
    REALIZADO = "REALIZADO"
    CANCELADO = "CANCELADO"
    FALTOU = "FALTOU"


class TipoUtilizacao(str, enum.Enum):
    CONSULTA = "CONSULTA"
    EXAME = "EXAME"
    PRONTO_SOCORRO = "PRONTO_SOCORRO"


class TipoNotificacao(str, enum.Enum):
    AGENDAMENTO = "AGENDAMENTO"
    FATURA = "FATURA"
    PLANO = "PLANO"
    REDE = "REDE"
    SUPORTE = "SUPORTE"
    SISTEMA = "SISTEMA"


class StatusTicket(str, enum.Enum):
    ABERTO = "ABERTO"
    EM_ATENDIMENTO = "EM_ATENDIMENTO"
    RESOLVIDO = "RESOLVIDO"


class FrequenciaUso(str, enum.Enum):
    BAIXA = "BAIXA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"


# ============================================================ associação N:N
unidade_servico = Table(
    "unidade_servico",
    Base.metadata,
    Column("unidade_id", ForeignKey("unidades.id", ondelete="CASCADE"), primary_key=True),
    Column("servico_id", ForeignKey("servicos.id", ondelete="CASCADE"), primary_key=True),
)


# ============================================================ entidades
class Empresa(Base):
    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(150))
    nome_fantasia: Mapped[str] = mapped_column(String(120))
    cnpj: Mapped[str] = mapped_column(String(14), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(150))
    telefone: Mapped[str | None] = mapped_column(String(20))
    plano_id: Mapped[int | None] = mapped_column(ForeignKey("planos.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)

    plano: Mapped[Plano | None] = relationship()
    usuarios: Mapped[list[Usuario]] = relationship(back_populates="empresa", foreign_keys="Usuario.empresa_id")


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(100))
    perfil: Mapped[Perfil] = mapped_column(_enum(Perfil), index=True)
    cpf_criptografado: Mapped[str | None] = mapped_column(Text)
    cpf_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    telefone: Mapped[str | None] = mapped_column(String(20))
    data_nascimento: Mapped[date | None] = mapped_column(Date)
    cidade: Mapped[str | None] = mapped_column(String(80))
    uf: Mapped[str | None] = mapped_column(String(2))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    deve_trocar_senha: Mapped[bool] = mapped_column(Boolean, default=False)
    consentimento_lgpd_em: Mapped[datetime | None] = mapped_column(DateTime)
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id", ondelete="SET NULL"), index=True)
    unidade_id: Mapped[int | None] = mapped_column(ForeignKey("unidades.id", ondelete="SET NULL"))
    ultimo_login_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, onupdate=agora)

    empresa: Mapped[Empresa | None] = relationship(back_populates="usuarios", foreign_keys=[empresa_id])
    unidade: Mapped[Unidade | None] = relationship(foreign_keys=[unidade_id])
    perfil_saude: Mapped[PerfilSaude | None] = relationship(
        back_populates="usuario", uselist=False, cascade="all, delete-orphan"
    )
    assinaturas: Mapped[list[Assinatura]] = relationship(
        back_populates="usuario", foreign_keys="Assinatura.usuario_id"
    )
    carteirinha: Mapped[Carteirinha | None] = relationship(back_populates="usuario", uselist=False)


class PerfilSaude(Base):
    """Informações opcionais usadas pela IA para personalizar recomendações."""

    __tablename__ = "perfis_saude"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True)
    frequencia_uso: Mapped[FrequenciaUso] = mapped_column(_enum(FrequenciaUso), default=FrequenciaUso.MEDIA)
    condicoes_cronicas: Mapped[str] = mapped_column(Text, default="")  # lista separada por vírgula
    especialidades_interesse: Mapped[str] = mapped_column(Text, default="")
    orcamento_mensal: Mapped[float | None] = mapped_column(Numeric(10, 2, asdecimal=False))
    prefere_hospitais: Mapped[bool] = mapped_column(Boolean, default=False)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, onupdate=agora)

    usuario: Mapped[Usuario] = relationship(back_populates="perfil_saude")


class Plano(Base):
    __tablename__ = "planos"
    __table_args__ = (
        CheckConstraint("nivel BETWEEN 1 AND 3", name="ck_plano_nivel"),
        CheckConstraint("preco_mensal > 0", name="ck_plano_preco"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(60), unique=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    nivel: Mapped[int] = mapped_column(Integer)
    descricao: Mapped[str] = mapped_column(Text)
    preco_mensal: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    limite_consultas_mes: Mapped[int | None] = mapped_column(Integer)  # None = ilimitado
    limite_exames_mes: Mapped[int | None] = mapped_column(Integer)
    inclui_pronto_socorro: Mapped[bool] = mapped_column(Boolean, default=False)
    inclui_internacao: Mapped[bool] = mapped_column(Boolean, default=False)
    inclui_telemedicina: Mapped[bool] = mapped_column(Boolean, default=False)
    destaque: Mapped[bool] = mapped_column(Boolean, default=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class Servico(Base):
    __tablename__ = "servicos"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    categoria: Mapped[CategoriaServico] = mapped_column(_enum(CategoriaServico))


class Unidade(Base):
    """Hospital, clínica ou laboratório credenciado."""

    __tablename__ = "unidades"
    __table_args__ = (
        CheckConstraint("nivel_rede BETWEEN 1 AND 3", name="ck_unidade_nivel"),
        CheckConstraint("capacidade_por_horario > 0", name="ck_unidade_capacidade"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), index=True)
    tipo: Mapped[TipoUnidade] = mapped_column(_enum(TipoUnidade), index=True)
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    nivel_rede: Mapped[int] = mapped_column(Integer)
    descricao: Mapped[str] = mapped_column(Text, default="")
    endereco: Mapped[str] = mapped_column(String(160))
    bairro: Mapped[str] = mapped_column(String(80))
    cidade: Mapped[str] = mapped_column(String(80), index=True)
    uf: Mapped[str] = mapped_column(String(2))
    cep: Mapped[str] = mapped_column(String(8))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    telefone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str] = mapped_column(String(150))
    hora_abertura: Mapped[int] = mapped_column(Integer, default=7)
    hora_fechamento: Mapped[int] = mapped_column(Integer, default=19)
    capacidade_por_horario: Mapped[int] = mapped_column(Integer, default=3)
    pronto_socorro_24h: Mapped[bool] = mapped_column(Boolean, default=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, onupdate=agora)

    servicos: Mapped[list[Servico]] = relationship(secondary=unidade_servico, order_by="Servico.nome")
    avaliacoes: Mapped[list[Avaliacao]] = relationship(back_populates="unidade")


class Assinatura(Base):
    __tablename__ = "assinaturas"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("planos.id"))
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id", ondelete="SET NULL"), index=True)
    status: Mapped[StatusAssinatura] = mapped_column(_enum(StatusAssinatura), index=True)
    inicio_em: Mapped[datetime | None] = mapped_column(DateTime)
    fim_periodo_em: Mapped[datetime | None] = mapped_column(DateTime)
    proximo_plano_id: Mapped[int | None] = mapped_column(ForeignKey("planos.id"))
    cancelar_no_fim: Mapped[bool] = mapped_column(Boolean, default=False)
    cancelada_em: Mapped[datetime | None] = mapped_column(DateTime)
    suspensa_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)

    usuario: Mapped[Usuario] = relationship(back_populates="assinaturas", foreign_keys=[usuario_id])
    plano: Mapped[Plano] = relationship(foreign_keys=[plano_id])
    proximo_plano: Mapped[Plano | None] = relationship(foreign_keys=[proximo_plano_id])
    empresa: Mapped[Empresa | None] = relationship()


class MetodoPagamento(Base):
    """Cartão tokenizado no gateway para cobrança recorrente (nunca armazena o número completo)."""

    __tablename__ = "metodos_pagamento"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    token_gateway: Mapped[str] = mapped_column(String(80), unique=True)
    bandeira: Mapped[str] = mapped_column(String(20))
    final_cartao: Mapped[str] = mapped_column(String(4))
    validade: Mapped[str] = mapped_column(String(7))  # MM/AAAA
    padrao: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class Fatura(Base):
    __tablename__ = "faturas"
    __table_args__ = (CheckConstraint("valor >= 0", name="ck_fatura_valor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), index=True)
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id", ondelete="SET NULL"), index=True)
    tipo: Mapped[TipoFatura] = mapped_column(_enum(TipoFatura))
    descricao: Mapped[str] = mapped_column(String(200))
    competencia: Mapped[str] = mapped_column(String(7), index=True)  # AAAA-MM
    valor: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    vencimento: Mapped[date] = mapped_column(Date)
    status: Mapped[StatusFatura] = mapped_column(_enum(StatusFatura), index=True)
    paga_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)

    usuario: Mapped[Usuario | None] = relationship(foreign_keys=[usuario_id])
    empresa: Mapped[Empresa | None] = relationship()
    itens: Mapped[list[ItemFatura]] = relationship(
        back_populates="fatura", order_by="ItemFatura.id", cascade="all, delete-orphan"
    )
    pagamentos: Mapped[list[Pagamento]] = relationship(back_populates="fatura", order_by="Pagamento.id")


class ItemFatura(Base):
    """Cada assinatura cobrada em uma fatura (1 item na individual, N itens na corporativa)."""

    __tablename__ = "itens_fatura"
    __table_args__ = (CheckConstraint("valor >= 0", name="ck_item_valor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    fatura_id: Mapped[int] = mapped_column(ForeignKey("faturas.id", ondelete="CASCADE"), index=True)
    assinatura_id: Mapped[int] = mapped_column(ForeignKey("assinaturas.id", ondelete="CASCADE"), index=True)
    plano_id: Mapped[int] = mapped_column(ForeignKey("planos.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    valor: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))

    fatura: Mapped[Fatura] = relationship(back_populates="itens")
    assinatura: Mapped[Assinatura] = relationship()
    plano: Mapped[Plano] = relationship()


class Pagamento(Base):
    __tablename__ = "pagamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    fatura_id: Mapped[int] = mapped_column(ForeignKey("faturas.id", ondelete="CASCADE"), index=True)
    metodo: Mapped[MetodoPagamentoTipo] = mapped_column(_enum(MetodoPagamentoTipo))
    valor: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    status: Mapped[StatusPagamento] = mapped_column(_enum(StatusPagamento))
    transacao_id: Mapped[str] = mapped_column(String(60), unique=True)
    final_cartao: Mapped[str | None] = mapped_column(String(4))
    bandeira: Mapped[str | None] = mapped_column(String(20))
    pix_copia_cola: Mapped[str | None] = mapped_column(Text)
    motivo_recusa: Mapped[str | None] = mapped_column(String(120))
    recorrente: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime)

    fatura: Mapped[Fatura] = relationship(back_populates="pagamentos")


class Carteirinha(Base):
    __tablename__ = "carteirinhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True)
    numero: Mapped[str] = mapped_column(String(20), unique=True)
    emitida_em: Mapped[datetime] = mapped_column(DateTime, default=agora)

    usuario: Mapped[Usuario] = relationship(back_populates="carteirinha")


class Agendamento(Base):
    __tablename__ = "agendamentos"
    __table_args__ = (Index("ix_agendamento_unidade_data", "unidade_id", "data_hora"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"))
    servico_id: Mapped[int] = mapped_column(ForeignKey("servicos.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    status: Mapped[StatusAgendamento] = mapped_column(_enum(StatusAgendamento), index=True)
    observacoes: Mapped[str] = mapped_column(Text, default="")
    lembrete_enviado: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    cancelado_em: Mapped[datetime | None] = mapped_column(DateTime)
    concluido_em: Mapped[datetime | None] = mapped_column(DateTime)

    usuario: Mapped[Usuario] = relationship()
    unidade: Mapped[Unidade] = relationship()
    servico: Mapped[Servico] = relationship()
    avaliacao: Mapped[Avaliacao | None] = relationship(back_populates="agendamento", uselist=False)


class Utilizacao(Base):
    """Histórico de utilização da rede credenciada."""

    __tablename__ = "utilizacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), index=True)
    agendamento_id: Mapped[int | None] = mapped_column(ForeignKey("agendamentos.id", ondelete="SET NULL"), unique=True)
    tipo: Mapped[TipoUtilizacao] = mapped_column(_enum(TipoUtilizacao))
    descricao: Mapped[str] = mapped_column(String(160))
    data: Mapped[datetime] = mapped_column(DateTime, default=agora, index=True)
    registrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    usuario: Mapped[Usuario] = relationship(foreign_keys=[usuario_id])
    unidade: Mapped[Unidade] = relationship()


class Avaliacao(Base):
    __tablename__ = "avaliacoes"
    __table_args__ = (CheckConstraint("nota BETWEEN 1 AND 5", name="ck_avaliacao_nota"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), index=True)
    agendamento_id: Mapped[int] = mapped_column(ForeignKey("agendamentos.id", ondelete="CASCADE"), unique=True)
    nota: Mapped[int] = mapped_column(Integer)
    comentario: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)

    usuario: Mapped[Usuario] = relationship()
    unidade: Mapped[Unidade] = relationship(back_populates="avaliacoes")
    agendamento: Mapped[Agendamento] = relationship(back_populates="avaliacao")


class Notificacao(Base):
    __tablename__ = "notificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[TipoNotificacao] = mapped_column(_enum(TipoNotificacao))
    titulo: Mapped[str] = mapped_column(String(120))
    mensagem: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(120))
    lida: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    chave: Mapped[str | None] = mapped_column(String(120), unique=True)  # evita duplicidade
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, index=True)


class Ticket(Base):
    """Chamado do canal de suporte."""

    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    assunto: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str] = mapped_column(String(40), default="Geral")
    status: Mapped[StatusTicket] = mapped_column(_enum(StatusTicket), index=True, default=StatusTicket.ABERTO)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, onupdate=agora)

    usuario: Mapped[Usuario] = relationship()
    mensagens: Mapped[list[MensagemTicket]] = relationship(
        back_populates="ticket", order_by="MensagemTicket.id", cascade="all, delete-orphan"
    )


class MensagemTicket(Base):
    __tablename__ = "mensagens_ticket"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), index=True)
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    texto: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)

    ticket: Mapped[Ticket] = relationship(back_populates="mensagens")
    autor: Mapped[Usuario] = relationship()


class InteracaoAssistente(Base):
    """Perguntas feitas ao assistente virtual (IA) e respostas geradas."""

    __tablename__ = "interacoes_assistente"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    pergunta: Mapped[str] = mapped_column(Text)
    resposta: Mapped[str] = mapped_column(Text)
    intencao: Mapped[str] = mapped_column(String(40))
    confianca: Mapped[float] = mapped_column(Float)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class LogAuditoria(Base):
    __tablename__ = "logs_auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), index=True)
    acao: Mapped[str] = mapped_column(String(60), index=True)
    entidade: Mapped[str | None] = mapped_column(String(40), index=True)
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    detalhes: Mapped[str] = mapped_column(Text, default="")
    ip: Mapped[str | None] = mapped_column(String(45))
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, index=True)

    usuario: Mapped[Usuario | None] = relationship()


__all__ = [
    "Agendamento", "Assinatura", "Avaliacao", "Carteirinha", "CategoriaServico", "Empresa", "Fatura",
    "FrequenciaUso", "InteracaoAssistente", "ItemFatura", "LogAuditoria", "MensagemTicket", "MetodoPagamento",
    "MetodoPagamentoTipo", "Notificacao", "Pagamento", "Perfil", "PerfilSaude", "Plano", "Servico",
    "StatusAgendamento", "StatusAssinatura", "StatusFatura", "StatusPagamento", "StatusTicket",
    "Ticket", "TipoFatura", "TipoNotificacao", "TipoUnidade", "TipoUtilizacao", "Unidade",
    "Usuario", "Utilizacao", "unidade_servico",
]
