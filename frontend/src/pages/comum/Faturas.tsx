import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { Carregando, ErroCarregar, Paginacao, SeloStatus, TopoPagina, useDados, Vazio } from "../../components/ui";
import { brl, data, ROTULOS } from "../../format";
import type { Fatura, Pagina } from "../../types";

/** Faturas: do beneficiário, da empresa ou de toda a operação (admin), com filtros. */
export default function Faturas() {
  const { usuario } = useAuth();
  const [filtro, setFiltro] = useState({ status: "", tipo: "", inicio: "", fim: "" });
  const [pagina, setPagina] = useState(1);
  const lista = useDados(() => api.get<Pagina<Fatura>>("/api/faturas", { ...filtro, pagina, por_pagina: 15 }),
    [JSON.stringify(filtro), pagina]);
  const admin = usuario?.perfil === "ADMIN";
  const muda = (k: keyof typeof filtro) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setFiltro({ ...filtro, [k]: e.target.value });
    setPagina(1);
  };

  return (
    <>
      <TopoPagina titulo="Faturas" descricao={admin ? "Todas as faturas emitidas." : "Histórico de cobranças e pagamentos."} />
      <div className="filtros">
        <div className="campo"><label htmlFor="f-status">Situação</label>
          <select id="f-status" value={filtro.status} onChange={muda("status")}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS.fatura).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
        <div className="campo"><label htmlFor="f-tipo">Tipo</label>
          <select id="f-tipo" value={filtro.tipo} onChange={muda("tipo")}>
            <option value="">Todos</option>
            {Object.entries(ROTULOS.tipoFatura).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
        <div className="campo"><label htmlFor="f-inicio">Vencimento de</label><input id="f-inicio" type="date" value={filtro.inicio} onChange={muda("inicio")} /></div>
        <div className="campo"><label htmlFor="f-fim">até</label><input id="f-fim" type="date" value={filtro.fim} onChange={muda("fim")} /></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.itens.length === 0 ? (
          <Vazio titulo="Nenhuma fatura encontrada">Ajuste os filtros para ver outras faturas.</Vazio>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Descrição</th><th>Competência</th><th>Vencimento</th><th>Valor</th><th>Situação</th><th /></tr></thead>
              <tbody>
                {lista.dados?.itens.map((f) => (
                  <tr key={f.id}>
                    <td>{f.descricao}<div className="texto-pequeno texto-fraco">#{f.id}, {ROTULOS.tipoFatura[f.tipo]}</div></td>
                    <td className="numero">{f.competencia.split("-").reverse().join("/")}</td>
                    <td className="numero">{data(f.vencimento)}</td>
                    <td className="numero"><strong>{brl(f.valor)}</strong></td>
                    <td><SeloStatus status={f.status} /></td>
                    <td className="acoes">
                      {!admin && (f.status === "PENDENTE" || f.status === "VENCIDA")
                        ? <Link className="btn btn-primario btn-pequeno" to={`/app/pagamento/${f.id}`}>Pagar</Link>
                        : <Link className="btn btn-fantasma btn-pequeno" to={`/app/pagamento/${f.id}`}>Detalhes</Link>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {lista.dados && <Paginacao pagina={pagina} total={lista.dados.total} porPagina={15} mudar={setPagina} />}
      </section>
    </>
  );
}
