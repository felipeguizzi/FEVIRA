import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, baixarArquivo, mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import { Aviso, Campo, TopoPagina, useConfirmar, useDados, useToast } from "../../components/ui";
import { data, mascaraTelefone, ROTULOS, senhaForte, somenteDigitos } from "../../format";
import type { PerfilSaude, Servico } from "../../types";

const CONDICOES = ["Hipertensão", "Diabetes", "Colesterol", "Asma", "Ansiedade", "Depressão", "Obesidade", "Artrite",
  "Enxaqueca", "Tireoide", "Alergia", "Gestação", "Cardiopatia"];

type Aba = "dados" | "saude" | "senha" | "privacidade";

export default function Perfil() {
  const { usuario, recarregar, sair } = useAuth();
  const [params, setParams] = useSearchParams();
  const aba = (params.get("aba") as Aba) ?? "dados";
  const membro = usuario?.perfil === "MEMBRO";
  const abas: [Aba, string][] = [["dados", "Meus dados"], ...(membro ? [["saude", "Perfil de saúde"] as [Aba, string]] : []),
    ["senha", "Senha"], ["privacidade", "Privacidade (LGPD)"]];
  if (!usuario) return null;

  return (
    <>
      <TopoPagina titulo="Meu perfil" descricao={`${ROTULOS.perfil[usuario.perfil]}${usuario.empresa_nome ? `, ${usuario.empresa_nome}` : ""}${usuario.unidade_nome ? `, ${usuario.unidade_nome}` : ""}`} />
      {params.get("boasvindas") && (
        <Aviso tipo="ok">Conta criada! Responda algumas perguntas para a IA recomendar o plano ideal, ou vá direto para os planos.</Aviso>
      )}
      <div className="abas" role="tablist">
        {abas.map(([v, r]) => <button key={v} role="tab" aria-selected={aba === v} onClick={() => setParams({ aba: v })}>{r}</button>)}
      </div>
      {aba === "dados" && <Dados />}
      {aba === "saude" && membro && <Saude />}
      {aba === "senha" && <Senha />}
      {aba === "privacidade" && <Privacidade aoExcluir={() => { sair(); }} recarregar={recarregar} />}
    </>
  );
}

function Dados() {
  const { usuario, recarregar } = useAuth();
  const toast = useToast();
  const [f, setF] = useState({ nome: usuario!.nome, telefone: mascaraTelefone(usuario!.telefone ?? ""), cidade: usuario!.cidade ?? "", uf: usuario!.uf ?? "" });
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.nome.trim().length < 3) v.nome = "Informe o nome completo.";
    if (f.telefone && ![10, 11].includes(somenteDigitos(f.telefone).length)) v.telefone = "Informe DDD + número.";
    if (f.uf && f.uf.length !== 2) v.uf = "Use a sigla com 2 letras.";
    setErros(v);
    if (Object.keys(v).length) return;
    try {
      await api.patch("/api/me", { nome: f.nome, telefone: f.telefone || null, cidade: f.cidade || null, uf: f.uf || null });
      await recarregar();
      setErro(null);
      toast("Dados atualizados.");
    } catch (err) {
      if (err instanceof ApiError) setErros(err.campos);
      setErro(mensagemDeErro(err));
    }
  }
  const u = usuario!;
  return (
    <section className="painel">
      {erro && <Aviso tipo="erro">{erro}</Aviso>}
      <form onSubmit={salvar} noValidate>
        <div className="grade-form">
          <Campo id="nome" rotulo="Nome" erro={erros.nome}><input id="nome" value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} /></Campo>
          <Campo id="email" rotulo="E-mail" dica="Para alterar o e-mail, abra um chamado no suporte."><input id="email" value={u.email} disabled /></Campo>
        </div>
        <div className="grade-form">
          {u.cpf_mascarado && <Campo id="cpf" rotulo="CPF"><input id="cpf" value={u.cpf_mascarado} disabled /></Campo>}
          {u.data_nascimento && <Campo id="nasc" rotulo="Nascimento"><input id="nasc" value={data(u.data_nascimento)} disabled /></Campo>}
          <Campo id="telefone" rotulo="Telefone" erro={erros.telefone}>
            <input id="telefone" inputMode="tel" value={f.telefone} onChange={(e) => setF({ ...f, telefone: mascaraTelefone(e.target.value) })} />
          </Campo>
        </div>
        <div className="grade-form">
          <Campo id="cidade" rotulo="Cidade" erro={erros.cidade}><input id="cidade" value={f.cidade} onChange={(e) => setF({ ...f, cidade: e.target.value })} /></Campo>
          <Campo id="uf" rotulo="UF" erro={erros.uf}><input id="uf" maxLength={2} value={f.uf} onChange={(e) => setF({ ...f, uf: e.target.value.toUpperCase() })} /></Campo>
        </div>
        <button className="btn btn-primario">Salvar alterações</button>
      </form>
    </section>
  );
}

