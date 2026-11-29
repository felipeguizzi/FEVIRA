/** Formatação e rótulos em português. */

const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export const brl = (valor: number | null | undefined) => moeda.format(valor ?? 0);

function paraData(valor: string | Date) {
  if (valor instanceof Date) return valor;
  // datas puras (AAAA-MM-DD) são tratadas como data local, sem fuso
  return /^\d{4}-\d{2}-\d{2}$/.test(valor) ? new Date(`${valor}T00:00:00`) : new Date(valor);
}

export const data = (valor: string | Date | null | undefined) =>
  valor ? paraData(valor).toLocaleDateString("pt-BR") : "-";

export const dataHora = (valor: string | Date | null | undefined) =>
  valor
    ? paraData(valor).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })
    : "-";

export const hora = (valor: string) => paraData(valor).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

export const diaSemana = (valor: string) =>
  paraData(valor).toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });

export function relativo(valor: string) {
  const diff = (Date.now() - paraData(valor).getTime()) / 1000;
  if (diff < 60) return "agora";
  if (diff < 3600) return `há ${Math.floor(diff / 60)} min`;
  if (diff < 86400) return `há ${Math.floor(diff / 3600)} h`;
  if (diff < 86400 * 7) return `há ${Math.floor(diff / 86400)} dia(s)`;
  return data(valor);
}

/** Data local no formato AAAA-MM-DD (para inputs type="date"). */
export function isoLocal(d: Date) {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export const ROTULOS = {
  perfil: { ADMIN: "Administrador", MEMBRO: "Beneficiário", EMPRESA: "Empresa", PARCEIRO: "Unidade parceira" },
  tipoUnidade: { HOSPITAL: "Hospital", CLINICA: "Clínica", LABORATORIO: "Laboratório" },
  assinatura: {
    PENDENTE_PAGAMENTO: "Aguardando pagamento", ATIVA: "Ativa", SUSPENSA: "Suspensa", CANCELADA: "Cancelada",
  },
  fatura: { PENDENTE: "Em aberto", PAGA: "Paga", VENCIDA: "Vencida", CANCELADA: "Cancelada" },
  tipoFatura: { MENSALIDADE: "Mensalidade", UPGRADE: "Upgrade", CORPORATIVA: "Corporativa" },
  agendamento: { AGENDADO: "Agendado", REALIZADO: "Realizado", CANCELADO: "Cancelado", FALTOU: "Falta" },
  utilizacao: { CONSULTA: "Consulta", EXAME: "Exame", PRONTO_SOCORRO: "Pronto-socorro" },
  ticket: { ABERTO: "Aberto", EM_ATENDIMENTO: "Em atendimento", RESOLVIDO: "Resolvido" },
  frequencia: { BAIXA: "Raramente (1 consulta/mês ou menos)", MEDIA: "Às vezes (2 a 3 por mês)", ALTA: "Com frequência (4 ou mais por mês)" },
  pagamento: { PENDENTE: "Aguardando", APROVADO: "Aprovado", RECUSADO: "Recusado" },
} as const;

export const NIVEL_PLANO: Record<number, string> = { 1: "Básico", 2: "Intermediário", 3: "Premium" };

export function somenteDigitos(v: string) {
  return v.replace(/\D/g, "");
}

export function mascaraCpf(v: string) {
  const d = somenteDigitos(v).slice(0, 11);
  return d.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
}

export function mascaraCnpj(v: string) {
  const d = somenteDigitos(v).slice(0, 14);
  return d
    .replace(/^(\d{2})(\d)/, "$1.$2")
    .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1/$2")
    .replace(/(\d{4})(\d)/, "$1-$2");
}

export function mascaraTelefone(v: string) {
  const d = somenteDigitos(v).slice(0, 11);
  if (d.length <= 10) return d.replace(/(\d{2})(\d)/, "($1) $2").replace(/(\d{4})(\d)/, "$1-$2");
  return d.replace(/(\d{2})(\d)/, "($1) $2").replace(/(\d{5})(\d)/, "$1-$2");
}

export function mascaraCartao(v: string) {
  return somenteDigitos(v).slice(0, 19).replace(/(\d{4})(?=\d)/g, "$1 ");
}

export function mascaraCep(v: string) {
  return somenteDigitos(v).slice(0, 8).replace(/(\d{5})(\d)/, "$1-$2");
}

export function cpfValido(cpf: string) {
  const n = somenteDigitos(cpf);
  if (n.length !== 11 || /^(\d)\1+$/.test(n)) return false;
  for (const t of [9, 10]) {
    let soma = 0;
    for (let i = 0; i < t; i++) soma += Number(n[i]) * (t + 1 - i);
    if (((soma * 10) % 11) % 10 !== Number(n[t])) return false;
  }
  return true;
}

export function cnpjValido(cnpj: string) {
  const n = somenteDigitos(cnpj);
  if (n.length !== 14 || /^(\d)\1+$/.test(n)) return false;
  const calc = (base: string, pesos: number[]) => {
    const resto = pesos.reduce((s, p, i) => s + Number(base[i]) * p, 0) % 11;
    return resto < 2 ? 0 : 11 - resto;
  };
  const p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const d1 = calc(n, p1);
  const d2 = calc(n, [6, ...p1]);
  return d1 === Number(n[12]) && d2 === Number(n[13]);
}

export const emailValido = (v: string) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v.trim());
export const senhaForte = (v: string) => v.length >= 8 && /[A-Za-z]/.test(v) && /\d/.test(v);
