import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, mensagemDeErro } from "../../api";
import { Carregando, ErroCarregar, Indicador, TopoPagina, useDados, useToast } from "../../components/ui";
import { brl, ROTULOS } from "../../format";

interface DashAdmin {
  kpis: {
    beneficiarios_ativos: number; receita_recorrente_mensal: number; receita_mes: number; agendamentos_mes: number;
    nota_media_rede: number | null; taxa_inadimplencia: number; tickets_abertos: number; unidades_ativas: number;
    empresas_clientes: number; interacoes_ia: number; taxa_resolucao_ia: number | null;
  };
  graficos: {
    meses: string[]; receita_mensal: number[]; agendamentos_por_status: Record<string, number[]>;
    assinaturas_por_plano: { plano: string; total: number }[]; utilizacao_por_tipo_unidade: { tipo: string; total: number }[];
    top_unidades: { unidade: string; atendimentos: number; nota: number | null }[]; intencoes_ia: { intencao: string; total: number }[];
  };
}

const COR_PLANO: Record<string, string> = { "Básico": "#5f8a58", "Intermediário": "#2c62a3", "Premium": "#6a3d99" };
const INTENCOES: Record<string, string> = {
  meu_plano: "Meu plano", cotas: "Cotas", unidades_proximas: "Unidades próximas", recomendacao: "Recomendação",
  fatura: "Faturas", carencia: "Carência", nao_entendido: "Não entendidas", saudacao: "Saudação", comparar_planos: "Comparar planos",
  como_agendar: "Como agendar", carteirinha: "Carteirinha", suporte: "Suporte", pronto_socorro: "Pronto-socorro",
};

