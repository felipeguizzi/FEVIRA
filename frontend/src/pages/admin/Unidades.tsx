import { useState, type FormEvent } from "react";
import { api, ApiError, mensagemDeErro } from "../../api";
import {
  Aviso, Campo, Carregando, ErroCarregar, Modal, Paginacao, SeloNivel, TopoPagina, useConfirmar, useDados, useToast, Vazio,
} from "../../components/ui";
import { cnpjValido, emailValido, mascaraCep, mascaraCnpj, mascaraTelefone, ROTULOS, somenteDigitos } from "../../format";
import type { Pagina, Servico, TipoUnidade, Unidade } from "../../types";

const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const VAZIO = {
  nome: "", tipo: "CLINICA" as TipoUnidade, cnpj: "", nivel_rede: 1, descricao: "", endereco: "", bairro: "", cidade: "São Paulo",
  uf: "SP", cep: "", latitude: "", longitude: "", telefone: "", email: "", hora_abertura: 7, hora_fechamento: 19,
  capacidade_por_horario: 3, pronto_socorro_24h: false, ativo: true, servico_ids: [] as number[],
};
type Form = typeof VAZIO;

/** CRUD principal: cadastro de hospitais, clínicas e laboratórios (RF02 / UC08). */
export default function Unidades() {
  const [filtro, setFiltro] = useState({ q: "", tipo: "", nivel_max: "" });
  const [pagina, setPagina] = useState(1);
  const lista = useDados(() => api.get<Pagina<Unidade>>("/api/unidades", { ...filtro, incluir_inativas: true, ordenar: "nome", pagina, por_pagina: 15 }),
    [JSON.stringify(filtro), pagina]);
  const servicos = useDados(() => api.get<Servico[]>("/api/servicos"));
  const [editando, setEditando] = useState<number | null | "novo">(null);
  const [f, setF] = useState<Form>(VAZIO);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const toast = useToast();
  const { confirmar, elemento } = useConfirmar();

  const abrir = (u?: Unidade) => {
    setErros({}); setErro(null);
    if (!u) { setF(VAZIO); setEditando("novo"); return; }
    setF({ ...u, cnpj: mascaraCnpj(u.cnpj), cep: mascaraCep(u.cep), telefone: mascaraTelefone(u.telefone), latitude: String(u.latitude),
      longitude: String(u.longitude), servico_ids: u.servicos.map((s) => s.id) });
    setEditando(u.id);
  };
  const set = <K extends keyof Form>(k: K, v: Form[K]) => { setF((x) => ({ ...x, [k]: v })); setErros((x) => ({ ...x, [k]: "" })); };

  function validar() {
    const e: Record<string, string> = {};
    if (f.nome.trim().length < 3) e.nome = "Informe o nome da unidade.";
    if (!cnpjValido(f.cnpj)) e.cnpj = "CNPJ inválido.";
    if (f.endereco.trim().length < 5) e.endereco = "Informe o endereço.";
    if (f.bairro.trim().length < 2) e.bairro = "Informe o bairro.";
    if (f.cidade.trim().length < 2) e.cidade = "Informe a cidade.";
    if (somenteDigitos(f.cep).length !== 8) e.cep = "CEP com 8 dígitos.";
    const lat = Number(f.latitude.replace(",", ".")), lng = Number(f.longitude.replace(",", "."));
    if (!f.latitude || Number.isNaN(lat) || lat < -90 || lat > 90) e.latitude = "Latitude entre -90 e 90.";
    if (!f.longitude || Number.isNaN(lng) || lng < -180 || lng > 180) e.longitude = "Longitude entre -180 e 180.";
    if (![10, 11].includes(somenteDigitos(f.telefone).length)) e.telefone = "Telefone com DDD.";
    if (!emailValido(f.email)) e.email = "E-mail inválido.";
    if (Number(f.hora_fechamento) <= Number(f.hora_abertura)) e.hora_fechamento = "Deve ser depois da abertura.";
    if (f.pronto_socorro_24h && f.tipo !== "HOSPITAL") e.pronto_socorro_24h = "Somente hospitais têm pronto-socorro 24h.";
    if (f.servico_ids.length === 0) e.servico_ids = "Selecione ao menos um serviço.";
    return e;
  }

  async function salvar(ev: FormEvent) {
    ev.preventDefault();
    const e = validar();
    setErros(e);
    if (Object.values(e).some(Boolean)) { setErro("Corrija os campos destacados."); return; }
    const corpo = { ...f, latitude: Number(f.latitude.replace(",", ".")), longitude: Number(f.longitude.replace(",", ".")),
      hora_abertura: Number(f.hora_abertura), hora_fechamento: Number(f.hora_fechamento), capacidade_por_horario: Number(f.capacidade_por_horario),
      nivel_rede: Number(f.nivel_rede) };
    try {
      if (editando === "novo") await api.post("/api/unidades", corpo);
      else await api.put(`/api/unidades/${editando}`, corpo);
      toast(editando === "novo" ? "Unidade cadastrada." : "Unidade atualizada.");
      setEditando(null);
      lista.recarregar();
    } catch (err) {
      if (err instanceof ApiError) setErros(err.campos);
      setErro(mensagemDeErro(err));
    }
  }

  async function excluir(u: Unidade) {
    if (!(await confirmar(`Descredenciar ${u.nome}? Agendamentos futuros serão cancelados e os beneficiários avisados.`, true))) return;
    try {
      const r = await api.delete<{ mensagem: string }>(`/api/unidades/${u.id}`);
      toast(r.mensagem);
      lista.recarregar();
    } catch (err) { toast(mensagemDeErro(err), true); }
  }

  const campo = (k: keyof Form, rotulo: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}, mascara?: (v: string) => string) => (
    <Campo id={`u-${k}`} rotulo={rotulo} erro={erros[k]}>
      <input id={`u-${k}`} value={String(f[k])} onChange={(e) => set(k, (mascara ? mascara(e.target.value) : e.target.value) as never)} aria-invalid={!!erros[k]} {...props} />
    </Campo>
  );

  return (
    <>
      {elemento}
      <TopoPagina titulo="Rede credenciada" descricao="Cadastre, edite e descredencie hospitais, clínicas e laboratórios."
        acoes={<button className="btn btn-primario" onClick={() => abrir()}>Cadastrar unidade</button>} />
      <div className="filtros">
        <div className="campo"><label htmlFor="q">Buscar</label><input id="q" type="search" value={filtro.q} onChange={(e) => { setFiltro({ ...filtro, q: e.target.value }); setPagina(1); }} placeholder="Nome, bairro ou cidade" /></div>
        <div className="campo"><label htmlFor="tipo">Tipo</label>
          <select id="tipo" value={filtro.tipo} onChange={(e) => { setFiltro({ ...filtro, tipo: e.target.value }); setPagina(1); }}>
            <option value="">Todos</option>{Object.entries(ROTULOS.tipoUnidade).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
        <div className="campo"><label htmlFor="nivel">Nível máximo</label>
          <select id="nivel" value={filtro.nivel_max} onChange={(e) => { setFiltro({ ...filtro, nivel_max: e.target.value }); setPagina(1); }}>
            <option value="">Todos</option><option value="1">Básico</option><option value="2">Até Intermediário</option><option value="3">Até Premium</option>
          </select></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? <Vazio titulo="Nenhuma unidade encontrada" /> : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Unidade</th><th>Tipo</th><th>Nível</th><th>Cidade</th><th>Serviços</th><th>Situação</th><th /></tr></thead>
              <tbody>
                {lista.dados?.itens.map((u) => (
                  <tr key={u.id}>
                    <td><strong>{u.nome}</strong><div className="texto-pequeno texto-fraco">CNPJ {mascaraCnpj(u.cnpj)}</div></td>
                    <td>{ROTULOS.tipoUnidade[u.tipo]}{u.pronto_socorro_24h && <div className="texto-pequeno">PS 24h</div>}</td>
                    <td><SeloNivel nivel={u.nivel_rede} /></td>
                    <td>{u.bairro}, {u.cidade}</td>
                    <td className="numero">{u.servicos.length}</td>
                    <td>{u.ativo ? <span className="selo selo-ok">Ativa</span> : <span className="selo">Descredenciada</span>}</td>
                    <td className="acoes">
                      <button className="btn btn-secundario btn-pequeno" onClick={() => abrir(u)}>Editar</button>{" "}
                      {u.ativo && <button className="btn btn-perigo btn-pequeno" onClick={() => excluir(u)}>Descredenciar</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {lista.dados && <Paginacao pagina={pagina} total={lista.dados.total} porPagina={15} mudar={setPagina} />}
      </section>

      <Modal titulo={editando === "novo" ? "Cadastrar unidade" : "Editar unidade"} aberto={editando !== null} aoFechar={() => setEditando(null)} largura={820}>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={salvar} noValidate>
          {campo("nome", "Nome")}
          <div className="grade-form">
            <Campo id="u-tipo" rotulo="Tipo"><select id="u-tipo" value={f.tipo} onChange={(e) => set("tipo", e.target.value as TipoUnidade)}>
              {Object.entries(ROTULOS.tipoUnidade).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></Campo>
            {campo("cnpj", "CNPJ", { inputMode: "numeric" }, mascaraCnpj)}
            <Campo id="u-nivel" rotulo="Nível de rede" dica="Plano mínimo para acessar."><select id="u-nivel" value={f.nivel_rede} onChange={(e) => set("nivel_rede", Number(e.target.value))}>
              <option value={1}>1 – Básico</option><option value={2}>2 – Intermediário</option><option value={3}>3 – Premium</option></select></Campo>
          </div>
          <Campo id="u-descricao" rotulo="Descrição"><textarea id="u-descricao" maxLength={1000} value={f.descricao} onChange={(e) => set("descricao", e.target.value)} /></Campo>
          <div className="grade-form">{campo("endereco", "Endereço")}{campo("bairro", "Bairro")}</div>
          <div className="grade-form">
            {campo("cidade", "Cidade")}
            <Campo id="u-uf" rotulo="UF"><select id="u-uf" value={f.uf} onChange={(e) => set("uf", e.target.value)}>{UFS.map((u) => <option key={u}>{u}</option>)}</select></Campo>
            {campo("cep", "CEP", { inputMode: "numeric" }, mascaraCep)}
          </div>
          <div className="grade-form">{campo("latitude", "Latitude", { inputMode: "decimal" })}{campo("longitude", "Longitude", { inputMode: "decimal" })}</div>
          <div className="grade-form">{campo("telefone", "Telefone", { inputMode: "tel" }, mascaraTelefone)}{campo("email", "E-mail", { type: "email" })}</div>
          <div className="grade-form">
            {campo("hora_abertura", "Abre às (h)", { type: "number", min: 0, max: 23 })}
            {campo("hora_fechamento", "Fecha às (h)", { type: "number", min: 1, max: 24 })}
            {campo("capacidade_por_horario", "Vagas por horário", { type: "number", min: 1, max: 50 })}
          </div>
          <label className="caixa-selecao"><input type="checkbox" checked={f.pronto_socorro_24h} onChange={(e) => set("pronto_socorro_24h", e.target.checked)} />
            Possui pronto-socorro 24h{erros.pronto_socorro_24h && <span className="erro-campo"> {erros.pronto_socorro_24h}</span>}</label>
          <label className="caixa-selecao"><input type="checkbox" checked={f.ativo} onChange={(e) => set("ativo", e.target.checked)} />Unidade ativa na rede</label>
          <div className="campo">
            <span className="rotulo" id="r-serv">Serviços oferecidos</span>
            <div className="chips" role="group" aria-labelledby="r-serv">
              {servicos.dados?.map((s) => (
                <button type="button" key={s.id} className="chip" aria-pressed={f.servico_ids.includes(s.id)}
                  onClick={() => set("servico_ids", f.servico_ids.includes(s.id) ? f.servico_ids.filter((x) => x !== s.id) : [...f.servico_ids, s.id])}>{s.nome}</button>
              ))}
            </div>
            {erros.servico_ids && <span className="erro-campo">{erros.servico_ids}</span>}
          </div>
          <div className="linha-acoes fim">
            <button type="button" className="btn btn-secundario" onClick={() => setEditando(null)}>Voltar</button>
            <button className="btn btn-primario">{editando === "novo" ? "Cadastrar unidade" : "Salvar alterações"}</button>
          </div>
        </form>
      </Modal>
    </>
  );
}
