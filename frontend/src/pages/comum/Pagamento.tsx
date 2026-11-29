import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import * as I from "../../components/Icones";
import { Aviso, Campo, Carregando, ErroCarregar, SeloStatus, TopoPagina, useDados, useToast } from "../../components/ui";
import { brl, data, mascaraCartao, ROTULOS, somenteDigitos } from "../../format";
import type { Fatura, Pagamento as Pag } from "../../types";

interface Metodo { id: number; bandeira: string; final_cartao: string; validade: string; padrao: boolean }

function luhn(numero: string) {
  const d = somenteDigitos(numero).split("").reverse().map(Number);
  return d.length >= 13 && d.reduce((s, n, i) => s + (i % 2 ? (n * 2 > 9 ? n * 2 - 9 : n * 2) : n), 0) % 10 === 0;
}

/** Pagamento de fatura por cartão (com recorrência) ou PIX (UC06). */
export default function Pagamento() {
  const { id } = useParams();
  const { usuario } = useAuth();
  const navegar = useNavigate();
  const toast = useToast();
  const fatura = useDados(() => api.get<Fatura>(`/api/faturas/${id}`), [id]);
  const metodos = useDados(() => api.get<Metodo[]>("/api/metodos-pagamento"));
  const [metodo, setMetodo] = useState<"CARTAO" | "PIX">("CARTAO");
  const [salvoId, setSalvoId] = useState<number | "novo">("novo");
  const [c, setC] = useState({ numero: "", nome: "", validade: "", cvv: "", salvar: true });
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [pix, setPix] = useState<Pag | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (fatura.carregando && !fatura.dados) return <Carregando />;
  if (fatura.erro) return <ErroCarregar erro={fatura.erro} tentar={fatura.recarregar} />;
  const f = fatura.dados!;
  const destino = usuario?.perfil === "EMPRESA" ? "/app/empresa/colaboradores" : "/app/carteirinha";
  const usarSalvo = salvoId !== "novo";

  function validar() {
    const e: Record<string, string> = {};
    if (usarSalvo) return e;
    if (!luhn(c.numero)) e.numero = "Número do cartão inválido.";
    if (c.nome.trim().length < 3) e.nome = "Informe o nome impresso no cartão.";
    const m = /^(\d{2})\/(\d{2})$/.exec(c.validade);
    if (!m || Number(m[1]) < 1 || Number(m[1]) > 12) e.validade = "Use o formato MM/AA.";
    else {
      const fim = new Date(2000 + Number(m[2]), Number(m[1]), 0, 23, 59);
      if (fim < new Date()) e.validade = "Cartão vencido.";
    }
    if (!/^\d{3,4}$/.test(c.cvv)) e.cvv = "CVV com 3 ou 4 dígitos.";
    return e;
  }

  async function pagarCartao(ev: FormEvent) {
    ev.preventDefault();
    const e = validar();
    setErros(e);
    if (Object.keys(e).length) return;
    setErro(null);
    setEnviando(true);
    try {
      const r = await api.post<Pag>(`/api/faturas/${f.id}/pagar`, usarSalvo
        ? { metodo: "CARTAO", metodo_salvo_id: salvoId }
        : { metodo: "CARTAO", numero_cartao: c.numero, nome_titular: c.nome, validade: c.validade, cvv: c.cvv, salvar_para_recorrencia: c.salvar });
      if (r.status === "APROVADO") {
        toast("Pagamento aprovado.");
        navegar(f.tipo === "CORPORATIVA" ? destino : f.tipo === "UPGRADE" ? "/app/planos" : destino);
      } else {
        setErro(`Pagamento recusado: ${(r.motivo_recusa ?? "tente outro cartão").replace(/\.$/, "")}. Tente outro cartão ou pague com PIX.`);
        fatura.recarregar();
      }
    } catch (err) {
      if (err instanceof ApiError) {
        const mapa: Record<string, string> = {};
        if (/número/i.test(err.message)) mapa.numero = err.message;
        if (/vencido|validade|mês/i.test(err.message)) mapa.validade = err.message;
        if (/cvv/i.test(err.message)) mapa.cvv = err.message;
        setErros(mapa);
      }
      setErro(mensagemDeErro(err));
    } finally {
      setEnviando(false);
    }
  }

  async function gerarPix() {
    setErro(null);
    setEnviando(true);
    try {
      setPix(await api.post<Pag>(`/api/faturas/${f.id}/pagar`, { metodo: "PIX" }));
    } catch (err) { setErro(mensagemDeErro(err)); } finally { setEnviando(false); }
  }

  async function confirmarPix() {
    if (!pix) return;
    setEnviando(true);
    try {
      const r = await api.post<Pag>(`/api/pagamentos/${pix.id}/confirmar-sandbox`);
      if (r.status === "APROVADO") { toast("PIX confirmado."); navegar(destino); }
    } catch (err) { setErro(mensagemDeErro(err)); } finally { setEnviando(false); }
  }

  const pago = f.status === "PAGA";
  return (
    <>
      <Link className="voltar" to="/app/faturas"><I.Seta width={16} /> Faturas</Link>
      <TopoPagina titulo={pago ? "Fatura paga" : "Pagamento"} descricao={f.descricao} acoes={<SeloStatus status={f.status} />} />
      <div className="grade grade-2">
        <section className="painel">
          <h2>Resumo</h2>
          <ul className="lista">
            {f.itens?.map((i, n) => (
              <li key={n}><div className="principal">{i.descricao}</div><strong className="numero">{brl(i.valor)}</strong></li>
            ))}
            <li><div className="principal"><strong>Total</strong></div><strong className="numero" style={{ fontSize: "1.3rem" }}>{brl(f.valor)}</strong></li>
          </ul>
          <p className="texto-pequeno texto-fraco">
            {ROTULOS.tipoFatura[f.tipo]}, competência {f.competencia.split("-").reverse().join("/")}, vencimento {data(f.vencimento)}.
          </p>
          {f.pagamentos.length > 0 && (
            <>
              <h3>Tentativas de pagamento</h3>
              <ul className="lista">
                {f.pagamentos.map((p) => (
                  <li key={p.id}>
                    <div className="principal">
                      {p.metodo === "PIX" ? "PIX" : `${p.bandeira} final ${p.final_cartao}`}
                      {p.motivo_recusa && <span className="texto-pequeno texto-fraco" style={{ display: "block" }}>{p.motivo_recusa}</span>}
                    </div>
                    <SeloStatus status={p.status} />
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>

        {f.pode_pagar ? (
          <section className="painel">
            <div className="abas" role="tablist" aria-label="Forma de pagamento">
              <button role="tab" aria-selected={metodo === "CARTAO"} onClick={() => setMetodo("CARTAO")}>Cartão de crédito</button>
              <button role="tab" aria-selected={metodo === "PIX"} onClick={() => setMetodo("PIX")}>PIX</button>
            </div>
            {erro && <Aviso tipo="erro">{erro}</Aviso>}
            {metodo === "CARTAO" ? (
              <form onSubmit={pagarCartao} noValidate>
                {metodos.dados && metodos.dados.length > 0 && (
                  <Campo id="salvo" rotulo="Cartão">
                    <select id="salvo" value={salvoId} onChange={(e) => setSalvoId(e.target.value === "novo" ? "novo" : Number(e.target.value))}>
                      {metodos.dados.map((m) => <option key={m.id} value={m.id}>{m.bandeira} final {m.final_cartao} (validade {m.validade})</option>)}
                      <option value="novo">Usar outro cartão</option>
                    </select>
                  </Campo>
                )}
                {!usarSalvo && (
                  <>
                    <Campo id="numero" rotulo="Número do cartão" erro={erros.numero}>
                      <input id="numero" inputMode="numeric" autoComplete="cc-number" value={c.numero}
                        onChange={(e) => setC({ ...c, numero: mascaraCartao(e.target.value) })} aria-invalid={!!erros.numero} />
                    </Campo>
                    <Campo id="nome" rotulo="Nome impresso no cartão" erro={erros.nome}>
                      <input id="nome" autoComplete="cc-name" value={c.nome} onChange={(e) => setC({ ...c, nome: e.target.value })} aria-invalid={!!erros.nome} />
                    </Campo>
                    <div className="grade-form">
                      <Campo id="validade" rotulo="Validade" erro={erros.validade}>
                        <input id="validade" inputMode="numeric" autoComplete="cc-exp" placeholder="MM/AA" value={c.validade}
                          onChange={(e) => setC({ ...c, validade: somenteDigitos(e.target.value).slice(0, 4).replace(/(\d{2})(\d)/, "$1/$2") })} aria-invalid={!!erros.validade} />
                      </Campo>
                      <Campo id="cvv" rotulo="CVV" erro={erros.cvv}>
                        <input id="cvv" inputMode="numeric" autoComplete="cc-csc" value={c.cvv}
                          onChange={(e) => setC({ ...c, cvv: somenteDigitos(e.target.value).slice(0, 4) })} aria-invalid={!!erros.cvv} />
                      </Campo>
                    </div>
                    <div className="caixa-selecao">
                      <input id="salvar" type="checkbox" checked={c.salvar} onChange={(e) => setC({ ...c, salvar: e.target.checked })} />
                      <label htmlFor="salvar">Usar este cartão nas próximas mensalidades (renovação automática)</label>
                    </div>
                  </>
                )}
                <button className="btn btn-primario btn-bloco" disabled={enviando}>{enviando ? "Processando..." : `Pagar ${brl(f.valor)}`}</button>
                <p className="texto-pequeno texto-fraco" style={{ marginTop: "0.8rem" }}>
                  Ambiente de demonstração (gateway sandbox): use o cartão 4111 1111 1111 1111 para aprovar ou
                  4000 0000 0000 0002 para simular recusa. Nenhum valor é cobrado.
                </p>
              </form>
            ) : (
              <div>
                {!pix ? (
                  <>
                    <p>Gere o código PIX copia e cola e pague pelo aplicativo do seu banco. A confirmação ativa o plano automaticamente.</p>
                    <button className="btn btn-primario btn-bloco" onClick={gerarPix} disabled={enviando}>Gerar código PIX</button>
                  </>
                ) : (
                  <>
                    <p><strong>PIX copia e cola</strong></p>
                    <div className="pix-codigo">{pix.pix_copia_cola}</div>
                    <div className="linha-acoes" style={{ marginTop: "0.8rem" }}>
                      <button className="btn btn-secundario" onClick={() => navigator.clipboard?.writeText(pix.pix_copia_cola ?? "").then(() => toast("Código copiado."))}>
                        Copiar código
                      </button>
                      <button className="btn btn-primario" onClick={confirmarPix} disabled={enviando}>Simular confirmação do banco</button>
                    </div>
                    <p className="texto-pequeno texto-fraco" style={{ marginTop: "0.8rem" }}>
                      No ambiente de demonstração não há banco real; o botão acima simula o aviso de pagamento que o gateway
                      envia ao Fevira.
                    </p>
                  </>
                )}
              </div>
            )}
          </section>
        ) : (
          <section className="painel">
            {pago ? (
              <Aviso tipo="ok">Pagamento confirmado em {data(f.paga_em)}.</Aviso>
            ) : (
              <Aviso tipo="info">Esta fatura não está disponível para pagamento.</Aviso>
            )}
            <Link className="btn btn-secundario" to={destino}>Continuar</Link>
          </section>
        )}
      </div>
    </>
  );
}
