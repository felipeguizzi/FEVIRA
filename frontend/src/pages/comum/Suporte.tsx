import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import * as I from "../../components/Icones";
import { Aviso, Campo, Carregando, ErroCarregar, Modal, SeloStatus, TopoPagina, useDados, useToast, Vazio } from "../../components/ui";
import { dataHora, relativo, ROTULOS } from "../../format";
import type { Ticket } from "../../types";

const CATEGORIAS = ["Geral", "Plano", "Pagamento", "Agendamento", "Carteirinha", "Rede", "Privacidade"];

/** Lista de chamados (usuário vê os seus; admin vê todos). */
export function Suporte() {
  const { usuario } = useAuth();
  const admin = usuario?.perfil === "ADMIN";
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const lista = useDados(() => api.get<Ticket[]>("/api/suporte/tickets", { status, q }), [status, q]);
  const [novo, setNovo] = useState(false);
  const [f, setF] = useState({ assunto: "", categoria: "Geral", mensagem: "" });
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const toast = useToast();

  async function abrir(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.assunto.trim().length < 5) v.assunto = "Descreva o assunto em pelo menos 5 caracteres.";
    if (f.mensagem.trim().length < 5) v.mensagem = "Escreva sua mensagem (mínimo de 5 caracteres).";
    setErros(v);
    if (Object.keys(v).length) return;
    try {
      await api.post("/api/suporte/tickets", f);
      toast("Chamado aberto. Você será notificado quando houver resposta.");
      setNovo(false);
      setF({ assunto: "", categoria: "Geral", mensagem: "" });
      lista.recarregar();
    } catch (err) {
      if (err instanceof ApiError) setErros(err.campos);
      setErro(mensagemDeErro(err));
    }
  }

  return (
    <>
      <TopoPagina titulo={admin ? "Chamados de suporte" : "Suporte"}
        descricao={admin ? "Responda os chamados dos usuários." : "Fale com a equipe do Fevira. Para dúvidas rápidas, experimente o assistente virtual."}
        acoes={!admin && <button className="btn btn-primario" onClick={() => { setNovo(true); setErro(null); }}>Abrir chamado</button>} />
      <div className="filtros">
        <div className="campo" style={{ maxWidth: 240 }}><label htmlFor="t-status">Situação</label>
          <select id="t-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS.ticket).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
        {admin && <div className="campo"><label htmlFor="t-q">Buscar</label><input id="t-q" type="search" placeholder="Assunto ou nome" value={q} onChange={(e) => setQ(e.target.value)} /></div>}
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.length === 0 ? (
          <Vazio titulo="Nenhum chamado">{admin ? "Não há chamados com esses filtros." : "Quando precisar, abra um chamado e acompanhe as respostas por aqui."}</Vazio>
        ) : (
          <ul className="lista">
            {lista.dados?.map((t) => (
              <li key={t.id}>
                <div className="principal">
                  <Link to={`/app/suporte/${t.id}`}><strong>#{t.id} {t.assunto}</strong></Link>
                  <span className="texto-pequeno texto-fraco">{t.categoria}{admin ? `, ${t.usuario_nome}` : ""}, atualizado {relativo(t.atualizado_em)}</span>
                </div>
                <SeloStatus status={t.status} />
              </li>
            ))}
          </ul>
        )}
      </section>
      <Modal titulo="Abrir chamado" aberto={novo} aoFechar={() => setNovo(false)}>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <form onSubmit={abrir} noValidate>
          <Campo id="assunto" rotulo="Assunto" erro={erros.assunto}>
            <input id="assunto" maxLength={120} value={f.assunto} onChange={(e) => setF({ ...f, assunto: e.target.value })} />
          </Campo>
          <Campo id="categoria" rotulo="Categoria">
            <select id="categoria" value={f.categoria} onChange={(e) => setF({ ...f, categoria: e.target.value })}>
              {CATEGORIAS.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Campo>
          <Campo id="mensagem" rotulo="Mensagem" erro={erros.mensagem}>
            <textarea id="mensagem" maxLength={2000} value={f.mensagem} onChange={(e) => setF({ ...f, mensagem: e.target.value })} />
          </Campo>
          <div className="linha-acoes fim">
            <button type="button" className="btn btn-secundario" onClick={() => setNovo(false)}>Voltar</button>
            <button className="btn btn-primario">Abrir chamado</button>
          </div>
        </form>
      </Modal>
    </>
  );
}

/** Conversa de um chamado. */
export function TicketDetalhe() {
  const { id } = useParams();
  const { usuario } = useAuth();
  const admin = usuario?.perfil === "ADMIN";
  const t = useDados(() => api.get<Ticket>(`/api/suporte/tickets/${id}`), [id]);
  const [texto, setTexto] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  async function responder(e: FormEvent) {
    e.preventDefault();
    if (!texto.trim()) { setErro("Escreva uma mensagem."); return; }
    try {
      t.setDados(await api.post<Ticket>(`/api/suporte/tickets/${id}/mensagens`, { texto }));
      setTexto("");
      setErro(null);
    } catch (err) { setErro(mensagemDeErro(err)); }
  }
  async function mudarStatus(status: string) {
    try { t.setDados(await api.patch<Ticket>(`/api/suporte/tickets/${id}`, { status })); } catch (err) { setErro(mensagemDeErro(err)); }
  }

  if (t.carregando && !t.dados) return <Carregando />;
  if (t.erro) return <ErroCarregar erro={t.erro} tentar={t.recarregar} />;
  const d = t.dados!;
  return (
    <>
      <Link className="voltar" to="/app/suporte"><I.Seta width={16} /> Chamados</Link>
      <TopoPagina titulo={`#${d.id} ${d.assunto}`} descricao={`${d.categoria}, aberto por ${d.usuario_nome} em ${dataHora(d.criado_em)}`}
        acoes={<>
          <SeloStatus status={d.status} />
          {admin && d.status !== "RESOLVIDO" && <button className="btn btn-secundario btn-pequeno" onClick={() => mudarStatus("RESOLVIDO")}>Marcar como resolvido</button>}
        </>} />
      <section className="painel">
        <div className="mensagens-ticket">
          {d.mensagens.map((m) => (
            <article key={m.id} className={`mensagem-ticket${m.autor_perfil === "ADMIN" ? " equipe" : ""}`}>
              <header><strong>{m.autor_perfil === "ADMIN" ? "Equipe Fevira" : m.autor_nome}</strong><span>{dataHora(m.criado_em)}</span></header>
              <p style={{ whiteSpace: "pre-line", margin: 0 }}>{m.texto}</p>
            </article>
          ))}
        </div>
        <form onSubmit={responder} style={{ marginTop: "1rem" }}>
          {erro && <Aviso tipo="erro">{erro}</Aviso>}
          {d.status === "RESOLVIDO" && !admin && <p className="texto-pequeno texto-fraco">Este chamado foi resolvido. Se enviar uma nova mensagem, ele será reaberto.</p>}
          <Campo id="resposta" rotulo={admin ? "Resposta" : "Nova mensagem"}>
            <textarea id="resposta" maxLength={2000} value={texto} onChange={(e) => setTexto(e.target.value)} />
          </Campo>
          <button className="btn btn-primario">Enviar</button>
        </form>
      </section>
    </>
  );
}
