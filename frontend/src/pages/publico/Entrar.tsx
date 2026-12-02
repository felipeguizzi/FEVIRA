import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import { Aviso, Campo } from "../../components/ui";
import { emailValido } from "../../format";
import { ehAppNativo, enderecoServidor } from "../../plataforma";

const DEMO = [
  { rotulo: "Beneficiária (Premium)", email: "maria@fevira.com.br", senha: "Fevira@123" },
  { rotulo: "Beneficiário sem plano", email: "carlos@fevira.com.br", senha: "Fevira@123" },
  { rotulo: "Empresa (RH)", email: "rh@techsolucoes.com.br", senha: "Empresa@123" },
  { rotulo: "Unidade parceira", email: "recepcao@hospitalaurora.com.br", senha: "Parceiro@123" },
  { rotulo: "Administrador", email: "admin@fevira.com.br", senha: "Admin@123" },
];

export function LadoMarca({ titulo }: { titulo: string }) {
  return (
    <div className="lado">
      <Link to="/" className="marca"><img src="/icone.svg" alt="" width={38} /><span>fevira</span></Link>
      <h2>{titulo}</h2>
      <p style={{ maxWidth: "42ch" }}>Hospitais, clínicas e laboratórios particulares com planos mensais flexíveis.
        Sem carência, sem fidelidade.</p>
    </div>
  );
}

export default function Entrar() {
  const { entrar, sessaoExpirada } = useAuth();
  const navegar = useNavigate();
  const local = useLocation();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const destino = (local.state as { de?: string } | null)?.de ?? "/app";

  useEffect(() => { document.title = "Entrar – Fevira"; }, []);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    const novos: Record<string, string> = {};
    if (!emailValido(email)) novos.email = "Informe um e-mail válido.";
    if (!senha) novos.senha = "Informe sua senha.";
    setErros(novos);
    if (Object.keys(novos).length) return;
    setEnviando(true);
    setErro(null);
    try {
      await entrar(email.trim(), senha);
      navegar(destino, { replace: true });
    } catch (err) {
      setErro(mensagemDeErro(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="autenticacao">
      <LadoMarca titulo="Sua saúde particular, organizada em um só lugar." />
      <div className="formulario">
        <h1>Entrar</h1>
        <p className="texto-fraco">Acesse com o e-mail e a senha cadastrados.</p>
        {sessaoExpirada && <Aviso tipo="atencao">Sua sessão expirou. Entre novamente para continuar.</Aviso>}
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={enviar} noValidate>
          <Campo id="email" rotulo="E-mail" erro={erros.email}>
            <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)}
              aria-invalid={!!erros.email} aria-describedby={erros.email ? "email-erro" : undefined} />
          </Campo>
          <Campo id="senha" rotulo="Senha" erro={erros.senha}>
            <input id="senha" type="password" autoComplete="current-password" value={senha}
              onChange={(e) => setSenha(e.target.value)} aria-invalid={!!erros.senha} />
          </Campo>
          <button className="btn btn-primario btn-bloco" disabled={enviando}>{enviando ? "Entrando..." : "Entrar"}</button>
        </form>
        <p style={{ marginTop: "1rem" }}>Ainda não tem conta? <Link to="/cadastro">Criar conta</Link></p>
        {ehAppNativo() && (
          <p className="texto-fraco" style={{ marginTop: "0.5rem" }}>
            Servidor: {enderecoServidor()?.replace(/^https?:\/\//, "")} · <Link to="/servidor">Alterar</Link>
          </p>
        )}
        <div className="contas-demo">
          <strong>Contas de demonstração</strong>
          <ul style={{ margin: "0.4rem 0 0", paddingLeft: "1.1rem" }}>
            {DEMO.map((d) => (
              <li key={d.email}>
                <button type="button" onClick={() => { setEmail(d.email); setSenha(d.senha); }}>{d.rotulo}</button>{" "}
                <span className="texto-fraco">{d.email}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