function Saude() {
  const { usuario, recarregar } = useAuth();
  const toast = useToast();
  const navegar = useNavigate();
  const servicos = useDados(() => api.get<Servico[]>("/api/servicos"));
  const atual = usuario!.perfil_saude;
  const [f, setF] = useState<PerfilSaude>(atual ?? { frequencia_uso: "MEDIA", condicoes_cronicas: [], especialidades_interesse: [], orcamento_mensal: null, prefere_hospitais: false });
  const [orcamento, setOrcamento] = useState(atual?.orcamento_mensal ? String(atual.orcamento_mensal) : "");
  const [erro, setErro] = useState<string | null>(null);

  const alternar = (lista: "condicoes_cronicas" | "especialidades_interesse", valor: string) =>
    setF((x) => ({ ...x, [lista]: x[lista].includes(valor) ? x[lista].filter((v) => v !== valor) : [...x[lista], valor].slice(0, 10) }));

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const valor = orcamento ? Number(orcamento.replace(",", ".")) : null;
    if (valor !== null && (Number.isNaN(valor) || valor < 0 || valor > 10000)) { setErro("Informe um orçamento entre R$ 0 e R$ 10.000."); return; }
    try {
      await api.put("/api/me/perfil-saude", { ...f, orcamento_mensal: valor });
      await recarregar();
      toast("Perfil de saúde salvo.");
      navegar("/app/recomendacoes");
    } catch (err) { setErro(mensagemDeErro(err)); }
  }
  useEffect(() => setErro(null), [f]);

  return (
    <section className="painel">
      <p className="texto-fraco">Opcional. Usado apenas para personalizar as recomendações da IA; não é compartilhado com as unidades.</p>
      {erro && <Aviso tipo="erro">{erro}</Aviso>}
      <form onSubmit={salvar}>
        <fieldset className="campo" style={{ border: 0, padding: 0 }}>
          <legend className="rotulo">Com que frequência você costuma usar serviços de saúde?</legend>
          {(["BAIXA", "MEDIA", "ALTA"] as const).map((v) => (
            <label key={v} className="caixa-selecao" style={{ marginBottom: "0.3rem" }}>
              <input type="radio" name="freq" checked={f.frequencia_uso === v} onChange={() => setF({ ...f, frequencia_uso: v })} />
              {ROTULOS.frequencia[v]}
            </label>
          ))}
        </fieldset>
        <div className="campo">
          <span className="rotulo" id="r-cond">Condições de saúde (opcional)</span>
          <div className="chips" role="group" aria-labelledby="r-cond">
            {CONDICOES.map((c) => <button type="button" key={c} className="chip" aria-pressed={f.condicoes_cronicas.includes(c)} onClick={() => alternar("condicoes_cronicas", c)}>{c}</button>)}
          </div>
        </div>
        <div className="campo">
          <span className="rotulo" id="r-esp">Especialidades e exames de interesse</span>
          <div className="chips" role="group" aria-labelledby="r-esp">
            {servicos.dados?.map((s) => <button type="button" key={s.id} className="chip" aria-pressed={f.especialidades_interesse.includes(s.nome)} onClick={() => alternar("especialidades_interesse", s.nome)}>{s.nome}</button>)}
          </div>
        </div>
        <div className="grade-form">
          <Campo id="orcamento" rotulo="Quanto pretende gastar por mês? (opcional)" dica="Em reais. Ex.: 200">
            <input id="orcamento" inputMode="decimal" value={orcamento} onChange={(e) => setOrcamento(e.target.value.replace(/[^\d,.]/g, ""))} />
          </Campo>
        </div>
        <label className="caixa-selecao">
          <input type="checkbox" checked={f.prefere_hospitais} onChange={(e) => setF({ ...f, prefere_hospitais: e.target.checked })} />
          Prefiro ter acesso a hospitais com pronto-socorro
        </label>
        <button className="btn btn-primario">Salvar e ver recomendações</button>
      </form>
    </section>
  );
}

