/**
 * Recursos específicos do aplicativo Android (Capacitor).
 *
 * No navegador, a interface e a API vêm do mesmo servidor e nada aqui muda o comportamento.
 * No aplicativo, a interface fica dentro do APK e a API é acessada no endereço configurado
 * pelo usuário (o computador que executa o backend do Fevira, na mesma rede Wi-Fi).
 */
import { Capacitor } from "@capacitor/core";

const CHAVE_SERVIDOR = "fevira.servidor";
const PORTA_PADRAO = "8000";

export const ehAppNativo = (): boolean => Capacitor.isNativePlatform();

export function enderecoServidor(): string | null {
  if (!ehAppNativo()) return null;
  try {
    return localStorage.getItem(CHAVE_SERVIDOR);
  } catch {
    return null;
  }
}

export function salvarEnderecoServidor(endereco: string) {
  try {
    localStorage.setItem(CHAVE_SERVIDOR, endereco);
  } catch {
    /* sem armazenamento disponível: o endereço vale só até fechar o aplicativo */
  }
}

/** O aplicativo precisa de um servidor configurado antes de qualquer chamada à API. */
export const precisaConfigurarServidor = (): boolean => ehAppNativo() && !enderecoServidor();

/** Endereços da rede local (computador na mesma Wi-Fi), que usam HTTP e a porta 8000 por padrão. */
function ehEnderecoLocal(host: string): boolean {
  return /^\d{1,3}(\.\d{1,3}){3}$/.test(host) || host === "localhost" || !host.includes(".")
    || /\.(local|lan|home|internal)$/i.test(host) || host.startsWith("[");
}

/**
 * Converte o que o usuário digitou em uma URL base.
 * - Computador na rede local: "192.168.0.10" vira "http://192.168.0.10:8000".
 * - Site publicado: "fevira.onrender.com" vira "https://fevira.onrender.com".
 * Um endereço com protocolo ou porta é mantido. Retorna null quando o texto não forma um endereço válido.
 */
export function normalizarEndereco(texto: string): string | null {
  let valor = texto.trim().replace(/\/+$/, "");
  if (!valor) return null;
  const temProtocolo = /^https?:\/\//i.test(valor);
  const semProtocolo = valor.replace(/^https?:\/\//i, "");
  const temPorta = /:\d+$/.test(semProtocolo);
  if (!temProtocolo) {
    const host = semProtocolo.replace(/:\d+$/, "");
    valor = `${ehEnderecoLocal(host) ? "http" : "https"}://${valor}`;
  }
  let url: URL;
  try {
    url = new URL(valor);
  } catch {
    return null;
  }
  if (!url.hostname || url.pathname.replace(/\/+$/, "") !== "" || url.search || url.hash) return null;
  // Aceita apenas nomes e IPs (o Chrome tolera espaços e símbolos no host, então a regra é explícita).
  const hostValido = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$/i.test(url.hostname)
    || /^\[[0-9a-f:.]+\]$/i.test(url.hostname);
  if (!hostValido) return null;
  if (!temProtocolo && !temPorta && url.protocol === "http:") url.port = PORTA_PADRAO;
  return url.origin;
}

/** Confere se o endereço responde como um servidor do Fevira. Lança um Error com mensagem amigável. */
export async function testarServidor(base: string): Promise<void> {
  // Um site publicado em plano gratuito pode levar cerca de 1 minuto para "acordar".
  const local = ehEnderecoLocal(new URL(base).hostname);
  const controle = new AbortController();
  const limite = setTimeout(() => controle.abort(), local ? 8000 : 90000);
  let resposta: Response;
  try {
    resposta = await fetch(`${base}/api/saude`, { signal: controle.signal });
  } catch {
    throw new Error(local
      ? "Não foi possível conectar. Confira o endereço, se o servidor está em execução com --host 0.0.0.0 "
        + "e se o celular está na mesma rede Wi-Fi do computador."
      : "Não foi possível conectar. Confira o endereço do site e a conexão do celular com a internet.");
  } finally {
    clearTimeout(limite);
  }
  const dados = await resposta.json().catch(() => null);
  if (dados?.status === "ok") return;
  throw new Error(dados === null && !local
    ? "O site respondeu, mas o Fevira ainda está iniciando. Aguarde alguns segundos e toque em Conectar de novo."
    : "O endereço respondeu, mas não parece ser um servidor do Fevira.");
}

/** Salva um arquivo baixado no aplicativo e abre o menu do Android para abrir, salvar ou compartilhar. */
export async function entregarArquivoNoApp(nome: string, blob: Blob): Promise<void> {
  const [{ Filesystem, Directory }, { Share }] = await Promise.all([
    import("@capacitor/filesystem"),
    import("@capacitor/share"),
  ]);
  const dados = await new Promise<string>((resolver, rejeitar) => {
    const leitor = new FileReader();
    leitor.onload = () => resolver(String(leitor.result).split(",")[1] ?? "");
    leitor.onerror = () => rejeitar(leitor.error);
    leitor.readAsDataURL(blob);
  });
  const arquivo = await Filesystem.writeFile({ path: nome, data: dados, directory: Directory.Cache });
  try {
    await Share.share({ title: nome, files: [arquivo.uri], dialogTitle: "Abrir ou salvar o arquivo" });
  } catch (erro) {
    // Fechar o menu sem escolher um aplicativo não é um erro.
    if (!(erro instanceof Error && /cancel/i.test(erro.message))) throw erro;
  }
}
