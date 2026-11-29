import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, mensagemDeErro } from "../../api";
import ListaPlanos from "../../components/ListaPlanos";
import { Aviso, BarraCota, Carregando, ErroCarregar, SeloStatus, TopoPagina, useConfirmar, useDados, useToast } from "../../components/ui";
import { brl, data } from "../../format";
import type { Assinatura, Cota, Plano } from "../../types";

interface Minha { assinatura: Assinatura | null; cotas: Cota[]; fatura_pendente_id: number | null; administrada_pela_empresa?: string | null }

/** Contratação, upgrade/downgrade e cancelamento (RF03 / RF04 / UC01 / UC02). */
export default function MeuPlano() {
  const planos = useDados(() => api.get<Plano[]>("/api/planos"));
  const minha = useDados(() => api.get<Minha>("/api/assinaturas/minha"));
  const navegar = useNavigate();
  const toast = useToast();
  const [params] = useSearchParams();
  const { confirmar, elemento } = useConfirmar();
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const a = minha.dados?.assinatura ?? null;
  const empresa = minha.dados?.administrada_pela_empresa;

  useEffect(() => {
    const slug = params.get("escolher");
    if (slug && planos.dados && minha.dados && !minha.dados.assinatura) {
      document.getElementById(`plano-${slug}`)?.focus();
    }
  }, [params, planos.dados, minha.dados]);

  async function executar(acao: () => Promise<void>) {
    setErro(null);
    setOcupado(true);
    try { await acao(); } catch (e) { setErro(mensagemDeErro(e)); } finally { setOcupado(false); }
  }

  const contratar = (p: Plano) => executar(async () => {
    const r = await api.post<{ fatura_id: number }>("/api/assinaturas", { plano_id: p.id });
    toast(`Plano ${p.nome} reservado. Conclua o pagamento para ativar.`);
    navegar(`/app/pagamento/${r.fatura_id}`);
  });

  const alterar = async (p: Plano) => {
    if (!a) return;
    const upgrade = p.nivel > a.plano.nivel || (p.nivel === a.plano.nivel && p.preco_mensal > a.plano.preco_mensal);
    const texto = upgrade
      ? `Fazer upgrade para o ${p.nome}? O novo plano é liberado assim que você pagar a diferença proporcional aos dias restantes do período.`
      : `Mudar para o ${p.nome}? A mudança vale a partir da renovação em ${data(a.fim_periodo_em)}; até lá você continua no ${a.plano.nome}.`;
    if (!(await confirmar(texto))) return;
    executar(async () => {
      const r = await api.post<{ mensagem: string; fatura_id: number | null }>("/api/assinaturas/alterar", { plano_id: p.id });
      toast(r.mensagem);
      if (r.fatura_id) navegar(`/app/pagamento/${r.fatura_id}`);
      else minha.recarregar();
    });
  };

  const cancelar = async () => {
    if (!(await confirmar(a?.status === "ATIVA"
      ? `Cancelar a assinatura? Você continua com acesso à rede até ${data(a?.fim_periodo_em)} e pode desfazer até lá.`
      : "Cancelar a adesão? A fatura em aberto será cancelada.", true))) return;
    executar(async () => {
      const r = await api.post<{ mensagem: string }>("/api/assinaturas/cancelar");
      toast(r.mensagem);
      minha.recarregar();
    });
  };

  const reativar = () => executar(async () => {
    const r = await api.post<{ mensagem: string }>("/api/assinaturas/reativar");
    toast(r.mensagem);
    minha.recarregar();
  });

  if ((planos.carregando && !planos.dados) || (minha.carregando && !minha.dados)) return <Carregando />;
  if (planos.erro || minha.erro) return <ErroCarregar erro={(planos.erro || minha.erro)!} tentar={() => { planos.recarregar(); minha.recarregar(); }} />;

  const acao = (p: Plano) => {
    if (empresa) return null;
    if (!a || a.status === "PENDENTE_PAGAMENTO") {
      if (a?.plano.id === p.id) {
        return <Link className="btn btn-destaque btn-bloco" to={`/app/pagamento/${minha.dados!.fatura_pendente_id}`}>Pagar e ativar</Link>;
      }
      return <button id={`plano-${p.slug}`} className="btn btn-primario btn-bloco" disabled={ocupado} onClick={() => contratar(p)}>
        {a ? `Trocar para o ${p.nome}` : `Assinar o ${p.nome}`}</button>;
    }
    if (a.plano.id === p.id) {
      return a.proximo_plano
        ? <button className="btn btn-secundario btn-bloco" disabled={ocupado} onClick={() => alterar(p)}>Manter este plano</button>
        : <span className="texto-pequeno texto-fraco" style={{ textAlign: "center" }}>Você está neste plano</span>;
    }
    if (a.status === "SUSPENSA") return null;
    const upgrade = p.nivel > a.plano.nivel;
    return (
      <button className={`btn btn-bloco ${upgrade ? "btn-primario" : "btn-secundario"}`} disabled={ocupado} onClick={() => alterar(p)}>
        {upgrade ? `Fazer upgrade para o ${p.nome}` : `Mudar para o ${p.nome}`}
      </button>
    );
  };

  return (
    <>
      {elemento}
      <TopoPagina titulo="Meu plano" descricao="Sem fidelidade: faça upgrade, downgrade ou cancele quando quiser."
        acoes={!empresa && <Link className="btn btn-secundario" to="/app/recomendacoes">Qual plano combina comigo?</Link>} />
      {erro && <Aviso tipo="erro">{erro}</Aviso>}
      {empresa && <Aviso tipo="info">Seu plano é um benefício da {empresa}. Para mudanças, fale com o RH da empresa.</Aviso>}

      {a && (
        <section className="painel" style={{ marginBottom: "1rem" }}>
          <div className="painel-titulo">
            <h2>Plano {a.plano.nome}</h2>
            <SeloStatus status={a.status} />
          </div>
          <div className="grade grade-2">
            <div>
              <p style={{ marginBottom: "0.3rem" }}>
                {a.status === "PENDENTE_PAGAMENTO" && "Aguardando o pagamento da primeira mensalidade para ativar."}
                {a.status === "SUSPENSA" && "Suspenso por falta de pagamento. A carteirinha volta a valer assim que a fatura for paga."}
                {a.status === "ATIVA" && (a.cancelar_no_fim
                  ? `Cancelamento agendado. Acesso garantido até ${data(a.fim_periodo_em)}.`
                  : `Ativo desde ${data(a.inicio_em)}. Próxima renovação em ${data(a.fim_periodo_em)} (${brl((a.proximo_plano ?? a.plano).preco_mensal)}).`)}
              </p>
              {a.proximo_plano && <p className="texto-fraco">Mudança para o {a.proximo_plano.nome} agendada para a renovação.</p>}
              <div className="linha-acoes" style={{ marginTop: "0.8rem" }}>
                {minha.dados?.fatura_pendente_id && (
                  <Link className="btn btn-destaque" to={`/app/pagamento/${minha.dados.fatura_pendente_id}`}>Pagar fatura em aberto</Link>
                )}
                {!empresa && a.cancelar_no_fim && <button className="btn btn-primario" onClick={reativar} disabled={ocupado}>Desfazer cancelamento</button>}
                {!empresa && !a.cancelar_no_fim && <button className="btn btn-perigo" onClick={cancelar} disabled={ocupado}>Cancelar assinatura</button>}
              </div>
            </div>
            <div>
              {minha.dados!.cotas.map((c) => (
                <BarraCota key={c.categoria} rotulo={c.categoria === "CONSULTA" ? "Consultas no mês" : "Exames no mês"} usados={c.usados} limite={c.limite} />
              ))}
            </div>
          </div>
        </section>
      )}

      <h2>{a ? "Comparar planos" : "Escolha seu plano"}</h2>
      <ListaPlanos planos={planos.dados!} atualId={a?.plano.id} acao={acao} />
    </>
  );
}
