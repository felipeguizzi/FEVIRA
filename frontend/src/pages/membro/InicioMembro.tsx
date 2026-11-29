import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { Aviso, BarraCota, Carregando, ErroCarregar, Indicador, SeloStatus, TopoPagina, useDados, Vazio } from "../../components/ui";
import { brl, data, diaSemana, hora } from "../../format";
import type { Agendamento, Cota, StatusAssinatura } from "../../types";

interface Dash {
  assinatura: { status: StatusAssinatura; plano: string; nivel: number; fim_periodo_em: string | null; cancelar_no_fim: boolean; empresa: string | null } | null;
  cotas: Cota[];
  proximos_agendamentos: Agendamento[];
  fatura_pendente: { id: number; valor: number; vencimento: string; status: string; descricao: string } | null;
  perfil_saude_preenchido: boolean;
  economia: { valor_particular_estimado: number; valor_pago: number; economia: number; atendimentos: number };
  graficos: { meses: string[]; atendimentos_por_mes: number[]; gasto_por_mes: number[] };
}

export default function InicioMembro() {
  const { usuario } = useAuth();
  const { dados, erro, carregando, recarregar } = useDados(() => api.get<Dash>("/api/dashboard"));
  const primeiroNome = usuario?.nome.split(" ")[0];

  if (carregando && !dados) return <Carregando />;
  if (erro) return <ErroCarregar erro={erro} tentar={recarregar} />;
  if (!dados) return null;
  const a = dados.assinatura;
  const serie = dados.graficos.meses.map((m, i) => ({ mes: m, atendimentos: dados.graficos.atendimentos_por_mes[i] }));

  return (
    <>
      <TopoPagina titulo={`Olá, ${primeiroNome}`} descricao={a ? `Plano ${a.plano}${a.empresa ? `, oferecido por ${a.empresa}` : ""}.` : "Você ainda não tem um plano ativo."}
        acoes={a?.status === "ATIVA" && <Link className="btn btn-primario" to="/app/rede">Agendar consulta ou exame</Link>} />

      {!a && (
        <Aviso tipo="info" acoes={<Link className="btn btn-primario btn-pequeno" to="/app/planos">Ver planos</Link>}>
          Escolha um plano para usar a rede credenciada. A IA do Fevira pode indicar o mais adequado ao seu perfil.
        </Aviso>
      )}
      {dados.fatura_pendente && (
        <Aviso tipo={dados.fatura_pendente.status === "VENCIDA" ? "erro" : "atencao"}
          acoes={<Link className="btn btn-primario btn-pequeno" to={`/app/pagamento/${dados.fatura_pendente.id}`}>Pagar agora</Link>}>
          {dados.fatura_pendente.descricao}: {brl(dados.fatura_pendente.valor)}, {dados.fatura_pendente.status === "VENCIDA" ? "vencida em" : "vence em"} {data(dados.fatura_pendente.vencimento)}.
          {a?.status === "SUSPENSA" && " Seu plano está suspenso até o pagamento."}
        </Aviso>
      )}
      {a?.status === "ATIVA" && !dados.perfil_saude_preenchido && (
        <Aviso tipo="info" acoes={<Link className="btn btn-secundario btn-pequeno" to="/app/perfil?aba=saude">Preencher</Link>}>
          Conte como você usa serviços de saúde para receber recomendações personalizadas.
        </Aviso>
      )}

      {a && (
        <div className="indicadores">
          <Indicador valor={<SeloStatus status={a.status} />} nome={a.fim_periodo_em ? `${a.cancelar_no_fim ? "Encerra" : "Renova"} em ${data(a.fim_periodo_em)}` : "Situação do plano"} />
          <Indicador valor={dados.economia.atendimentos} nome="Atendimentos nos últimos 6 meses" />
          <Indicador valor={brl(Math.max(dados.economia.economia, 0))} nome="Economia estimada vs. particular" />
          <Indicador valor={brl(dados.economia.valor_pago)} nome="Pago em mensalidades (6 meses)" />
        </div>
      )}

      <div className="grade grade-2">
        <section className="painel">
          <div className="painel-titulo"><h2>Próximos agendamentos</h2><Link to="/app/agendamentos">Ver todos</Link></div>
          {dados.proximos_agendamentos.length === 0 ? (
            <Vazio titulo="Nada agendado" acao={a?.status === "ATIVA" && <Link className="btn btn-secundario" to="/app/rede">Buscar na rede</Link>}>
              Seus próximos atendimentos aparecem aqui.
            </Vazio>
          ) : (
            <ul className="lista">
              {dados.proximos_agendamentos.map((ag) => (
                <li key={ag.id}>
                  <div className="principal">
                    <strong>{ag.servico_nome}</strong>
                    <span className="texto-fraco texto-pequeno">{ag.unidade_nome}</span>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <strong className="numero">{hora(ag.data_hora)}</strong>
                    <div className="texto-pequeno texto-fraco">{diaSemana(ag.data_hora)}</div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="painel">
          <div className="painel-titulo"><h2>Uso do mês</h2><Link to="/app/planos">Meu plano</Link></div>
          {dados.cotas.length === 0 ? <p className="texto-fraco">Disponível com um plano ativo.</p> : dados.cotas.map((c) => (
            <BarraCota key={c.categoria} rotulo={c.categoria === "CONSULTA" ? "Consultas" : "Exames"} usados={c.usados} limite={c.limite} />
          ))}
          <p className="texto-pequeno texto-fraco">As cotas renovam no dia 1º de cada mês. Cancelamentos com 2h de antecedência devolvem a cota.</p>
        </section>
      </div>

      {dados.economia.atendimentos > 0 && (
        <section className="painel" style={{ marginTop: "1rem" }}>
          <h2>Atendimentos por mês</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={serie}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#dbe3e0" />
                <XAxis dataKey="mes" tickLine={false} axisLine={false} />
                <YAxis allowDecimals={false} tickLine={false} axisLine={false} width={30} />
                <Tooltip formatter={(v) => [v, "Atendimentos"]} />
                <Bar dataKey="atendimentos" fill="#2d7a6e" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}
    </>
  );
}
