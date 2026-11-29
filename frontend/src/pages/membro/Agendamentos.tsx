import { useState } from "react";
import { Link } from "react-router-dom";
import { api, mensagemDeErro } from "../../api";
import { Aviso, Campo, Carregando, ErroCarregar, Modal, Paginacao, SeloStatus, TopoPagina, useConfirmar, useDados, useToast, Vazio } from "../../components/ui";
import { dataHora, diaSemana, hora, ROTULOS } from "../../format";
import type { Agendamento, Pagina } from "../../types";

/** Meus agendamentos: futuros e passados, cancelamento e avaliação (UC04 / UC07). */
export default function Agendamentos() {
  const [aba, setAba] = useState<"futuros" | "passados">("futuros");
  const [status, setStatus] = useState("");
  const [pagina, setPagina] = useState(1);
  const lista = useDados(() => api.get<Pagina<Agendamento>>("/api/agendamentos", { periodo: aba, status, pagina, por_pagina: 10 }),
    [aba, status, pagina]);
  const toast = useToast();
  const { confirmar, elemento } = useConfirmar();
  const [avaliando, setAvaliando] = useState<Agendamento | null>(null);
  const [nota, setNota] = useState(0);
  const [comentario, setComentario] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  async function cancelar(ag: Agendamento) {
    if (!(await confirmar(`Cancelar ${ag.servico_nome} em ${ag.unidade_nome} (${dataHora(ag.data_hora)})? A cota do mês será devolvida.`, true))) return;
    try {
      await api.post(`/api/agendamentos/${ag.id}/cancelar`);
      toast("Agendamento cancelado.");
      lista.recarregar();
    } catch (e) { toast(mensagemDeErro(e), true); }
  }

  async function enviarAvaliacao() {
    if (!avaliando) return;
    if (nota < 1) { setErro("Escolha uma nota de 1 a 5 estrelas."); return; }
    try {
      await api.post("/api/avaliacoes", { agendamento_id: avaliando.id, nota, comentario });
      toast("Obrigado pela avaliação!");
      setAvaliando(null);
      lista.recarregar();
    } catch (e) { setErro(mensagemDeErro(e)); }
  }

  const abrirAvaliacao = (ag: Agendamento) => { setAvaliando(ag); setNota(0); setComentario(""); setErro(null); };

  return (
    <>
      {elemento}
      <TopoPagina titulo="Agendamentos" descricao="Cancele com pelo menos 2 horas de antecedência para não perder a cota do mês."
        acoes={<Link className="btn btn-primario" to="/app/rede">Novo agendamento</Link>} />
      <div className="abas" role="tablist">
        <button role="tab" aria-selected={aba === "futuros"} onClick={() => { setAba("futuros"); setPagina(1); }}>Próximos</button>
        <button role="tab" aria-selected={aba === "passados"} onClick={() => { setAba("passados"); setPagina(1); }}>Anteriores</button>
      </div>
      <div className="filtros">
        <div className="campo" style={{ maxWidth: 260 }}>
          <label htmlFor="status">Situação</label>
          <select id="status" value={status} onChange={(e) => { setStatus(e.target.value); setPagina(1); }}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS.agendamento).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? (
          <Vazio titulo={aba === "futuros" ? "Nenhum agendamento futuro" : "Nenhum atendimento anterior"}
            acao={aba === "futuros" && <Link className="btn btn-secundario" to="/app/rede">Buscar unidade</Link>}>
            {aba === "futuros" ? "Encontre uma unidade da rede e escolha um horário." : "Seus atendimentos realizados aparecem aqui."}
          </Vazio>
        ) : (
          <ul className="lista">
            {lista.dados?.itens.map((ag) => (
              <li key={ag.id} style={{ flexWrap: "wrap" }}>
                <div style={{ minWidth: 92 }}>
                  <strong className="numero" style={{ fontSize: "1.2rem" }}>{hora(ag.data_hora)}</strong>
                  <div className="texto-pequeno texto-fraco">{diaSemana(ag.data_hora)}</div>
                </div>
                <div className="principal">
                  <strong>{ag.servico_nome}</strong>
                  <Link to={`/app/unidades/${ag.unidade_id}`}>{ag.unidade_nome}</Link>
                  <div className="texto-pequeno texto-fraco">{ag.unidade_endereco}</div>
                  {ag.observacoes && <div className="texto-pequeno">Obs.: {ag.observacoes}</div>}
                </div>
                <div className="linha-acoes">
                  <SeloStatus status={ag.status} />
                  {ag.pode_cancelar && <button className="btn btn-perigo btn-pequeno" onClick={() => cancelar(ag)}>Cancelar</button>}
                  {ag.status === "AGENDADO" && !ag.pode_cancelar && <span className="texto-pequeno texto-fraco">Prazo de cancelamento encerrado</span>}
                  {ag.pode_avaliar && <button className="btn btn-destaque btn-pequeno" onClick={() => abrirAvaliacao(ag)}>Avaliar</button>}
                  {ag.avaliado && <span className="selo selo-ok">Avaliado</span>}
                </div>
              </li>
            ))}
          </ul>
        )}
        {lista.dados && <Paginacao pagina={pagina} total={lista.dados.total} porPagina={10} mudar={setPagina} />}
      </section>

      <Modal titulo="Avaliar atendimento" aberto={!!avaliando} aoFechar={() => setAvaliando(null)} largura={480}>
        <p>{avaliando?.servico_nome} em {avaliando?.unidade_nome}</p>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <div className="rotulo" id="rotulo-nota">Nota</div>
        <div className="chips" role="radiogroup" aria-labelledby="rotulo-nota" style={{ margin: "0.4rem 0 1rem" }}>
          {[1, 2, 3, 4, 5].map((n) => (
            <button key={n} type="button" className="chip" role="radio" aria-checked={nota === n} aria-pressed={nota >= n}
              onClick={() => setNota(n)} aria-label={`${n} estrela${n > 1 ? "s" : ""}`}>{"★".repeat(n)}</button>
          ))}
        </div>
        <Campo id="comentario" rotulo="Comentário (opcional)">
          <textarea id="comentario" maxLength={500} value={comentario} onChange={(e) => setComentario(e.target.value)} />
        </Campo>
        <div className="linha-acoes fim">
          <button className="btn btn-secundario" onClick={() => setAvaliando(null)}>Agora não</button>
          <button className="btn btn-primario" onClick={enviarAvaliacao}>Enviar avaliação</button>
        </div>
      </Modal>
    </>
  );
}
