import { useState, type FormEvent } from "react";
import { api, ApiError, mensagemDeErro } from "../../api";
import {
  Aviso, Campo, Carregando, ErroCarregar, Modal, Paginacao, TopoPagina, useConfirmar, useDados, useToast, Vazio,
} from "../../components/ui";
import { brl, dataHora, mascaraCnpj, ROTULOS, senhaForte } from "../../format";
import type { Empresa, LogAuditoria, Pagina, Perfil, Plano, Unidade, Usuario } from "../../types";
import ListaPlanos from "../../components/ListaPlanos";

/* ================================================================ planos */
const PLANO_VAZIO = { nome: "", nivel: 1, descricao: "", preco_mensal: "", limite_consultas_mes: "", limite_exames_mes: "",
  inclui_pronto_socorro: false, inclui_internacao: false, inclui_telemedicina: false, destaque: false, ativo: true };

export function PlanosAdmin() {
  const lista = useDados(() => api.get<Plano[]>("/api/planos", { incluir_inativos: true }));
  const [editando, setEditando] = useState<number | "novo" | null>(null);
  const [f, setF] = useState(PLANO_VAZIO);
  const [erro, setErro] = useState<string | null>(null);
  const [erros, setErros] = useState<Record<string, string>>({});
  const toast = useToast();
  const { confirmar, elemento } = useConfirmar();

  const abrir = (p?: Plano) => {
    setErro(null); setErros({});
    if (!p) { setF(PLANO_VAZIO); setEditando("novo"); return; }
    setF({ ...p, preco_mensal: String(p.preco_mensal), limite_consultas_mes: p.limite_consultas_mes?.toString() ?? "",
      limite_exames_mes: p.limite_exames_mes?.toString() ?? "" });
    setEditando(p.id);
  };

  async function salvar(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    const preco = Number(String(f.preco_mensal).replace(",", "."));
    if (f.nome.trim().length < 3) v.nome = "Informe o nome do plano.";
    if (f.descricao.trim().length < 10) v.descricao = "Descreva o plano (mínimo de 10 caracteres).";
    if (!preco || preco <= 0) v.preco_mensal = "Informe um preço maior que zero.";
    for (const k of ["limite_consultas_mes", "limite_exames_mes"] as const) {
      if (f[k] !== "" && (!/^\d+$/.test(String(f[k])) || Number(f[k]) > 100)) v[k] = "Número inteiro de 0 a 100, ou vazio para ilimitado.";
    }
    setErros(v);
    if (Object.keys(v).length) return;
    const corpo = { ...f, nivel: Number(f.nivel), preco_mensal: preco,
      limite_consultas_mes: f.limite_consultas_mes === "" ? null : Number(f.limite_consultas_mes),
      limite_exames_mes: f.limite_exames_mes === "" ? null : Number(f.limite_exames_mes) };
    try {
      if (editando === "novo") await api.post("/api/planos", corpo); else await api.put(`/api/planos/${editando}`, corpo);
      toast("Plano salvo.");
      setEditando(null);
      lista.recarregar();
    } catch (err) {
      if (err instanceof ApiError) setErros(err.campos);
      setErro(mensagemDeErro(err));
    }
  }

  async function excluir(p: Plano) {
    if (!(await confirmar(`Excluir o plano ${p.nome}? Se já houver assinaturas, ele apenas deixa de ser vendido.`, true))) return;
    try { toast((await api.delete<{ mensagem: string }>(`/api/planos/${p.id}`)).mensagem); lista.recarregar(); }
    catch (err) { toast(mensagemDeErro(err), true); }
  }

  return (
    <>
      {elemento}
      <TopoPagina titulo="Planos" descricao="Preços, limites mensais e coberturas. O nível define quais unidades da rede o plano acessa."
        acoes={<button className="btn btn-primario" onClick={() => abrir()}>Novo plano</button>} />
      {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
      {lista.carregando && !lista.dados ? <Carregando /> : (
        <ListaPlanos planos={lista.dados ?? []} acao={(p) => (
          <div className="linha-acoes">
            {!p.ativo && <span className="selo">Inativo</span>}
            <button className="btn btn-secundario btn-pequeno" onClick={() => abrir(p)}>Editar</button>
            <button className="btn btn-perigo btn-pequeno" onClick={() => excluir(p)}>Excluir</button>
          </div>
        )} />
      )}
      <Modal titulo={editando === "novo" ? "Novo plano" : "Editar plano"} aberto={editando !== null} aoFechar={() => setEditando(null)}>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={salvar} noValidate>
          <div className="grade-form">
            <Campo id="p-nome" rotulo="Nome" erro={erros.nome}><input id="p-nome" value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} /></Campo>
            <Campo id="p-nivel" rotulo="Nível de rede"><select id="p-nivel" value={f.nivel} onChange={(e) => setF({ ...f, nivel: Number(e.target.value) })}>
              <option value={1}>1</option><option value={2}>2</option><option value={3}>3</option></select></Campo>
            <Campo id="p-preco" rotulo="Preço mensal (R$)" erro={erros.preco_mensal}><input id="p-preco" inputMode="decimal" value={f.preco_mensal} onChange={(e) => setF({ ...f, preco_mensal: e.target.value })} /></Campo>
          </div>
          <Campo id="p-desc" rotulo="Descrição" erro={erros.descricao}><textarea id="p-desc" value={f.descricao} onChange={(e) => setF({ ...f, descricao: e.target.value })} /></Campo>
          <div className="grade-form">
            <Campo id="p-cons" rotulo="Consultas por mês" dica="Vazio = ilimitado" erro={erros.limite_consultas_mes}><input id="p-cons" inputMode="numeric" value={f.limite_consultas_mes} onChange={(e) => setF({ ...f, limite_consultas_mes: e.target.value })} /></Campo>
            <Campo id="p-exa" rotulo="Exames por mês" dica="Vazio = ilimitado" erro={erros.limite_exames_mes}><input id="p-exa" inputMode="numeric" value={f.limite_exames_mes} onChange={(e) => setF({ ...f, limite_exames_mes: e.target.value })} /></Campo>
          </div>
          {([["inclui_pronto_socorro", "Inclui pronto-socorro"], ["inclui_internacao", "Inclui internação"], ["inclui_telemedicina", "Inclui telemedicina"],
            ["destaque", "Destacar como mais escolhido"], ["ativo", "Disponível para contratação"]] as const).map(([k, r]) => (
            <label key={k} className="caixa-selecao"><input type="checkbox" checked={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.checked })} />{r}</label>
          ))}
          <div className="linha-acoes fim">
            <button type="button" className="btn btn-secundario" onClick={() => setEditando(null)}>Voltar</button>
            <button className="btn btn-primario">Salvar plano</button>
          </div>
        </form>
      </Modal>
    </>
  );
}

