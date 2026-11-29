export type Perfil = "ADMIN" | "MEMBRO" | "EMPRESA" | "PARCEIRO";
export type StatusAssinatura = "PENDENTE_PAGAMENTO" | "ATIVA" | "SUSPENSA" | "CANCELADA";
export type StatusFatura = "PENDENTE" | "PAGA" | "VENCIDA" | "CANCELADA";
export type StatusAgendamento = "AGENDADO" | "REALIZADO" | "CANCELADO" | "FALTOU";
export type TipoUnidade = "HOSPITAL" | "CLINICA" | "LABORATORIO";
export type Categoria = "CONSULTA" | "EXAME";
export type TipoUtilizacao = "CONSULTA" | "EXAME" | "PRONTO_SOCORRO";
export type StatusTicket = "ABERTO" | "EM_ATENDIMENTO" | "RESOLVIDO";

export interface UsuarioResumo {
  id: number;
  nome: string;
  email: string;
  perfil: Perfil;
  deve_trocar_senha: boolean;
  empresa_id: number | null;
  unidade_id: number | null;
}

export interface PerfilSaude {
  frequencia_uso: "BAIXA" | "MEDIA" | "ALTA";
  condicoes_cronicas: string[];
  especialidades_interesse: string[];
  orcamento_mensal: number | null;
  prefere_hospitais: boolean;
}

export interface Usuario extends UsuarioResumo {
  cpf_mascarado: string | null;
  telefone: string | null;
  data_nascimento: string | null;
  cidade: string | null;
  uf: string | null;
  latitude: number | null;
  longitude: number | null;
  ativo: boolean;
  empresa_nome: string | null;
  unidade_nome: string | null;
  consentimento_lgpd_em: string | null;
  ultimo_login_em: string | null;
  criado_em: string;
  perfil_saude: PerfilSaude | null;
}

export interface Plano {
  id: number;
  nome: string;
  slug: string;
  nivel: number;
  descricao: string;
  preco_mensal: number;
  limite_consultas_mes: number | null;
  limite_exames_mes: number | null;
  inclui_pronto_socorro: boolean;
  inclui_internacao: boolean;
  inclui_telemedicina: boolean;
  destaque: boolean;
  ativo: boolean;
  unidades_disponiveis: number;
}

export interface Servico {
  id: number;
  nome: string;
  categoria: Categoria;
}

export interface Unidade {
  id: number;
  nome: string;
  tipo: TipoUnidade;
  cnpj: string;
  nivel_rede: number;
  descricao: string;
  endereco: string;
  bairro: string;
  cidade: string;
  uf: string;
  cep: string;
  latitude: number;
  longitude: number;
  telefone: string;
  email: string;
  hora_abertura: number;
  hora_fechamento: number;
  capacidade_por_horario: number;
  pronto_socorro_24h: boolean;
  ativo: boolean;
  servicos: Servico[];
  nota_media: number | null;
  total_avaliacoes: number;
  distancia_km: number | null;
  plano_minimo: string | null;
  coberta_pelo_meu_plano: boolean | null;
}

export interface Pagina<T> {
  total: number;
  itens: T[];
  pagina?: number;
  por_pagina?: number;
}

export interface Assinatura {
  id: number;
  status: StatusAssinatura;
  plano: Plano;
  proximo_plano: Plano | null;
  inicio_em: string | null;
  fim_periodo_em: string | null;
  cancelar_no_fim: boolean;
  empresa_id: number | null;
}

export interface Cota {
  categoria: Categoria;
  usados: number;
  limite: number | null;
  restantes: number | null;
}

export interface Pagamento {
  id: number;
  metodo: "CARTAO" | "PIX";
  valor: number;
  status: "PENDENTE" | "APROVADO" | "RECUSADO";
  transacao_id: string;
  final_cartao: string | null;
  bandeira: string | null;
  pix_copia_cola: string | null;
  motivo_recusa: string | null;
  criado_em: string;
  confirmado_em: string | null;
}

export interface Fatura {
  id: number;
  tipo: "MENSALIDADE" | "UPGRADE" | "CORPORATIVA";
  descricao: string;
  competencia: string;
  valor: number;
  vencimento: string;
  status: StatusFatura;
  paga_em: string | null;
  criado_em: string;
  pagamentos: Pagamento[];
  itens?: { descricao: string; valor: number; plano: string }[];
  pode_pagar?: boolean;
}

export interface Agendamento {
  id: number;
  data_hora: string;
  status: StatusAgendamento;
  observacoes: string;
  unidade_id: number;
  unidade_nome: string;
  unidade_tipo: TipoUnidade;
  unidade_endereco: string;
  servico_id: number;
  servico_nome: string;
  servico_categoria: Categoria;
  usuario_id: number;
  usuario_nome: string;
  pode_cancelar: boolean;
  pode_avaliar: boolean;
  avaliado: boolean;
}

export interface Avaliacao {
  id: number;
  nota: number;
  comentario: string;
  criado_em: string;
  unidade_id: number;
  unidade_nome: string;
  usuario_nome: string;
  servico_nome: string | null;
}

export interface Utilizacao {
  id: number;
  tipo: TipoUtilizacao;
  descricao: string;
  data: string;
  unidade_id: number;
  unidade_nome: string;
  usuario_id: number;
  usuario_nome: string;
}

export interface Notificacao {
  id: number;
  tipo: string;
  titulo: string;
  mensagem: string;
  link: string | null;
  lida: boolean;
  criado_em: string;
}

export interface MensagemTicket {
  id: number;
  texto: string;
  criado_em: string;
  autor_nome: string;
  autor_perfil: Perfil;
}

export interface Ticket {
  id: number;
  assunto: string;
  categoria: string;
  status: StatusTicket;
  criado_em: string;
  atualizado_em: string;
  usuario_id: number;
  usuario_nome: string;
  mensagens: MensagemTicket[];
}

export interface Carteirinha {
  numero: string;
  titular: string;
  cpf_mascarado: string | null;
  plano: string;
  nivel: number;
  status_assinatura: StatusAssinatura;
  valida: boolean;
  valida_ate: string | null;
  empresa: string | null;
  emitida_em: string;
  qr_token: string | null;
  qr_expira_em_segundos: number;
}

export interface Empresa {
  id: number;
  razao_social: string;
  nome_fantasia: string;
  cnpj: string;
  email: string;
  telefone: string | null;
  plano: Plano | null;
  colaboradores_ativos: number;
  colaboradores_total: number;
  valor_mensal_estimado: number;
  desconto_percentual: number;
  criado_em: string;
}

export interface Colaborador {
  usuario_id: number;
  nome: string;
  email: string;
  cpf_mascarado: string | null;
  ativo: boolean;
  status_assinatura: StatusAssinatura | null;
  plano: string | null;
  utilizacoes_mes: number;
  senha_temporaria: string | null;
}

export interface RespostaAssistente {
  resposta: string;
  intencao: string;
  confianca: number;
  sugestoes: string[];
  acoes: { rotulo: string; link: string }[];
}

export interface LogAuditoria {
  id: number;
  usuario_id: number | null;
  usuario_nome: string | null;
  acao: string;
  entidade: string | null;
  entidade_id: number | null;
  detalhes: string;
  ip: string | null;
  criado_em: string;
}
