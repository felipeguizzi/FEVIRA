/** Cliente HTTP da API do Fevira: injeta o token, padroniza erros e trata sessão expirada. */
import { ehAppNativo, enderecoServidor, entregarArquivoNoApp } from "./plataforma";

const CHAVE_TOKEN = "fevira.token";

export class ApiError extends Error {
  status: number;
  campos: Record<string, string>;

  constructor(status: number, mensagem: string, campos: Record<string, string> = {}) {
    super(mensagem);
    this.status = status;
    this.campos = campos;
  }
}

function lerToken(): string | null {
  try {
    return localStorage.getItem(CHAVE_TOKEN);
  } catch {
    return null;
  }
}

export function salvarToken(token: string | null) {
  try {
    if (token) localStorage.setItem(CHAVE_TOKEN, token);
    else localStorage.removeItem(CHAVE_TOKEN);
  } catch {
    /* navegação privada sem armazenamento: a sessão dura até fechar a aba */
  }
  tokenMemoria = token;
}

let tokenMemoria: string | null = lerToken();
let aoExpirar: (() => void) | null = null;

export const temToken = () => !!tokenMemoria;

export function definirAoExpirar(fn: () => void) {
  aoExpirar = fn;
}

type Params = Record<string, string | number | boolean | null | undefined>;

function montarUrl(caminho: string, params?: Params) {
  // No aplicativo Android a API fica no servidor configurado; no navegador, na mesma origem da página.
  const servidor = enderecoServidor();
  if (ehAppNativo() && !servidor) {
    throw new ApiError(0, "Configure o endereço do servidor para usar o aplicativo.");
  }
  const url = new URL(caminho, servidor ?? window.location.origin);
  Object.entries(params ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  });
  return servidor ? url.toString() : url.pathname + url.search;
}

const MENSAGEM_SEM_CONEXAO = ehAppNativo()
  ? "Não foi possível conectar ao servidor do Fevira. Verifique se o computador com o servidor está ligado e na "
    + "mesma rede Wi-Fi. Para mudar o endereço, saia da conta e toque em \"Alterar\" na tela de login."
  : "Não foi possível conectar ao servidor. Verifique sua conexão e se a API está em execução.";

async function requisicao<T>(metodo: string, caminho: string, corpo?: unknown, params?: Params): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (corpo !== undefined) headers["Content-Type"] = "application/json";
  if (tokenMemoria) headers.Authorization = `Bearer ${tokenMemoria}`;
  const url = montarUrl(caminho, params);
  let resposta: Response;
  try {
    resposta = await fetch(url, {
      method: metodo,
      headers,
      body: corpo !== undefined ? JSON.stringify(corpo) : undefined,
    });
  } catch {
    throw new ApiError(0, MENSAGEM_SEM_CONEXAO);
  }
  if (resposta.status === 204) return undefined as T;
  const dados = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    if (resposta.status === 401 && tokenMemoria && !caminho.endsWith("/auth/login")) {
      salvarToken(null);
      aoExpirar?.();
    }
    const campos: Record<string, string> = {};
    (dados?.erros ?? []).forEach((e: { campo: string; mensagem: string }) => {
      if (e.campo && !campos[e.campo]) campos[e.campo] = e.mensagem;
    });
    const mensagem = typeof dados?.detail === "string" ? dados.detail : `Erro ${resposta.status} ao processar a solicitação.`;
    throw new ApiError(resposta.status, mensagem, campos);
  }
  return dados as T;
}

export const api = {
  get: <T>(caminho: string, params?: Params) => requisicao<T>("GET", caminho, undefined, params),
  post: <T>(caminho: string, corpo?: unknown) => requisicao<T>("POST", caminho, corpo ?? {}),
  put: <T>(caminho: string, corpo: unknown) => requisicao<T>("PUT", caminho, corpo),
  patch: <T>(caminho: string, corpo: unknown) => requisicao<T>("PATCH", caminho, corpo),
  delete: <T>(caminho: string) => requisicao<T>("DELETE", caminho),
};

/** Baixa um arquivo (relatório exportado, dados LGPD) usando o token da sessão. */
export async function baixarArquivo(caminho: string, params?: Params) {
  const headers: Record<string, string> = {};
  if (tokenMemoria) headers.Authorization = `Bearer ${tokenMemoria}`;
  const url = montarUrl(caminho, params);
  let resposta: Response;
  try {
    resposta = await fetch(url, { headers });
  } catch {
    throw new ApiError(0, MENSAGEM_SEM_CONEXAO);
  }
  if (!resposta.ok) {
    const dados = await resposta.json().catch(() => null);
    throw new ApiError(resposta.status, dados?.detail ?? "Não foi possível gerar o arquivo.");
  }
  const disposicao = resposta.headers.get("content-disposition") ?? "";
  const nome = /filename="([^"]+)"/.exec(disposicao)?.[1] ?? "arquivo";
  const blob = await resposta.blob();
  if (ehAppNativo()) {
    // A WebView do Android não baixa links "blob:"; o arquivo é salvo e entregue pelo menu do sistema.
    await entregarArquivoNoApp(nome, blob);
    return;
  }
  const endereco = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = endereco;
  link.download = nome;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(endereco), 2000);
}

export function mensagemDeErro(erro: unknown): string {
  if (erro instanceof ApiError) return erro.message;
  return "Algo deu errado. Tente novamente.";
}