/** Dashboard gerencial com dados reais (Sprint 07). */
export default function InicioAdmin() {
  const [meses, setMeses] = useState(6);
  const d = useDados(() => api.get<DashAdmin>("/api/dashboard", { meses }), [meses]);
  const toast = useToast();

  async function rotinas() {
    try {
      const r = await api.post<{ renovacoes: { renovadas: number }; inadimplencia: { assinaturas_suspensas: number }; lembretes_enviados: number }>("/api/admin/rotinas/executar");
      toast(`Rotinas executadas: ${r.renovacoes.renovadas} renovação(ões), ${r.inadimplencia.assinaturas_suspensas} suspensão(ões), ${r.lembretes_enviados} lembrete(s).`);
      d.recarregar();
    } catch (e) { toast(mensagemDeErro(e), true); }
  }

  if (d.carregando && !d.dados) return <Carregando />;
  if (d.erro) return <ErroCarregar erro={d.erro} tentar={d.recarregar} />;
  const { kpis, graficos } = d.dados!;
  const receita = graficos.meses.map((m, i) => ({ mes: m, receita: graficos.receita_mensal[i] }));
  const ags = graficos.meses.map((m, i) => ({
    mes: m, Realizados: graficos.agendamentos_por_status.REALIZADO[i], Agendados: graficos.agendamentos_por_status.AGENDADO[i],
    Cancelados: graficos.agendamentos_por_status.CANCELADO[i], Faltas: graficos.agendamentos_por_status.FALTOU[i],
  }));

  return (
    <>
      <TopoPagina titulo="Dashboard" descricao="Visão geral da operação com dados atualizados do sistema."
        acoes={<>
          <div className="campo" style={{ margin: 0 }}>
            <label htmlFor="periodo" className="sr-only">Período</label>
            <select id="periodo" value={meses} onChange={(e) => setMeses(Number(e.target.value))}>
              <option value={3}>Últimos 3 meses</option><option value={6}>Últimos 6 meses</option><option value={12}>Últimos 12 meses</option>
            </select>
          </div>
          <button className="btn btn-secundario" onClick={rotinas}>Executar rotinas agora</button>
        </>} />
      <div className="indicadores">
        <Indicador valor={kpis.beneficiarios_ativos} nome="Beneficiários ativos" />
        <Indicador valor={brl(kpis.receita_recorrente_mensal)} nome="Receita recorrente mensal" />
        <Indicador valor={brl(kpis.receita_mes)} nome="Recebido neste mês" />
        <Indicador valor={kpis.agendamentos_mes} nome="Agendamentos neste mês" />
        <Indicador valor={kpis.nota_media_rede?.toFixed(2).replace(".", ",") ?? "-"} nome="Nota média da rede" />
        <Indicador valor={`${kpis.taxa_inadimplencia.toFixed(1).replace(".", ",")}%`} nome="Inadimplência (90 dias)" />
        <Indicador valor={kpis.tickets_abertos} nome="Chamados em aberto" />
        <Indicador valor={`${kpis.unidades_ativas} / ${kpis.empresas_clientes}`} nome="Unidades ativas / empresas" />
      </div>
      <div className="grade grade-2">
        <section className="painel">
          <h2>Receita mensal</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <LineChart data={receita}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#dbe3e0" />
                <XAxis dataKey="mes" tickLine={false} axisLine={false} />
                <YAxis width={80} tickFormatter={(v) => brl(v).replace(",00", "")} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [brl(Number(v)), "Receita"]} />
                <Line type="monotone" dataKey="receita" stroke="#12443d" strokeWidth={3} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="painel">
          <h2>Agendamentos por situação</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={ags}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#dbe3e0" />
                <XAxis dataKey="mes" tickLine={false} axisLine={false} />
                <YAxis allowDecimals={false} width={35} tickLine={false} axisLine={false} />
                <Tooltip /><Legend />
                <Bar dataKey="Realizados" stackId="a" fill="#2d7a6e" />
                <Bar dataKey="Agendados" stackId="a" fill="#f2c14e" />
                <Bar dataKey="Cancelados" stackId="a" fill="#c3cfcb" />
                <Bar dataKey="Faltas" stackId="a" fill="#b3391f" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="painel">
          <h2>Assinaturas ativas por plano</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={graficos.assinaturas_por_plano} layout="vertical" margin={{ left: 20 }}>
                <XAxis type="number" allowDecimals={false} hide />
                <YAxis type="category" dataKey="plano" width={100} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [v, "Assinaturas"]} />
                <Bar dataKey="total" radius={[0, 6, 6, 0]} label={{ position: "right" }}
                  shape={(p: unknown) => {
                    const { x, y, width, height, payload } = p as { x: number; y: number; width: number; height: number; payload: { plano: string } };
                    return <rect x={x} y={y} width={width} height={height} rx={6} fill={COR_PLANO[payload.plano] ?? "#2d7a6e"} />;
                  }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="painel">
          <h2>Unidades mais utilizadas</h2>
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Unidade</th><th>Atendimentos</th><th>Nota</th></tr></thead>
              <tbody>{graficos.top_unidades.map((u) => <tr key={u.unidade}><td>{u.unidade}</td><td className="numero">{u.atendimentos}</td><td className="numero">{u.nota?.toFixed(1).replace(".", ",") ?? "-"}</td></tr>)}</tbody>
            </table>
          </div>
          <p className="texto-pequeno texto-fraco" style={{ marginTop: "0.6rem" }}>
            Por tipo: {graficos.utilizacao_por_tipo_unidade.map((t) => `${ROTULOS.tipoUnidade[t.tipo as keyof typeof ROTULOS.tipoUnidade]} ${t.total}`).join(", ")}.
          </p>
        </section>
        <section className="painel">
          <div className="painel-titulo"><h2>Assistente virtual (IA)</h2>
            <span className="texto-fraco texto-pequeno">{kpis.interacoes_ia} perguntas, {kpis.taxa_resolucao_ia?.toFixed(0) ?? "-"}% compreendidas</span></div>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={graficos.intencoes_ia.map((i) => ({ ...i, nome: INTENCOES[i.intencao] ?? i.intencao }))} layout="vertical" margin={{ left: 30 }}>
                <XAxis type="number" allowDecimals={false} hide />
                <YAxis type="category" dataKey="nome" width={130} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [v, "Perguntas"]} />
                <Bar dataKey="total" fill="#2c62a3" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>
    </>
  );
}
