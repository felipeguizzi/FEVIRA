import { useState } from "react";
import { api } from "../../api";
import { Carregando, ErroCarregar, TopoPagina, useDados, Vazio } from "../../components/ui";
import { dataHora, ROTULOS } from "../../format";
import type { Utilizacao } from "../../types";

/** Histórico de utilização da rede credenciada (RF08 / UC10). */
export default function Historico() {
  const [f, setF] = useState({ tipo: "", inicio: "", fim: "" });
  const lista = useDados(() => api.get<Utilizacao[]>("/api/historico", f), [JSON.stringify(f)]);
  return (
    <>
      <TopoPagina titulo="Histórico de uso" descricao="Consultas, exames e atendimentos de pronto-socorro registrados pelas unidades." />
      <div className="filtros">
        <div className="campo"><label htmlFor="h-tipo">Tipo</label>
          <select id="h-tipo" value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value })}>
            <option value="">Todos</option>
            {Object.entries(ROTULOS.utilizacao).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
        <div className="campo"><label htmlFor="h-ini">De</label><input id="h-ini" type="date" value={f.inicio} onChange={(e) => setF({ ...f, inicio: e.target.value })} /></div>
        <div className="campo"><label htmlFor="h-fim">Até</label><input id="h-fim" type="date" value={f.fim} onChange={(e) => setF({ ...f, fim: e.target.value })} /></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.length === 0 ? (
          <Vazio titulo="Nenhum atendimento no período">Os atendimentos aparecem aqui depois que a unidade registra sua presença.</Vazio>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Data</th><th>Tipo</th><th>Descrição</th><th>Unidade</th></tr></thead>
              <tbody>
                {lista.dados?.map((u) => (
                  <tr key={u.id}>
                    <td className="numero">{dataHora(u.data)}</td>
                    <td>{ROTULOS.utilizacao[u.tipo]}</td>
                    <td>{u.descricao}</td>
                    <td>{u.unidade_nome}</td>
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