function Senha() {
  const { recarregar } = useAuth();
  const toast = useToast();
  const [f, setF] = useState({ atual: "", nova: "", confirmar: "" });
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (!f.atual) v.atual = "Informe a senha atual.";
    if (!senhaForte(f.nova)) v.nova = "Use no mínimo 8 caracteres, com letras e números.";
    else if (f.nova === f.atual) v.nova = "A nova senha deve ser diferente da atual.";
    if (f.confirmar !== f.nova) v.confirmar = "As senhas não conferem.";
    setErros(v);
    if (Object.keys(v).length) return;
    try {
      await api.post("/api/auth/trocar-senha", { senha_atual: f.atual, nova_senha: f.nova });
      await recarregar();
      toast("Senha alterada.");
      setF({ atual: "", nova: "", confirmar: "" });
      setErro(null);
    } catch (err) { setErro(mensagemDeErro(err)); }
  }
  return (
    <section className="painel" style={{ maxWidth: 520 }}>
      {erro && <Aviso tipo="erro">{erro}</Aviso>}
      <form onSubmit={salvar} noValidate>
        <Campo id="atual" rotulo="Senha atual" erro={erros.atual}><input id="atual" type="password" autoComplete="current-password" value={f.atual} onChange={(e) => setF({ ...f, atual: e.target.value })} /></Campo>
        <Campo id="nova" rotulo="Nova senha" erro={erros.nova} dica="Mínimo de 8 caracteres, com letras e números."><input id="nova" type="password" autoComplete="new-password" value={f.nova} onChange={(e) => setF({ ...f, nova: e.target.value })} /></Campo>
        <Campo id="confirmar" rotulo="Confirmar nova senha" erro={erros.confirmar}><input id="confirmar" type="password" autoComplete="new-password" value={f.confirmar} onChange={(e) => setF({ ...f, confirmar: e.target.value })} /></Campo>
        <button className="btn btn-primario">Alterar senha</button>
      </form>
    </section>
  );
}

function Privacidade({ aoExcluir }: { aoExcluir: () => void; recarregar: () => Promise<void> }) {
  const { usuario } = useAuth();
  const toast = useToast();
  const navegar = useNavigate();
  const { confirmar, elemento } = useConfirmar();
  const [erro, setErro] = useState<string | null>(null);

  async function excluir() {
    if (!(await confirmar("Excluir sua conta? Planos e agendamentos futuros serão cancelados e seus dados pessoais anonimizados. Esta ação não pode ser desfeita.", true))) return;
    try {
      await api.delete("/api/me");
      aoExcluir();
      navegar("/");
    } catch (err) { setErro(mensagemDeErro(err)); }
  }

  return (
    <section className="painel">
      {elemento}
      {erro && <Aviso tipo="erro">{erro}</Aviso>}
      <h2>Seus dados</h2>
      <p>Consentimento LGPD registrado em {data(usuario?.consentimento_lgpd_em)}. Você pode baixar uma cópia completa dos seus dados em formato aberto (JSON).</p>
      <button className="btn btn-secundario" onClick={() => baixarArquivo("/api/me/dados").then(() => toast("Download iniciado.")).catch((e) => setErro(mensagemDeErro(e)))}>Baixar meus dados</button>
      {usuario?.perfil !== "ADMIN" && (
        <>
          <h2 style={{ marginTop: "1.5rem" }}>Excluir conta</h2>
          <p>Remove seus dados pessoais do Fevira. Registros financeiros mínimos são mantidos de forma anonimizada pelo prazo legal.</p>
          <button className="btn btn-perigo" onClick={excluir}>Excluir minha conta</button>
        </>
      )}
    </section>
  );
}
