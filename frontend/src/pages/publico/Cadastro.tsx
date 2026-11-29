import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import { Aviso, Campo } from "../../components/ui";
import {
  cnpjValido, cpfValido, emailValido, mascaraCnpj, mascaraCpf, mascaraTelefone, senhaForte, somenteDigitos,
} from "../../format";
import { LadoMarca } from "./Entrar";

const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");

function idade(dataIso: string) {
  const d = new Date(`${dataIso}T00:00:00`);
  const hoje = new Date();
  let anos = hoje.getFullYear() - d.getFullYear();
  if (hoje.getMonth() < d.getMonth() || (hoje.getMonth() === d.getMonth() && hoje.getDate() < d.getDate())) anos--;
  return anos;
}

export default function Cadastro() {
  const [params] = useSearchParams();
  const [tipo, setTipo] = useState<"pessoa" | "empresa">(params.get("tipo") === "empresa" ? "empresa" : "pessoa");
  const { entrarComToken } = useAuth();
  const navegar = useNavigate();
  const [f, setF] = useState({
    nome: "", email: "", senha: "", confirmar: "", cpf: "", data_nascimento: "", telefone: "", cidade: "", uf: "SP",
    razao_social: "", nome_fantasia: "", cnpj: "", aceite: false,
  });
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  useEffect(() => { document.title = "Criar conta – Fevira"; }, []);

  const muda = (campo: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    let v: string | boolean = e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value;
    if (campo === "cpf") v = mascaraCpf(v as string);
    if (campo === "cnpj") v = mascaraCnpj(v as string);
    if (campo === "telefone") v = mascaraTelefone(v as string);
    setF((x) => ({ ...x, [campo]: v }));
    setErros((x) => ({ ...x, [campo]: "" }));
  };

  function validar() {
    const e: Record<string, string> = {};
    const nome = f.nome.trim();
    if (nome.split(/\s+/).length < 2 || nome.length < 3) e.nome = "Informe nome e sobrenome.";
    else if (/\d/.test(nome)) e.nome = "O nome não pode conter números.";
    if (!emailValido(f.email)) e.email = "Informe um e-mail válido.";
    if (!senhaForte(f.senha)) e.senha = "Use no mínimo 8 caracteres, com letras e números.";
    if (f.confirmar !== f.senha) e.confirmar = "As senhas não conferem.";
    if (f.telefone && ![10, 11].includes(somenteDigitos(f.telefone).length)) e.telefone = "Informe DDD + número.";
    if (tipo === "pessoa") {
      if (!cpfValido(f.cpf)) e.cpf = "CPF inválido. Confira os números.";
      if (!f.data_nascimento) e.data_nascimento = "Informe a data de nascimento.";
      else if (idade(f.data_nascimento) < 18) e.data_nascimento = "O titular deve ter 18 anos ou mais.";
      else if (idade(f.data_nascimento) > 120) e.data_nascimento = "Data de nascimento inválida.";
    } else {
      if (f.razao_social.trim().length < 3) e.razao_social = "Informe a razão social.";
      if (f.nome_fantasia.trim().length < 2) e.nome_fantasia = "Informe o nome fantasia.";
      if (!cnpjValido(f.cnpj)) e.cnpj = "CNPJ inválido. Confira os números.";
    }
    if (!f.aceite) e.aceite = "É necessário aceitar os termos e a política de privacidade.";
    return e;
  }

  async function enviar(ev: FormEvent) {
    ev.preventDefault();
    const e = validar();
    setErros(e);
    if (Object.values(e).some(Boolean)) {
      setErro("Corrija os campos destacados para continuar.");
      return;
    }
    setErro(null);
    setEnviando(true);
    try {
      const r = tipo === "pessoa"
        ? await api.post<{ access_token: string }>("/api/auth/cadastro", {
          nome: f.nome.trim(), email: f.email.trim(), senha: f.senha, cpf: f.cpf, data_nascimento: f.data_nascimento,
          telefone: f.telefone || null, cidade: f.cidade.trim() || null, uf: f.uf || null, aceite_lgpd: f.aceite,
        })
        : await api.post<{ access_token: string }>("/api/auth/cadastro-empresa", {
          razao_social: f.razao_social.trim(), nome_fantasia: f.nome_fantasia.trim(), cnpj: f.cnpj,
          telefone: f.telefone || null, responsavel_nome: f.nome.trim(), email: f.email.trim(), senha: f.senha,
          aceite_lgpd: f.aceite,
        });
      await entrarComToken(r.access_token);
      const plano = params.get("plano");
      navegar(tipo === "empresa" ? "/app/empresa/plano" : plano ? `/app/planos?escolher=${plano}` : "/app/perfil?aba=saude&boasvindas=1",
        { replace: true });
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.campos).length) {
        const mapa: Record<string, string> = { ...err.campos };
        if (mapa.responsavel_nome) mapa.nome = mapa.responsavel_nome;
        if (mapa.aceite_lgpd) mapa.aceite = mapa.aceite_lgpd;
        setErros(mapa);
      }
      setErro(mensagemDeErro(err));
    } finally {
      setEnviando(false);
    }
  }

  const input = (campo: keyof typeof f, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <input id={campo} value={f[campo] as string} onChange={muda(campo)} aria-invalid={!!erros[campo]}
      aria-describedby={erros[campo] ? `${campo}-erro` : undefined} {...props} />
  );

  return (
    <div className="autenticacao">
      <LadoMarca titulo={tipo === "pessoa" ? "Comece hoje. Sem carência e sem fidelidade." : "Saúde particular como benefício para sua equipe."} />
      <div className="formulario">
        <h1>Criar conta</h1>
        <div className="abas" role="tablist" aria-label="Tipo de conta">
          <button role="tab" aria-selected={tipo === "pessoa"} onClick={() => setTipo("pessoa")} type="button">Para mim</button>
          <button role="tab" aria-selected={tipo === "empresa"} onClick={() => setTipo("empresa")} type="button">Para minha empresa</button>
        </div>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={enviar} noValidate>
          {tipo === "empresa" && (
            <>
              <Campo id="razao_social" rotulo="Razão social" erro={erros.razao_social}>{input("razao_social")}</Campo>
              <div className="grade-form">
                <Campo id="nome_fantasia" rotulo="Nome fantasia" erro={erros.nome_fantasia}>{input("nome_fantasia")}</Campo>
                <Campo id="cnpj" rotulo="CNPJ" erro={erros.cnpj}>{input("cnpj", { inputMode: "numeric", placeholder: "00.000.000/0000-00" })}</Campo>
              </div>
            </>
          )}
          <Campo id="nome" rotulo={tipo === "pessoa" ? "Nome completo" : "Nome do responsável"} erro={erros.nome}>
            {input("nome", { autoComplete: "name" })}
          </Campo>
          {tipo === "pessoa" && (
            <div className="grade-form">
              <Campo id="cpf" rotulo="CPF" erro={erros.cpf} dica="Guardado de forma criptografada.">
                {input("cpf", { inputMode: "numeric", placeholder: "000.000.000-00" })}
              </Campo>
              <Campo id="data_nascimento" rotulo="Data de nascimento" erro={erros.data_nascimento}>
                {input("data_nascimento", { type: "date" })}
              </Campo>
            </div>
          )}
          <div className="grade-form">
            <Campo id="email" rotulo="E-mail" erro={erros.email}>{input("email", { type: "email", autoComplete: "email" })}</Campo>
            <Campo id="telefone" rotulo="Telefone (opcional)" erro={erros.telefone}>
              {input("telefone", { inputMode: "tel", autoComplete: "tel", placeholder: "(11) 99999-9999" })}
            </Campo>
          </div>
          {tipo === "pessoa" && (
            <div className="grade-form">
              <Campo id="cidade" rotulo="Cidade (opcional)" erro={erros.cidade}>{input("cidade", { autoComplete: "address-level2" })}</Campo>
              <Campo id="uf" rotulo="UF" erro={erros.uf}>
                <select id="uf" value={f.uf} onChange={muda("uf")}>{UFS.map((u) => <option key={u}>{u}</option>)}</select>
              </Campo>
            </div>
          )}
          <div className="grade-form">
            <Campo id="senha" rotulo="Senha" erro={erros.senha} dica="Mínimo de 8 caracteres, com letras e números.">
              {input("senha", { type: "password", autoComplete: "new-password" })}
            </Campo>
            <Campo id="confirmar" rotulo="Confirmar senha" erro={erros.confirmar}>
              {input("confirmar", { type: "password", autoComplete: "new-password" })}
            </Campo>
          </div>
          <div className="caixa-selecao">
            <input id="aceite" type="checkbox" checked={f.aceite} onChange={muda("aceite")} aria-invalid={!!erros.aceite} />
            <label htmlFor="aceite">
              Li e aceito os termos de uso e a <Link to="/privacidade" target="_blank">política de privacidade</Link>,
              e autorizo o tratamento dos meus dados conforme a LGPD.
              {erros.aceite && <span className="erro-campo" style={{ display: "block" }}>{erros.aceite}</span>}
            </label>
          </div>
          <button className="btn btn-primario btn-bloco" disabled={enviando}>{enviando ? "Criando conta..." : "Criar conta"}</button>
        </form>
        <p style={{ marginTop: "1rem" }}>Já tem conta? <Link to="/login">Entrar</Link></p>
      </div>
    </div>
  );
}
