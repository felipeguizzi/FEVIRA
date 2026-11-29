import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { Carregando, ErroCarregar, TopoPagina, useDados, Vazio } from "../../components/ui";
import { relativo } from "../../format";
import type { Notificacao } from "../../types";

const TIPOS: Record<string, string> = {
  AGENDAMENTO: "Agendamento", FATURA: "Pagamento", PLANO: "Plano", REDE: "Rede", SUPORTE: "Suporte", SISTEMA: "Conta",
};

/** Central de notificações (RF11). */
export default function Notificacoes() {
  const [somenteNaoLidas, setSomenteNaoLidas] = useState(false);
  const lista = useDados(() => api.get<{ nao_lidas: number; itens: Notificacao[] }>("/api/notificacoes", { somente_nao_lidas: somenteNaoLidas }),
    [somenteNaoLidas]);

  const marcar = async (n: Notificacao) => {
    if (n.lida) return;
    await api.post(`/api/notificacoes/${n.id}/lida`).catch(() => {});
    lista.setDados((d) => d && { nao_lidas: Math.max(0, d.nao_lidas - 1), itens: d.itens.map((x) => (x.id === n.id ? { ...x, lida: true } : x)) });
  };
  const marcarTodas = async () => {
    await api.post("/api/notificacoes/lidas");
    lista.recarregar();
  };

  return (
    <>
      <TopoPagina titulo="Notificações" descricao={lista.dados ? `${lista.dados.nao_lidas} não lida(s)` : undefined}
        acoes={<button className="btn btn-secundario" onClick={marcarTodas} disabled={!lista.dados?.nao_lidas}>Marcar todas como lidas</button>} />
      <div className="caixa-selecao">
        <input id="nl" type="checkbox" checked={somenteNaoLidas} onChange={(e) => setSomenteNaoLidas(e.target.checked)} />
        <label htmlFor="nl">Mostrar somente não lidas</label>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? (
          <Vazio titulo="Tudo em dia">Avisos sobre agendamentos, faturas e novidades da rede aparecem aqui.</Vazio>
        ) : (
          <ul className="lista">
            {lista.dados?.itens.map((n) => (
              <li key={n.id} style={{ alignItems: "flex-start", opacity: n.lida ? 0.72 : 1 }}>
                <span className={`selo ${n.lida ? "" : "selo-aviso"}`}>{TIPOS[n.tipo] ?? n.tipo}</span>
                <div className="principal">
                  <strong>{n.titulo}</strong>
                  <span>{n.mensagem}</span>
                  <div className="texto-pequeno texto-fraco">{relativo(n.criado_em)}</div>
                </div>
                <div className="linha-acoes">
                  {n.link && <Link className="btn btn-secundario btn-pequeno" to={n.link} onClick={() => marcar(n)}>Abrir</Link>}
                  {!n.lida && <button className="btn btn-fantasma btn-pequeno" onClick={() => marcar(n)}>Marcar como lida</button>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