/* ================================================================ usuários */
export function UsuariosAdmin() {
  const [f, setF] = useState({ q: "", perfil: "", ativo: "" });
  const [pagina, setPagina] = useState(1);
  const lista = useDados(() => api.get<Pagina<Usuario>>("/api/admin/usuarios", { ...f, pagina, por_pagina: 20 }), [JSON.stringify(f), pagina]);
  const unidades = useDados(() => api.get<Pagina<Unidade>>("/api/unidades", { por_pagina: 100, ordenar: "nome" }));
  const [novo, setNovo] = useState(false);
  const [n, setN] = useState({ nome: "", email: "", senha: "", perfil: "PARCEIRO" as Perfil, unidade_id: "" });
  const [erro, setErro] = useState<string | null>(null);
  const toast = useToast();
  const { confirmar, elemento } = useConfirmar();

  async function criar(e: FormEvent) {
    e.preventDefault();
    if (!senhaForte(n.senha)) { setErro("A senha provisória deve ter 8+ caracteres, com letras e números."); return; }
    if (n.perfil === "PARCEIRO" && !n.unidade_id) { setErro("Selecione a unidade do parceiro."); return; }
    try {
      await api.post("/api/admin/usuarios", { ...n, unidade_id: n.unidade_id ? Number(n.unidade_id) : null });
      toast("Usuário criado. Ele deverá trocar a senha no primeiro acesso.");
      setNovo(false);
      setN({ nome: "", email: "", senha: "", perfil: "PARCEIRO", unidade_id: "" });
      lista.recarregar();
    } catch (err) { setErro(mensagemDeErro(err)); }
  }
  async function alternar(u: Usuario) {
    if (u.ativo && !(await confirmar(`Desativar ${u.nome}? A pessoa não conseguirá mais entrar.`, true))) return;
    try { await api.patch(`/api/admin/usuarios/${u.id}`, { ativo: !u.ativo }); toast(u.ativo ? "Usuário desativado." : "Usuário reativado."); lista.recarregar(); }
    catch (err) { toast(mensagemDeErro(err), true); }
  }
  const muda = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => { setF({ ...f, [k]: e.target.value }); setPagina(1); };

  return (
    <>
      {elemento}
      <TopoPagina titulo="Usuários" descricao="Beneficiários e empresas se cadastram pelo site. Aqui você cria administradores e acessos das unidades parceiras."
        acoes={<button className="btn btn-primario" onClick={() => { setNovo(true); setErro(null); }}>Criar acesso</button>} />
      <div className="filtros">
        <div className="campo"><label htmlFor="u-q">Buscar</label><input id="u-q" type="search" value={f.q} onChange={muda("q")} placeholder="Nome ou e-mail" /></div>
        <div className="campo"><label htmlFor="u-perfil">Perfil</label><select id="u-perfil" value={f.perfil} onChange={muda("perfil")}>
          <option value="">Todos</option>{Object.entries(ROTULOS.perfil).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></div>
        <div className="campo"><label htmlFor="u-ativo">Situação</label><select id="u-ativo" value={f.ativo} onChange={muda("ativo")}>
          <option value="">Todas</option><option value="true">Ativos</option><option value="false">Inativos</option></select></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? <Vazio titulo="Nenhum usuário encontrado" /> : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Nome</th><th>Perfil</th><th>Vínculo</th><th>Último acesso</th><th>Situação</th><th /></tr></thead>
              <tbody>
                {lista.dados?.itens.map((u) => (
                  <tr key={u.id}>
                    <td>{u.nome}<div className="texto-pequeno texto-fraco">{u.email}</div></td>
                    <td>{ROTULOS.perfil[u.perfil]}</td>
                    <td>{u.empresa_nome ?? u.unidade_nome ?? "-"}</td>
                    <td className="numero">{dataHora(u.ultimo_login_em)}</td>
                    <td>{u.ativo ? <span className="selo selo-ok">Ativo</span> : <span className="selo">Inativo</span>}</td>
                    <td className="acoes"><button className={`btn btn-pequeno ${u.ativo ? "btn-perigo" : "btn-secundario"}`} onClick={() => alternar(u)}>{u.ativo ? "Desativar" : "Reativar"}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {lista.dados && <Paginacao pagina={pagina} total={lista.dados.total} porPagina={20} mudar={setPagina} />}
      </section>
      <Modal titulo="Criar acesso" aberto={novo} aoFechar={() => setNovo(false)}>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={criar} noValidate>
          <Campo id="n-nome" rotulo="Nome"><input id="n-nome" value={n.nome} onChange={(e) => setN({ ...n, nome: e.target.value })} /></Campo>
          <div className="grade-form">
            <Campo id="n-email" rotulo="E-mail"><input id="n-email" type="email" value={n.email} onChange={(e) => setN({ ...n, email: e.target.value })} /></Campo>
            <Campo id="n-senha" rotulo="Senha provisória"><input id="n-senha" value={n.senha} onChange={(e) => setN({ ...n, senha: e.target.value })} /></Campo>
          </div>
          <div className="grade-form">
            <Campo id="n-perfil" rotulo="Perfil"><select id="n-perfil" value={n.perfil} onChange={(e) => setN({ ...n, perfil: e.target.value as Perfil })}>
              <option value="PARCEIRO">Unidade parceira</option><option value="ADMIN">Administrador</option></select></Campo>
            {n.perfil === "PARCEIRO" && (
              <Campo id="n-unidade" rotulo="Unidade"><select id="n-unidade" value={n.unidade_id} onChange={(e) => setN({ ...n, unidade_id: e.target.value })}>
                <option value="">Selecione</option>{unidades.dados?.itens.map((u) => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></Campo>
            )}
          </div>
          <div className="linha-acoes fim">
            <button type="button" className="btn btn-secundario" onClick={() => setNovo(false)}>Voltar</button>
            <button className="btn btn-primario">Criar acesso</button>
          </div>
        </form>
      </Modal>
    </>
  );
}

/* ================================================================ empresas */
export function EmpresasAdmin() {
  const [q, setQ] = useState("");
  const lista = useDados(() => api.get<Empresa[]>("/api/admin/empresas", { q }), [q]);
  return (
    <>
      <TopoPagina titulo="Empresas clientes" descricao="Contratos corporativos ativos e colaboradores vinculados." />
      <div className="filtros"><div className="campo" style={{ maxWidth: 360 }}><label htmlFor="e-q">Buscar</label>
        <input id="e-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nome fantasia" /></div></div>
      <section className="painel">
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.length === 0 ? <Vazio titulo="Nenhuma empresa encontrada" /> : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Empresa</th><th>Plano</th><th>Colaboradores (ativos/total)</th><th>Desconto</th><th>Mensal estimado</th></tr></thead>
              <tbody>
                {lista.dados?.map((e) => (
                  <tr key={e.id}>
                    <td><strong>{e.nome_fantasia}</strong><div className="texto-pequeno texto-fraco">{e.razao_social}, {mascaraCnpj(e.cnpj)}</div></td>
                    <td>{e.plano?.nome ?? "-"}</td>
                    <td className="numero">{e.colaboradores_ativos} / {e.colaboradores_total}</td>
                    <td className="numero">{e.desconto_percentual}%</td>
                    <td className="numero">{brl(e.valor_mensal_estimado)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

/* ================================================================ logs */
export function LogsAdmin() {
  const [f, setF] = useState({ q: "", acao: "", inicio: "", fim: "" });
  const [pagina, setPagina] = useState(1);
  const acoes = useDados(() => api.get<string[]>("/api/admin/logs/acoes"));
  const lista = useDados(() => api.get<Pagina<LogAuditoria>>("/api/admin/logs", { ...f, pagina, por_pagina: 30 }), [JSON.stringify(f), pagina]);
  const muda = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => { setF({ ...f, [k]: e.target.value }); setPagina(1); };
  return (
    <>
      <TopoPagina titulo="Logs de auditoria" descricao="Histórico das operações realizadas no sistema. Dados sensíveis nunca são registrados." />
      <div className="filtros">
        <div className="campo"><label htmlFor="l-q">Buscar</label><input id="l-q" type="search" value={f.q} onChange={muda("q")} placeholder="Ação, entidade ou usuário" /></div>
        <div className="campo"><label htmlFor="l-acao">Ação</label><select id="l-acao" value={f.acao} onChange={muda("acao")}>
          <option value="">Todas</option>{acoes.dados?.map((a) => <option key={a}>{a}</option>)}</select></div>
        <div className="campo"><label htmlFor="l-ini">De</label><input id="l-ini" type="date" value={f.inicio} onChange={muda("inicio")} /></div>
        <div className="campo"><label htmlFor="l-fim">Até</label><input id="l-fim" type="date" value={f.fim} onChange={muda("fim")} /></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? <Vazio titulo="Nenhum registro" /> : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Data/hora</th><th>Usuário</th><th>Ação</th><th>Entidade</th><th>Detalhes</th><th>IP</th></tr></thead>
              <tbody>
                {lista.dados?.itens.map((l) => (
                  <tr key={l.id}>
                    <td className="numero" style={{ whiteSpace: "nowrap" }}>{dataHora(l.criado_em)}</td>
                    <td>{l.usuario_nome ?? "Sistema"}</td>
                    <td><code>{l.acao}</code></td>
                    <td>{l.entidade ?? "-"}{l.entidade_id ? ` #${l.entidade_id}` : ""}</td>
                    <td className="texto-pequeno" style={{ maxWidth: 320, wordBreak: "break-word" }}>{l.detalhes === "{}" ? "" : l.detalhes}</td>
                    <td className="texto-pequeno">{l.ip ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {lista.dados && <Paginacao pagina={pagina} total={lista.dados.total} porPagina={30} mudar={setPagina} />}
      </section>
    </>
  );
}

/* ================================================================ comunicados */
export function ComunicadosAdmin() {
  const [f, setF] = useState({ titulo: "", mensagem: "", perfil: "", link: "" });
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (f.titulo.trim().length < 3 || f.mensagem.trim().length < 5) { setErro("Preencha o título (3+ caracteres) e a mensagem (5+ caracteres)."); return; }
    try {
      const r = await api.post<{ mensagem: string }>("/api/admin/notificacoes", { ...f, perfil: f.perfil || null, link: f.link || null });
      setOk(r.mensagem); setErro(null); setF({ titulo: "", mensagem: "", perfil: "", link: "" });
    } catch (err) { setErro(mensagemDeErro(err)); setOk(null); }
  }
  return (
    <>
      <TopoPagina titulo="Comunicados" descricao="Envie novidades da rede para os usuários. Elas aparecem nas notificações do aplicativo." />
      <section className="painel" style={{ maxWidth: 680 }}>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        {ok && <Aviso tipo="ok">{ok}</Aviso>}
        <form onSubmit={enviar} noValidate>
          <Campo id="c-titulo" rotulo="Título"><input id="c-titulo" maxLength={120} value={f.titulo} onChange={(e) => setF({ ...f, titulo: e.target.value })} /></Campo>
          <Campo id="c-msg" rotulo="Mensagem"><textarea id="c-msg" maxLength={1000} value={f.mensagem} onChange={(e) => setF({ ...f, mensagem: e.target.value })} /></Campo>
          <div className="grade-form">
            <Campo id="c-perfil" rotulo="Destinatários"><select id="c-perfil" value={f.perfil} onChange={(e) => setF({ ...f, perfil: e.target.value })}>
              <option value="">Todos os usuários</option>{Object.entries(ROTULOS.perfil).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></Campo>
            <Campo id="c-link" rotulo="Link no app (opcional)" dica="Ex.: /app/rede"><input id="c-link" value={f.link} onChange={(e) => setF({ ...f, link: e.target.value })} /></Campo>
          </div>
          <button className="btn btn-primario">Enviar comunicado</button>
        </form>
      </section>
    </>
  );
}
