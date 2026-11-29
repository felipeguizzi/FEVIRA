"""Schemas (entrada e saída) da API, com validações e mensagens em português."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from .core.utils import (
    cnpj_valido,
    cpf_valido,
    hoje,
    idade_em,
    senha_forte,
    somente_digitos,
)
from .models import (
    CategoriaServico,
    FrequenciaUso,
    MetodoPagamentoTipo,
    Perfil,
    StatusAgendamento,
    StatusAssinatura,
    StatusFatura,
    StatusPagamento,
    StatusTicket,
    TipoFatura,
    TipoNotificacao,
    TipoUnidade,
    TipoUtilizacao,
)

UFS = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR",
    "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
}


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Mensagem(BaseModel):
    mensagem: str


# ============================================================ validadores reutilizáveis
def _nome(v: str) -> str:
    v = " ".join(v.split())
    if len(v) < 3:
        raise ValueError("Informe o nome completo (mínimo de 3 caracteres).")
    if any(ch.isdigit() for ch in v):
        raise ValueError("O nome não pode conter números.")
    return v


def _telefone(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    d = somente_digitos(v)
    if len(d) not in (10, 11):
        raise ValueError("Telefone deve ter DDD + número (10 ou 11 dígitos).")
    return d


def _uf(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    v = v.strip().upper()
    if v not in UFS:
        raise ValueError("UF inválida.")
    return v


def _senha(v: str) -> str:
    if not senha_forte(v):
        raise ValueError("A senha deve ter no mínimo 8 caracteres, com letras e números.")
    return v


# ============================================================ autenticação
class LoginEntrada(BaseModel):
    email: EmailStr
    senha: str = Field(min_length=1, max_length=128)


class UsuarioResumo(ORM):
    id: int
    nome: str
    email: str
    perfil: Perfil
    deve_trocar_senha: bool = False
    empresa_id: int | None = None
    unidade_id: int | None = None


class TokenSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_em_minutos: int
    usuario: UsuarioResumo


class CadastroMembro(BaseModel):
    nome: str = Field(max_length=120)
    email: EmailStr
    senha: str = Field(max_length=128)
    cpf: str
    data_nascimento: date
    telefone: str | None = None
    cidade: str | None = Field(default=None, max_length=80)
    uf: str | None = None
    aceite_lgpd: bool

    _v_nome = field_validator("nome")(lambda cls, v: _nome(v))
    _v_tel = field_validator("telefone")(lambda cls, v: _telefone(v))
    _v_uf = field_validator("uf")(lambda cls, v: _uf(v))
    _v_senha = field_validator("senha")(lambda cls, v: _senha(v))

    @field_validator("cpf")
    @classmethod
    def _cpf(cls, v: str) -> str:
        if not cpf_valido(v):
            raise ValueError("CPF inválido.")
        return somente_digitos(v)

    @field_validator("data_nascimento")
    @classmethod
    def _nascimento(cls, v: date) -> date:
        if v >= hoje():
            raise ValueError("Data de nascimento deve estar no passado.")
        if idade_em(v) < 18:
            raise ValueError("O titular deve ter 18 anos ou mais.")
        if idade_em(v) > 120:
            raise ValueError("Data de nascimento inválida.")
        return v

    @field_validator("aceite_lgpd")
    @classmethod
    def _lgpd(cls, v: bool) -> bool:
        if not v:
            raise ValueError("É necessário aceitar os termos de uso e a política de privacidade (LGPD).")
        return v


class CadastroEmpresa(BaseModel):
    razao_social: str = Field(min_length=3, max_length=150)
    nome_fantasia: str = Field(min_length=2, max_length=120)
    cnpj: str
    telefone: str | None = None
    responsavel_nome: str = Field(max_length=120)
    email: EmailStr
    senha: str = Field(max_length=128)
    aceite_lgpd: bool

    _v_nome = field_validator("responsavel_nome")(lambda cls, v: _nome(v))
    _v_tel = field_validator("telefone")(lambda cls, v: _telefone(v))
    _v_senha = field_validator("senha")(lambda cls, v: _senha(v))

    @field_validator("cnpj")
    @classmethod
    def _cnpj(cls, v: str) -> str:
        if not cnpj_valido(v):
            raise ValueError("CNPJ inválido.")
        return somente_digitos(v)

    @field_validator("aceite_lgpd")
    @classmethod
    def _lgpd(cls, v: bool) -> bool:
        if not v:
            raise ValueError("É necessário aceitar os termos de uso e a política de privacidade (LGPD).")
        return v


class TrocaSenha(BaseModel):
    senha_atual: str
    nova_senha: str = Field(max_length=128)

    _v_senha = field_validator("nova_senha")(lambda cls, v: _senha(v))

    @model_validator(mode="after")
    def _diferente(self):
        if self.senha_atual == self.nova_senha:
            raise ValueError("A nova senha deve ser diferente da senha atual.")
        return self


# ============================================================ usuários
class PerfilSaudeEntrada(BaseModel):
    frequencia_uso: FrequenciaUso = FrequenciaUso.MEDIA
    condicoes_cronicas: list[str] = Field(default_factory=list, max_length=10)
    especialidades_interesse: list[str] = Field(default_factory=list, max_length=10)
    orcamento_mensal: float | None = Field(default=None, ge=0, le=10000)
    prefere_hospitais: bool = False


class PerfilSaudeSaida(BaseModel):
    frequencia_uso: FrequenciaUso
    condicoes_cronicas: list[str]
    especialidades_interesse: list[str]
    orcamento_mensal: float | None
    prefere_hospitais: bool


class UsuarioDetalhe(ORM):
    id: int
    nome: str
    email: str
    perfil: Perfil
    cpf_mascarado: str | None = None
    telefone: str | None
    data_nascimento: date | None
    cidade: str | None
    uf: str | None
    latitude: float | None
    longitude: float | None
    ativo: bool
    deve_trocar_senha: bool
    empresa_id: int | None
    empresa_nome: str | None = None
    unidade_id: int | None
    unidade_nome: str | None = None
    consentimento_lgpd_em: datetime | None
    ultimo_login_em: datetime | None
    criado_em: datetime
    perfil_saude: PerfilSaudeSaida | None = None


class AtualizarMeusDados(BaseModel):
    nome: str | None = Field(default=None, max_length=120)
    telefone: str | None = None
    cidade: str | None = Field(default=None, max_length=80)
    uf: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    _v_nome = field_validator("nome")(lambda cls, v: None if v is None else _nome(v))
    _v_tel = field_validator("telefone")(lambda cls, v: _telefone(v))
    _v_uf = field_validator("uf")(lambda cls, v: _uf(v))


class AdminCriarUsuario(BaseModel):
    nome: str = Field(max_length=120)
    email: EmailStr
    senha: str = Field(max_length=128)
    perfil: Perfil
    unidade_id: int | None = None

    _v_nome = field_validator("nome")(lambda cls, v: _nome(v))
    _v_senha = field_validator("senha")(lambda cls, v: _senha(v))

    @model_validator(mode="after")
    def _regras(self):
        if self.perfil == Perfil.PARCEIRO and not self.unidade_id:
            raise ValueError("Usuários do perfil PARCEIRO devem estar vinculados a uma unidade.")
        if self.perfil in (Perfil.MEMBRO, Perfil.EMPRESA):
            raise ValueError("Beneficiários e empresas devem usar o cadastro próprio (com CPF/CNPJ).")
        return self


class AdminAtualizarUsuario(BaseModel):
    ativo: bool | None = None
    perfil: Perfil | None = None
    unidade_id: int | None = None


class PaginaUsuarios(BaseModel):
    total: int
    itens: list[UsuarioDetalhe]


# ============================================================ planos
class PlanoBase(BaseModel):
    nome: str = Field(min_length=3, max_length=60)
    nivel: int = Field(ge=1, le=3)
    descricao: str = Field(min_length=10, max_length=1000)
    preco_mensal: float = Field(gt=0, le=10000)
    limite_consultas_mes: int | None = Field(default=None, ge=0, le=100)
    limite_exames_mes: int | None = Field(default=None, ge=0, le=100)
    inclui_pronto_socorro: bool = False
    inclui_internacao: bool = False
    inclui_telemedicina: bool = False
    destaque: bool = False
    ativo: bool = True


class PlanoEntrada(PlanoBase):
    pass


class PlanoSaida(ORM, PlanoBase):
    id: int
    slug: str
    unidades_disponiveis: int = 0


# ============================================================ rede credenciada
class ServicoSaida(ORM):
    id: int
    nome: str
    categoria: CategoriaServico


class UnidadeEntrada(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    tipo: TipoUnidade
    cnpj: str
    nivel_rede: int = Field(ge=1, le=3)
    descricao: str = Field(default="", max_length=1000)
    endereco: str = Field(min_length=5, max_length=160)
    bairro: str = Field(min_length=2, max_length=80)
    cidade: str = Field(min_length=2, max_length=80)
    uf: str
    cep: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    telefone: str
    email: EmailStr
    hora_abertura: int = Field(default=7, ge=0, le=23)
    hora_fechamento: int = Field(default=19, ge=1, le=24)
    capacidade_por_horario: int = Field(default=3, ge=1, le=50)
    pronto_socorro_24h: bool = False
    ativo: bool = True
    servico_ids: list[int] = Field(min_length=1)

    @field_validator("cnpj")
    @classmethod
    def _cnpj(cls, v: str) -> str:
        if not cnpj_valido(v):
            raise ValueError("CNPJ inválido.")
        return somente_digitos(v)

    @field_validator("cep")
    @classmethod
    def _cep(cls, v: str) -> str:
        d = somente_digitos(v)
        if len(d) != 8:
            raise ValueError("CEP deve ter 8 dígitos.")
        return d

    _v_uf = field_validator("uf")(lambda cls, v: _uf(v))

    @field_validator("telefone")
    @classmethod
    def _tel(cls, v: str) -> str:
        t = _telefone(v)
        if not t:
            raise ValueError("Telefone é obrigatório.")
        return t

    @model_validator(mode="after")
    def _horario(self):
        if self.hora_fechamento <= self.hora_abertura:
            raise ValueError("O horário de fechamento deve ser posterior ao de abertura.")
        if self.pronto_socorro_24h and self.tipo != TipoUnidade.HOSPITAL:
            raise ValueError("Somente hospitais podem ter pronto-socorro 24h.")
        return self


class UnidadeSaida(ORM):
    id: int
    nome: str
    tipo: TipoUnidade
    cnpj: str
    nivel_rede: int
    descricao: str
    endereco: str
    bairro: str
    cidade: str
    uf: str
    cep: str
    latitude: float
    longitude: float
    telefone: str
    email: str
    hora_abertura: int
    hora_fechamento: int
    capacidade_por_horario: int
    pronto_socorro_24h: bool
    ativo: bool
    servicos: list[ServicoSaida]
    nota_media: float | None = None
    total_avaliacoes: int = 0
    distancia_km: float | None = None
    plano_minimo: str | None = None
    coberta_pelo_meu_plano: bool | None = None


class PaginaUnidades(BaseModel):
    total: int
    pagina: int
    por_pagina: int
    itens: list[UnidadeSaida]


class HorarioDisponivel(BaseModel):
    data_hora: datetime
    vagas: int


# ============================================================ assinaturas e pagamentos
class AssinaturaSaida(ORM):
    id: int
    status: StatusAssinatura
    plano: PlanoSaida
    proximo_plano: PlanoSaida | None = None
    inicio_em: datetime | None
    fim_periodo_em: datetime | None
    cancelar_no_fim: bool
    empresa_id: int | None
    criado_em: datetime


class ContratarPlano(BaseModel):
    plano_id: int


class AlterarPlano(BaseModel):
    plano_id: int


class AlteracaoPlanoSaida(BaseModel):
    tipo: str  # UPGRADE | DOWNGRADE
    mensagem: str
    fatura_id: int | None = None
    valor: float | None = None
    assinatura: AssinaturaSaida


class PagamentoSaida(ORM):
    id: int
    metodo: MetodoPagamentoTipo
    valor: float
    status: StatusPagamento
    transacao_id: str
    final_cartao: str | None
    bandeira: str | None
    pix_copia_cola: str | None
    motivo_recusa: str | None
    criado_em: datetime
    confirmado_em: datetime | None


class FaturaSaida(ORM):
    id: int
    tipo: TipoFatura
    descricao: str
    competencia: str
    valor: float
    vencimento: date
    status: StatusFatura
    paga_em: datetime | None
    criado_em: datetime
    usuario_id: int | None
    empresa_id: int | None
    pagamentos: list[PagamentoSaida] = []


class PaginaFaturas(BaseModel):
    total: int
    itens: list[FaturaSaida]


class PagarFatura(BaseModel):
    metodo: MetodoPagamentoTipo
    numero_cartao: str | None = None
    nome_titular: str | None = Field(default=None, max_length=120)
    validade: str | None = None  # MM/AA ou MM/AAAA
    cvv: str | None = None
    salvar_para_recorrencia: bool = True
    metodo_salvo_id: int | None = None

    @model_validator(mode="after")
    def _cartao(self):
        if self.metodo == MetodoPagamentoTipo.CARTAO and not self.metodo_salvo_id:
            faltando = [c for c in ("numero_cartao", "nome_titular", "validade", "cvv") if not getattr(self, c)]
            if faltando:
                raise ValueError("Preencha todos os dados do cartão: número, nome do titular, validade e CVV.")
        return self


class MetodoPagamentoSaida(ORM):
    id: int
    bandeira: str
    final_cartao: str
    validade: str
    padrao: bool


class WebhookPagamento(BaseModel):
    transacao_id: str
    status: StatusPagamento
    assinatura: str


# ============================================================ carteirinha
class CarteirinhaSaida(BaseModel):
    numero: str
    titular: str
    cpf_mascarado: str | None
    plano: str
    nivel: int
    status_assinatura: StatusAssinatura
    valida: bool
    valida_ate: datetime | None
    empresa: str | None
    emitida_em: datetime
    qr_token: str | None
    qr_expira_em_segundos: int


class ValidarCarteirinha(BaseModel):
    codigo: str = Field(min_length=6, description="Token do QR Code ou número da carteirinha")


class ValidacaoCarteirinhaSaida(BaseModel):
    valida: bool
    motivo: str
    titular: str | None = None
    numero: str | None = None
    plano: str | None = None
    cobre_esta_unidade: bool | None = None
    usuario_id: int | None = None


class CheckinEntrada(BaseModel):
    codigo: str = Field(min_length=6)
    tipo: TipoUtilizacao
    descricao: str = Field(min_length=3, max_length=160)


# ============================================================ agendamentos
class AgendamentoEntrada(BaseModel):
    unidade_id: int
    servico_id: int
    data_hora: datetime
    observacoes: str = Field(default="", max_length=500)

    @field_validator("data_hora")
    @classmethod
    def _hora_cheia(cls, v: datetime) -> datetime:
        v = v.replace(tzinfo=None, second=0, microsecond=0)
        if v.minute != 0:
            raise ValueError("Os agendamentos são feitos em horários cheios (ex.: 09:00, 14:00).")
        return v


class AgendamentoSaida(ORM):
    id: int
    data_hora: datetime
    status: StatusAgendamento
    observacoes: str
    criado_em: datetime
    cancelado_em: datetime | None
    concluido_em: datetime | None
    unidade_id: int
    unidade_nome: str
    unidade_tipo: TipoUnidade
    unidade_endereco: str
    servico_id: int
    servico_nome: str
    servico_categoria: CategoriaServico
    usuario_id: int
    usuario_nome: str
    pode_cancelar: bool = False
    pode_avaliar: bool = False
    avaliado: bool = False


class PaginaAgendamentos(BaseModel):
    total: int
    itens: list[AgendamentoSaida]


class ConcluirAgendamento(BaseModel):
    status: StatusAgendamento

    @field_validator("status")
    @classmethod
    def _status(cls, v: StatusAgendamento) -> StatusAgendamento:
        if v not in (StatusAgendamento.REALIZADO, StatusAgendamento.FALTOU):
            raise ValueError("Status final deve ser REALIZADO ou FALTOU.")
        return v


class CotaUso(BaseModel):
    categoria: CategoriaServico
    usados: int
    limite: int | None
    restantes: int | None


# ============================================================ histórico e avaliações
class UtilizacaoSaida(ORM):
    id: int
    tipo: TipoUtilizacao
    descricao: str
    data: datetime
    unidade_id: int
    unidade_nome: str
    usuario_id: int
    usuario_nome: str


class AvaliacaoEntrada(BaseModel):
    agendamento_id: int
    nota: int = Field(ge=1, le=5)
    comentario: str = Field(default="", max_length=500)


class AvaliacaoSaida(BaseModel):
    id: int
    nota: int
    comentario: str
    criado_em: datetime
    unidade_id: int
    unidade_nome: str
    usuario_nome: str
    servico_nome: str | None = None


# ============================================================ notificações
class NotificacaoSaida(ORM):
    id: int
    tipo: TipoNotificacao
    titulo: str
    mensagem: str
    link: str | None
    lida: bool
    criado_em: datetime


class NotificacaoEnvio(BaseModel):
    titulo: str = Field(min_length=3, max_length=120)
    mensagem: str = Field(min_length=5, max_length=1000)
    perfil: Perfil | None = Field(default=None, description="Vazio = todos os usuários ativos")
    link: str | None = Field(default=None, max_length=120)


# ============================================================ suporte
class TicketEntrada(BaseModel):
    assunto: str = Field(min_length=5, max_length=120)
    categoria: str = Field(default="Geral", max_length=40)
    mensagem: str = Field(min_length=5, max_length=2000)


class MensagemTicketEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class MensagemTicketSaida(BaseModel):
    id: int
    texto: str
    criado_em: datetime
    autor_nome: str
    autor_perfil: Perfil


class TicketSaida(BaseModel):
    id: int
    assunto: str
    categoria: str
    status: StatusTicket
    criado_em: datetime
    atualizado_em: datetime
    usuario_id: int
    usuario_nome: str
    mensagens: list[MensagemTicketSaida] = []


class AtualizarTicket(BaseModel):
    status: StatusTicket


# ============================================================ empresas
class EmpresaSaida(BaseModel):
    id: int
    razao_social: str
    nome_fantasia: str
    cnpj: str
    email: str
    telefone: str | None
    plano: PlanoSaida | None
    colaboradores_ativos: int
    colaboradores_total: int
    valor_mensal_estimado: float
    desconto_percentual: int
    criado_em: datetime


class DefinirPlanoEmpresa(BaseModel):
    plano_id: int


class ColaboradorEntrada(BaseModel):
    nome: str = Field(max_length=120)
    email: EmailStr
    cpf: str
    data_nascimento: date
    telefone: str | None = None

    _v_nome = field_validator("nome")(lambda cls, v: _nome(v))
    _v_tel = field_validator("telefone")(lambda cls, v: _telefone(v))

    @field_validator("cpf")
    @classmethod
    def _cpf(cls, v: str) -> str:
        if not cpf_valido(v):
            raise ValueError("CPF inválido.")
        return somente_digitos(v)

    @field_validator("data_nascimento")
    @classmethod
    def _nascimento(cls, v: date) -> date:
        if v >= hoje() or idade_em(v) < 16 or idade_em(v) > 120:
            raise ValueError("Data de nascimento inválida para colaborador (mínimo 16 anos).")
        return v


class ColaboradorSaida(BaseModel):
    usuario_id: int
    nome: str
    email: str
    cpf_mascarado: str | None
    ativo: bool
    status_assinatura: StatusAssinatura | None
    plano: str | None
    utilizacoes_mes: int
    senha_temporaria: str | None = None


# ============================================================ IA
class RecomendacaoPlano(BaseModel):
    plano: PlanoSaida
    pontuacao: float
    recomendado: bool
    motivos: list[str]
    custo_estimado_avulso: float
    economia_estimada: float


class RecomendacoesPlanosSaida(BaseModel):
    perfil_considerado: dict
    uso_estimado: dict
    recomendacoes: list[RecomendacaoPlano]


class RecomendacaoUnidade(BaseModel):
    unidade: UnidadeSaida
    pontuacao: float
    motivos: list[str]


class RecomendacoesUnidadesSaida(BaseModel):
    plano_atual: str | None
    nivel_maximo: int
    recomendacoes: list[RecomendacaoUnidade]


class PerguntaAssistente(BaseModel):
    mensagem: str = Field(min_length=1, max_length=500)


class RespostaAssistente(BaseModel):
    resposta: str
    intencao: str
    confianca: float
    sugestoes: list[str] = []
    acoes: list[dict] = []


# ============================================================ logs
class LogSaida(BaseModel):
    id: int
    usuario_id: int | None
    usuario_nome: str | None
    acao: str
    entidade: str | None
    entidade_id: int | None
    detalhes: str
    ip: str | None
    criado_em: datetime


class PaginaLogs(BaseModel):
    total: int
    itens: list[LogSaida]
