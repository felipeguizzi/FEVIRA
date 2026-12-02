import { useEffect, useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { salvarToken } from "../../api";
import { Aviso, Campo } from "../../components/ui";
import { ehAppNativo, enderecoServidor, normalizarEndereco, salvarEnderecoServidor, testarServidor } from "../../plataforma";
import { LadoMarca } from "./Entrar";

/** Tela do aplicativo Android para informar o endereço do computador que executa o servidor do Fevira. */
export default function Servidor() {
  const atual = enderecoServidor();
  const [texto, setTexto] = useState(atual ? atual.replace(/^https?:\/\//, "") : "");
  const [erroCampo, setErroCampo] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [testando, setTestando] = useState(false);

  useEffect(() => { document.title = "Servidor – Fevira"; }, []);

  if (!ehAppNativo()) return <Navigate to="/" replace />;

  async function conectar(e: FormEvent) {
    e.preventDefault();
    setErro(null);
    const base = normalizarEndereco(texto);
    if (!base) {
      setErroCampo("Informe um endereço como fevira.onrender.com ou 192.168.0.10.");
      return;
    }
    setErroCampo(null);
    setTestando(true);
    try {
      await testarServidor(base);
      if (base !== atual) salvarToken(null); // a sessão pertence ao servidor anterior
      salvarEnderecoServidor(base);
      // Recarrega para que a sessão e os dados passem a vir do novo servidor.
      window.location.replace("/");
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não foi possível conectar.");
      setTestando(false);
    }
  }

  return (
    <div className="autenticacao">
      <LadoMarca titulo="Conecte o aplicativo ao servidor do Fevira." />
      <div className="formulario">
        <h1>Servidor</h1>
        <p className="texto-fraco">
          Informe o endereço do site do Fevira ou do computador onde ele está em execução. No caso do computador, o
          celular precisa estar na mesma rede Wi-Fi.
        </p>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={conectar} noValidate>
          <Campo id="servidor" rotulo="Endereço do servidor" erro={erroCampo ?? undefined}
            dica="Exemplos: fevira.onrender.com (site) ou 192.168.0.10 (computador; a porta 8000 é usada quando nenhuma é informada).">
            <input id="servidor" inputMode="url" autoCapitalize="none" autoCorrect="off" spellCheck={false}
              placeholder="fevira.onrender.com" value={texto} onChange={(e) => setTexto(e.target.value)}
              aria-invalid={!!erroCampo} />
          </Campo>
          <button className="btn btn-primario btn-bloco" disabled={testando}>
            {testando ? "Testando a conexão (pode levar até 1 minuto)..." : "Conectar"}
          </button>
        </form>
        <div className="contas-demo">
          <strong>Servidor no seu computador</strong>
          <ol style={{ margin: "0.4rem 0 0", paddingLeft: "1.1rem" }}>
            <li>No computador, inicie o servidor com
              <code style={{ display: "block", margin: "0.25rem 0", wordBreak: "break-all" }}>
                python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
              </code>
            </li>
            <li>No Windows, abra o Prompt de Comando e digite <code>ipconfig</code>. Use o “Endereço IPv4” da rede Wi-Fi.
              No macOS ou Linux, use <code>ipconfig getifaddr en0</code> ou <code>hostname -I</code>.</li>
            <li>Se o Windows perguntar, permita o acesso do Python em redes privadas.</li>
          </ol>
        </div>
      </div>
    </div>
  );
}
