import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, mensagemDeErro } from "../../api";
import {
  Aviso, Campo, Carregando, ErroCarregar, Estrelas, Indicador, SeloStatus, TopoPagina, useConfirmar, useDados, useToast, Vazio,
} from "../../components/ui";
import { hora, isoLocal, relativo, ROTULOS } from "../../format";
import type { Agendamento, Avaliacao, Pagina, TipoUtilizacao, Utilizacao } from "../../types";

interface DashParceiro {
  unidade: { id: number; nome: string; tipo: string; nivel_rede: number };
  kpis: { agendamentos_hoje: number; pendentes_hoje: number; atendimentos_mes: number; nota_media: number | null; total_avaliacoes: number; taxa_faltas: number };
  agenda_hoje: Agendamento[];
  graficos: { dias: string[]; atendimentos_por_dia: number[]; servicos_mais_procurados: { servico: string; total: number }[] };
}

export function InicioParceiro() {
  const d = useDados(() => api.get<DashParceiro>("/api/dashboard"));
  if (d.carregando && !d.dados) return <Carregando />;
  if (d.erro) return <ErroCarregar erro={d.erro} tentar={d.recarregar} />;
  const x = d.dados!;
  const serie = x.graficos.dias.map((dia, i) => ({ dia, total: x.graficos.atendimentos_por_dia[i] }));
  return (
    <>
      <TopoPagina titulo={x.unidade.nome} descricao="Painel da unidade credenciada"
        acoes={<Link className="btn btn-primario" to="/app/parceiro/checkin">Fazer check-in</Link>} />
      <div className="indicadores">
        <Indicador valor={x.kpis.agendamentos_hoje} nome={`Agendamentos hoje (${x.kpis.pendentes_hoje} a atender)`} />
        <Indicador valor={x.kpis.atendimentos_mes} nome="Atendimentos neste mês" />
        <Indicador valor={x.kpis.nota_media?.toFixed(2).replace(".", ",") ?? "-"} nome={`Nota média (${x.kpis.total_avaliacoes} avaliações)`} />
        <Indicador valor={`${x.kpis.taxa_faltas.toFixed(1).replace(".", ",")}%`} nome="Faltas (90 dias)" />
      </div>
      <div className="grade grade-2">
        <section className="painel">
          <div className="painel-titulo"><h2>Agenda de hoje</h2><Link to="/app/parceiro/agenda">Agenda completa</Link></div>
          {x.agenda_hoje.length === 0 ? <Vazio titulo="Sem agendamentos hoje" /> : (
            <ul className="lista">
              {x.agenda_hoje.map((a) => (
                <li key={a.id}>
                  <strong className="numero" style={{ minWidth: 50 }}>{hora(a.data_hora)}</strong>
                  <div className="principal"><strong>{a.usuario_nome}</strong><span className="texto-pequeno texto-fraco">{a.servico_nome}</span></div>
                  <SeloStatus status={a.status} />
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="painel">
          <h2>Atendimentos nos últimos 14 dias</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={serie}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#dbe3e0" />
                <XAxis dataKey="dia" tickLine={false} axisLine={false} interval={1} />
                <YAxis allowDecimals={false} width={30} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [v, "Atendimentos"]} />
                <Bar dataKey="total" fill="#6a3d99" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          {x.graficos.servicos_mais_procurados.length > 0 && (
            <p className="texto-pequeno texto-fraco">Mais procurados: {x.graficos.servicos_mais_procurados.map((s) => `${s.servico} (${s.total})`).join(", ")}.</p>
          )}
        </section>
      </div>
    </>
  );
}

export function AgendaParceiro() {
  const [dia, setDia] = useState(isoLocal(new Date()));
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const lista = useDados(() => api.get<Pagina<Agendamento>>("/api/parceiro/agenda", { data: dia, status, q }), [dia, status, q]);
  const toast = useToast();
  const { confirmar, elemento } = useConfirmar();
  const agora = Date.now();

  async function concluir(a: Agendamento, novo: "REALIZADO" | "FALTOU") {
    try {
      await api.post(`/api/parceiro/agendamentos/${a.id}/concluir`, { status: novo });
      toast(novo === "REALIZADO" ? `Atendimento de ${a.usuario_nome} registrado.` : `Falta de ${a.usuario_nome} registrada.`);
      lista.recarregar();
    } catch (e) { toast(mensagemDeErro(e), true); }
  }
  async function cancelar(a: Agendamento) {
    if (!(await confirmar(`Cancelar o agendamento de ${a.usuario_nome} às ${hora(a.data_hora)}? O beneficiário será notificado.`, true))) return;
    try {
      await api.post(`/api/parceiro/agendamentos/${a.id}/cancelar`);
      toast("Agendamento cancelado e beneficiário notificado.");
      lista.recarregar();
    } catch (e) { toast(mensagemDeErro(e), true); }
  }

  return (
    <>
      {elemento}
      <TopoPagina titulo="Agenda" descricao="Registre a presença ou a falta a partir do horário agendado." />
      <div className="filtros">
        <div className="campo" style={{ maxWidth: 200 }}><label htmlFor="a-dia">Dia</label><input id="a-dia" type="date" value={dia} onChange={(e) => setDia(e.target.value)} /></div>
        <div className="campo" style={{ maxWidth: 220 }}><label htmlFor="a-status">Situação</label>
          <select id="a-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS.agendamento).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
        <div className="campo"><label htmlFor="a-q">Beneficiário</label><input id="a-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nome" /></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? <Vazio titulo="Nenhum agendamento neste dia" /> : (
          <ul className="lista">
            {lista.dados?.itens.map((a) => {
              const podeFinalizar = a.status === "AGENDADO" && new Date(a.data_hora).getTime() <= agora + 30 * 60000;
              return (
                <li key={a.id} style={{ flexWrap: "wrap" }}>
                  <strong className="numero" style={{ minWidth: 50, fontSize: "1.1rem" }}>{hora(a.data_hora)}</strong>
                  <div className="principal"><strong>{a.usuario_nome}</strong><span className="texto-pequeno texto-fraco">{a.servico_nome}{a.observacoes ? `. Obs.: ${a.observacoes}` : ""}</span></div>
                  <div className="linha-acoes">
                    <SeloStatus status={a.status} />
                    {podeFinalizar && <>
                      <button className="btn btn-primario btn-pequeno" onClick={() => concluir(a, "REALIZADO")}>Compareceu</button>
                      <button className="btn btn-secundario btn-pequeno" onClick={() => concluir(a, "FALTOU")}>Faltou</button>
                    </>}
                    {a.status === "AGENDADO" && <button className="btn btn-perigo btn-pequeno" onClick={() => cancelar(a)}>Cancelar</button>}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </>
  );
}

interface Validacao { valida: boolean; motivo: string; titular?: string; numero?: string; plano?: string; cobre_esta_unidade?: boolean | null }

export function Checkin() {
  const [codigo, setCodigo] = useState("");
  const [validacao, setValidacao] = useState<Validacao | null>(null);
  const [tipo, setTipo] = useState<TipoUtilizacao>("CONSULTA");
  const [descricao, setDescricao] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [registrado, setRegistrado] = useState<Utilizacao | null>(null);
  const recentes = useDados(() => api.get<Utilizacao[]>("/api/parceiro/atendimentos", { inicio: isoLocal(new Date()) }));

  async function validar(e: FormEvent) {
    e.preventDefault();
    setErro(null);
    setRegistrado(null);
    if (codigo.trim().length < 6) { setErro("Informe o número da carteirinha ou cole o código do QR Code."); return; }
    try {
      setValidacao(await api.post<Validacao>("/api/parceiro/validar-carteirinha", { codigo: codigo.trim() }));
    } catch (err) { setErro(mensagemDeErro(err)); }
  }

  async function registrar() {
    setErro(null);
    try {
      const r = await api.post<Utilizacao>("/api/parceiro/checkin", {
        codigo: codigo.trim(), tipo, descricao: descricao.trim() || ROTULOS.utilizacao[tipo],
      });
      setRegistrado(r);
      setValidacao(null);
      setCodigo("");
      setDescricao("");
      recentes.recarregar();
    } catch (err) { setErro(mensagemDeErro(err)); }
  }

  return (
    <>
      <TopoPagina titulo="Check-in" descricao="Valide a carteirinha digital e registre o atendimento presencial." />
      <div className="grade grade-2">
        <section className="painel">
          <form onSubmit={validar} noValidate>
            <Campo id="codigo" rotulo="Carteirinha" dica="Digite o número (ex.: FEV0000000000003) ou cole o código lido do QR Code.">
              <input id="codigo" value={codigo} autoComplete="off" onChange={(e) => { setCodigo(e.target.value); setValidacao(null); }} />
            </Campo>
            <button className="btn btn-primario">Validar carteirinha</button>
          </form>
          {erro && <div style={{ marginTop: "1rem" }}><Aviso tipo="erro">{erro}</Aviso></div>}
          {registrado && <div style={{ marginTop: "1rem" }}><Aviso tipo="ok">Atendimento de {registrado.usuario_nome} registrado ({ROTULOS.utilizacao[registrado.tipo]}).</Aviso></div>}
          {validacao && (
            <div style={{ marginTop: "1rem" }}>
              <Aviso tipo={validacao.valida ? "ok" : "erro"}>
                <strong>{validacao.motivo}</strong>
                {validacao.titular && <p style={{ margin: "0.3rem 0 0" }}>{validacao.titular}{validacao.plano ? `, plano ${validacao.plano}` : ""}</p>}
              </Aviso>
              {validacao.valida && (
                <>
                  <Campo id="tipo" rotulo="Tipo de atendimento" dica={tipo === "PRONTO_SOCORRO" ? "Não exige agendamento; o plano precisa incluir pronto-socorro." : "Confirma o agendamento de hoje do beneficiário nesta unidade."}>
                    <select id="tipo" value={tipo} onChange={(e) => setTipo(e.target.value as TipoUtilizacao)}>
                      {Object.entries(ROTULOS.utilizacao).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
                    </select>
                  </Campo>
                  <Campo id="descricao" rotulo="Descrição (opcional)">
                    <input id="descricao" maxLength={160} value={descricao} onChange={(e) => setDescricao(e.target.value)} placeholder="Ex.: consulta de retorno" />
                  </Campo>
                  <button className="btn btn-destaque" onClick={registrar}>Registrar atendimento</button>
                </>
              )}
            </div>
          )}
        </section>
        <section className="painel">
          <h2>Atendimentos de hoje</h2>
          {recentes.dados?.length === 0 && <p className="texto-fraco">Nenhum atendimento registrado hoje.</p>}
          <ul className="lista">
            {recentes.dados?.map((u) => (
              <li key={u.id}><strong className="numero">{hora(u.data)}</strong><div className="principal">{u.usuario_nome}<span className="texto-pequeno texto-fraco" style={{ display: "block" }}>{ROTULOS.utilizacao[u.tipo]}, {u.descricao}</span></div></li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

export function AvaliacoesParceiro() {
  const [nota, setNota] = useState("");
  const lista = useDados(() => api.get<Avaliacao[]>("/api/parceiro/avaliacoes", { nota }), [nota]);
  const media = lista.dados && lista.dados.length ? lista.dados.reduce((s, a) => s + a.nota, 0) / lista.dados.length : null;
  return (
    <>
      <TopoPagina titulo="Avaliações" descricao="O que os beneficiários dizem sobre o atendimento da unidade." acoes={<Estrelas nota={media} total={lista.dados?.length} />} />
      <div className="filtros">
        <div className="campo" style={{ maxWidth: 220 }}><label htmlFor="nota">Nota</label>
          <select id="nota" value={nota} onChange={(e) => setNota(e.target.value)}>
            <option value="">Todas</option>
            {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} estrela{n > 1 ? "s" : ""}</option>)}
          </select></div>
      </div>
      <section className="painel">
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.length === 0 ? <Vazio titulo="Nenhuma avaliação com esse filtro" /> : (
          <ul className="lista">
            {lista.dados?.map((a) => (
              <li key={a.id} style={{ alignItems: "flex-start" }}>
                <span className="estrelas" aria-label={`Nota ${a.nota}`}>{"★".repeat(a.nota)}{"☆".repeat(5 - a.nota)}</span>
                <div className="principal">
                  {a.comentario ? <p style={{ margin: 0 }}>{a.comentario}</p> : <span className="texto-fraco">Sem comentário</span>}
                  <span className="texto-pequeno texto-fraco">{a.usuario_nome}{a.servico_nome ? `, ${a.servico_nome}` : ""}, {relativo(a.criado_em)}</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
