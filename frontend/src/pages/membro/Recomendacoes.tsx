import { Link } from "react-router-dom";
import { api } from "../../api";
import { Carregando, ErroCarregar, Estrelas, SeloNivel, TopoPagina, useDados, Vazio } from "../../components/ui";
import { brl, ROTULOS } from "../../format";
import type { Plano, Unidade } from "../../types";

interface RecPlanos {
  perfil_considerado: { idade: number | null; frequencia: string; condicoes: string[]; orcamento: number | null; especialidades: string[]; especialidades_relacionadas: string[] };
  uso_estimado: { consultas_mes: number; exames_mes: number; precisa_pronto_socorro: boolean; considerou_historico: boolean };
  recomendacoes: { plano: Plano; pontuacao: number; recomendado: boolean; motivos: string[]; custo_estimado_avulso: number; economia_estimada: number }[];
}
interface RecUnidades { plano_atual: string | null; nivel_maximo: number; recomendacoes: { unidade: Unidade; pontuacao: number; motivos: string[] }[] }

/** Recomendações geradas pela IA (UC11). */
export default function Recomendacoes() {
  const planos = useDados(() => api.get<RecPlanos>("/api/ia/recomendacoes/planos"));
  const unidades = useDados(() => api.get<RecUnidades>("/api/ia/recomendacoes/unidades"));
  const melhor = planos.dados?.recomendacoes[0];
  const p = planos.dados?.perfil_considerado;

  return (
    <>
      <TopoPagina titulo="Recomendações para você"
        descricao="Calculadas a partir do seu perfil de saúde, do seu histórico de uso e das avaliações da rede. Só aparecem unidades cobertas pelo seu plano."
        acoes={<Link className="btn btn-secundario" to="/app/perfil?aba=saude">Atualizar meu perfil de saúde</Link>} />
      {planos.erro && <ErroCarregar erro={planos.erro} tentar={planos.recarregar} />}
      {planos.carregando && !planos.dados && <Carregando texto="Analisando seu perfil..." />}
      {planos.dados && melhor && (
        <section className="painel">
          <div className="painel-titulo"><h2>Plano ideal: {melhor.plano.nome}</h2><span className="pontuacao numero">{melhor.pontuacao.toFixed(0)}<small className="texto-fraco">/100</small></span></div>
          <p>
            Estimamos {planos.dados.uso_estimado.consultas_mes.toString().replace(".", ",")} consulta(s) e{" "}
            {planos.dados.uso_estimado.exames_mes.toString().replace(".", ",")} exame(s) por mês
            {planos.dados.uso_estimado.considerou_historico ? ", combinando seu perfil com o uso real dos últimos 90 dias" : " com base no seu perfil"}.
            No particular, isso custaria cerca de {brl(melhor.custo_estimado_avulso)} por mês.
          </p>
          {p && (
            <p className="texto-pequeno texto-fraco">
              Considerado: {p.idade ? `${p.idade} anos, ` : ""}uso {({ BAIXA: "pouco frequente", MEDIA: "moderado", ALTA: "frequente" } as Record<string, string>)[p.frequencia]}
              {p.condicoes.length ? `, ${p.condicoes.join(", ")}` : ""}
              {p.especialidades_relacionadas.length ? `, interesse em ${p.especialidades_relacionadas.join(", ")}` : ""}
              {p.orcamento ? `, orçamento de ${brl(p.orcamento)}` : ""}.
            </p>
          )}
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Plano</th><th>Aderência</th><th>Mensalidade</th><th>Economia estimada</th><th>Por quê</th></tr></thead>
              <tbody>
                {planos.dados.recomendacoes.map((r) => (
                  <tr key={r.plano.id}>
                    <td><SeloNivel nivel={r.plano.nivel} texto={r.plano.nome} />{r.recomendado && <div className="texto-pequeno"><strong>Recomendado</strong></div>}</td>
                    <td className="numero"><strong>{r.pontuacao.toFixed(0)}</strong>/100</td>
                    <td className="numero">{brl(r.plano.preco_mensal)}</td>
                    <td className="numero">{r.economia_estimada > 0 ? brl(r.economia_estimada) : "-"}</td>
                    <td><ul className="motivos">{r.motivos.map((m) => <li key={m}>{m}</li>)}</ul></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Link className="btn btn-primario" to="/app/planos" style={{ marginTop: "0.8rem" }}>Ir para planos</Link>
        </section>
      )}

      <section className="painel" style={{ marginTop: "1rem" }}>
        <h2>Unidades recomendadas</h2>
        {unidades.erro && <ErroCarregar erro={unidades.erro} tentar={unidades.recarregar} />}
        {unidades.carregando && !unidades.dados && <Carregando />}
        {unidades.dados && !unidades.dados.plano_atual && (
          <p className="texto-fraco">Com um plano ativo, as recomendações consideram exatamente a rede coberta por ele. Abaixo, unidades do nível Básico.</p>
        )}
        {unidades.dados?.recomendacoes.length === 0 && <Vazio titulo="Sem recomendações por enquanto" />}
        <div className="grade grade-2">
          {unidades.dados?.recomendacoes.map((r) => (
            <Link key={r.unidade.id} to={`/app/unidades/${r.unidade.id}`} className={`cartao-unidade nivel-${r.unidade.nivel_rede}`}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
                <h3>{r.unidade.nome}</h3><span className="pontuacao numero" style={{ fontSize: "1.2rem" }}>{r.pontuacao.toFixed(0)}</span>
              </div>
              <div className="meta"><span>{ROTULOS.tipoUnidade[r.unidade.tipo]}</span><span>{r.unidade.bairro}</span></div>
              <Estrelas nota={r.unidade.nota_media} total={r.unidade.total_avaliacoes} />
              <ul className="motivos">{r.motivos.map((m) => <li key={m}>{m}</li>)}</ul>
            </Link>
          ))}
        </div>
      </section>
    </>
  );
}
