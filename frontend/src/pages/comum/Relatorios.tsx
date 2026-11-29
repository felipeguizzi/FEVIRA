import { useEffect, useState } from "react";
import { api, baixarArquivo, mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import * as I from "../../components/Icones";
import { Aviso, Carregando, TopoPagina, useDados, useToast, Vazio } from "../../components/ui";
import { dataHora, isoLocal } from "../../format";
import type { Plano } from "../../types";

interface Rel {
  titulo: string; periodo: string; gerado_em: string;
  colunas: { chave: string; rotulo: string }[]; linhas: Record<string, string>[]; resumo: { rotulo: string; valor: string }[];
}

const FILTRO_STATUS: Record<string, [string, string][]> = {
  agendamentos: [["AGENDADO", "Agendado"], ["REALIZADO", "Realizado"], ["CANCELADO", "Cancelado"], ["FALTOU", "Falta"]],
  assinaturas: [["ATIVA", "Ativa"], ["PENDENTE_PAGAMENTO", "Aguardando pagamento"], ["SUSPENSA", "Suspensa"], ["CANCELADA", "Cancelada"]],
  utilizacao: [["CONSULTA", "Consulta"], ["EXAME", "Exame"], ["PRONTO_SOCORRO", "Pronto-socorro"]],
};

/** Relatórios com filtros e exportação CSV, XLSX e PDF (Sprint 07). */
export default function Relatorios() {
  const { usuario } = useAuth();
  const toast = useToast();
  const tipos = useDados(() => api.get<{ tipo: string; titulo: string }[]>("/api/relatorios"));
  const planos = useDados(() => api.get<Plano[]>("/api/planos"));
  const hoje = new Date();
  const ini = new Date(hoje);
  ini.setMonth(ini.getMonth() - 3);
  const [f, setF] = useState({ tipo: "", inicio: isoLocal(ini), fim: isoLocal(hoje), status: "", plano_id: "" });
  const [rel, setRel] = useState<Rel | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);

  useEffect(() => { if (tipos.dados?.length && !f.tipo) setF((x) => ({ ...x, tipo: tipos.dados![0].tipo })); }, [tipos.dados, f.tipo]);

  useEffect(() => {
    if (!f.tipo) return;
    setCarregando(true);
    setErro(null);
    api.get<Rel>(`/api/relatorios/${f.tipo}`, { inicio: f.inicio, fim: f.fim, status: f.status, plano_id: f.plano_id })
      .then(setRel).catch((e) => { setErro(mensagemDeErro(e)); setRel(null); }).finally(() => setCarregando(false));
  }, [JSON.stringify(f)]); // eslint-disable-line react-hooks/exhaustive-deps

  const exportar = (formato: string) =>
    baixarArquivo(`/api/relatorios/${f.tipo}`, { inicio: f.inicio, fim: f.fim, status: f.status, plano_id: f.plano_id, formato })
      .then(() => toast(`Arquivo ${formato.toUpperCase()} gerado.`)).catch((e) => toast(mensagemDeErro(e), true));

  const opcoesStatus = FILTRO_STATUS[f.tipo];
  const mostraPlano = usuario?.perfil === "ADMIN" && (f.tipo === "receita" || f.tipo === "assinaturas");

  return (
    <>
      <TopoPagina titulo="Relatórios" descricao="Escolha o relatório, ajuste os filtros e exporte em CSV, Excel ou PDF."
        acoes={rel && (
          <>
            <button className="btn btn-secundario" onClick={() => exportar("csv")}><I.Download width={16} /> CSV</button>
            <button className="btn btn-secundario" onClick={() => exportar("xlsx")}><I.Download width={16} /> Excel</button>
            <button className="btn btn-primario" onClick={() => exportar("pdf")}><I.Download width={16} /> PDF</button>
          </>
        )} />
      <div className="filtros">
        <div className="campo"><label htmlFor="r-tipo">Relatório</label>
          <select id="r-tipo" value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value, status: "", plano_id: "" })}>
            {tipos.dados?.map((t) => <option key={t.tipo} value={t.tipo}>{t.titulo}</option>)}
          </select></div>
        <div className="campo"><label htmlFor="r-ini">De</label><input id="r-ini" type="date" value={f.inicio} max={f.fim} onChange={(e) => setF({ ...f, inicio: e.target.value })} /></div>
        <div className="campo"><label htmlFor="r-fim">Até</label><input id="r-fim" type="date" value={f.fim} min={f.inicio} onChange={(e) => setF({ ...f, fim: e.target.value })} /></div>
        {opcoesStatus && (
          <div className="campo"><label htmlFor="r-status">{f.tipo === "utilizacao" ? "Tipo" : "Situação"}</label>
            <select id="r-status" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
              <option value="">Todos</option>
              {opcoesStatus.map(([v, r]) => <option key={v} value={v}>{r}</option>)}
            </select></div>
        )}
        {mostraPlano && (
          <div className="campo"><label htmlFor="r-plano">Plano</label>
            <select id="r-plano" value={f.plano_id} onChange={(e) => setF({ ...f, plano_id: e.target.value })}>
              <option value="">Todos</option>
              {planos.dados?.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
            </select></div>
        )}
      </div>
      {erro && <Aviso tipo="erro">{erro}</Aviso>}
      {carregando && !rel && <Carregando texto="Gerando relatório..." />}
      {rel && (
        <>
          <div className="indicadores">
            {rel.resumo.map((r) => <div key={r.rotulo} className="indicador"><div className="valor" style={{ fontSize: "1.3rem" }}>{r.valor}</div><div className="nome">{r.rotulo}</div></div>)}
          </div>
          <section className="painel">
            <div className="painel-titulo"><h2>{rel.titulo}</h2><span className="texto-pequeno texto-fraco">{rel.periodo}, gerado em {dataHora(rel.gerado_em)}</span></div>
            {rel.linhas.length === 0 ? <Vazio titulo="Nenhum registro no período">Amplie o período ou remova filtros.</Vazio> : (
              <div className="tabela-rolagem">
                <table className="tabela">
                  <thead><tr>{rel.colunas.map((c) => <th key={c.chave}>{c.rotulo}</th>)}</tr></thead>
                  <tbody>
                    {rel.linhas.slice(0, 300).map((l, i) => <tr key={i}>{rel.colunas.map((c) => <td key={c.chave}>{l[c.chave]}</td>)}</tr>)}
                  </tbody>
                </table>
                {rel.linhas.length > 300 && <p className="texto-pequeno texto-fraco">Mostrando 300 de {rel.linhas.length} linhas. Exporte para ver todas.</p>}
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
