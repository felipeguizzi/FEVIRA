import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, mensagemDeErro } from "../../api";
import { useAuth } from "../../auth";
import * as I from "../../components/Icones";
import MapaUnidades from "../../components/MapaUnidades";
import { Aviso, Campo, Carregando, ErroCarregar, Estrelas, SeloNivel, TopoPagina, useDados, useToast, Vazio } from "../../components/ui";
import { data, hora, isoLocal, mascaraTelefone, relativo, ROTULOS } from "../../format";
import type { Avaliacao, Unidade } from "../../types";
import { RodapePublico, TopoPublico } from "../publico/Inicio";

function proximosDias(unidade: Unidade, quantidade = 14) {
  const dias: Date[] = [];
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  while (dias.length < quantidade) {
    if (d.getDay() !== 0 || unidade.pronto_socorro_24h) dias.push(new Date(d));
    d.setDate(d.getDate() + 1);
  }
  return dias;
}

/** Detalhes da unidade, avaliações e agendamento (UC04). */
export default function UnidadeDetalhe({ publico = false }: { publico?: boolean }) {
  const { id } = useParams();
  const { usuario } = useAuth();
  const navegar = useNavigate();
  const toast = useToast();
  const unidade = useDados(() => api.get<Unidade>(`/api/unidades/${id}`), [id]);
  const avaliacoes = useDados(() => api.get<Avaliacao[]>(`/api/unidades/${id}/avaliacoes`, { limite: 10 }), [id]);
  const [servicoId, setServicoId] = useState<number | "">("");
  const [dia, setDia] = useState<string>("");
  const [horario, setHorario] = useState<string>("");
  const [obs, setObs] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const podeAgendar = !publico && usuario?.perfil === "MEMBRO";

  const dias = useMemo(() => (unidade.dados ? proximosDias(unidade.dados) : []), [unidade.dados]);
  useEffect(() => { if (dias.length && !dia) setDia(isoLocal(dias[0])); }, [dias, dia]);
  const horarios = useDados(
    () => (dia && podeAgendar ? api.get<{ data_hora: string; vagas: number }[]>(`/api/unidades/${id}/horarios`, { data: dia }) : Promise.resolve([])),
    [id, dia, podeAgendar],
  );
  useEffect(() => setHorario(""), [dia]);

  if (unidade.carregando && !unidade.dados) return <Carregando />;
  if (unidade.erro) return <ErroCarregar erro={unidade.erro} tentar={unidade.recarregar} />;
  const u = unidade.dados!;
  const consultas = u.servicos.filter((s) => s.categoria === "CONSULTA");
  const exames = u.servicos.filter((s) => s.categoria === "EXAME");

  async function agendar() {
    if (!servicoId) { setErro("Escolha a especialidade ou o exame."); return; }
    if (!horario) { setErro("Escolha um horário disponível."); return; }
    setErro(null);
    setEnviando(true);
    try {
      await api.post("/api/agendamentos", { unidade_id: u.id, servico_id: servicoId, data_hora: horario, observacoes: obs });
      toast("Agendamento confirmado. Você receberá um lembrete 24h antes.");
      navegar("/app/agendamentos");
    } catch (e) {
      setErro(mensagemDeErro(e));
      horarios.recarregar();
    } finally {
      setEnviando(false);
    }
  }

  const conteudo = (
    <>
      <Link className="voltar" to={publico ? "/rede" : "/app/rede"}><I.Seta width={16} /> Rede credenciada</Link>
      <TopoPagina titulo={u.nome} descricao={`${ROTULOS.tipoUnidade[u.tipo]} em ${u.bairro}, ${u.cidade}/${u.uf}`}
        acoes={<SeloNivel nivel={u.nivel_rede} texto={u.plano_minimo ? `Disponível a partir do plano ${u.plano_minimo}` : undefined} />} />
      {!u.ativo && <Aviso tipo="atencao">Esta unidade está descredenciada e não aceita novos agendamentos.</Aviso>}
      <div className="grade grade-2">
        <div className="pilha">
          <section className="painel">
            <p>{u.descricao}</p>
            <ul className="lista">
              <li><div className="principal"><strong>Endereço</strong>{u.endereco} – {u.bairro}, {u.cidade}/{u.uf}, CEP {u.cep.replace(/(\d{5})(\d{3})/, "$1-$2")}</div></li>
              <li><div className="principal"><strong>Funcionamento</strong>
                {u.pronto_socorro_24h ? "Pronto-socorro 24h, todos os dias" : `Segunda a sábado, das ${u.hora_abertura}h às ${u.hora_fechamento}h`}</div></li>
              <li><div className="principal"><strong>Contato</strong>{mascaraTelefone(u.telefone)}, {u.email}</div></li>
              {u.distancia_km !== null && <li><div className="principal"><strong>Distância</strong>{u.distancia_km.toFixed(1).replace(".", ",")} km de você</div></li>}
            </ul>
          </section>
          <section className="painel">
            <h2>Serviços</h2>
            {consultas.length > 0 && <><h3>Consultas</h3><p>{consultas.map((s) => s.nome).join(", ")}</p></>}
            {exames.length > 0 && <><h3>Exames</h3><p>{exames.map((s) => s.nome).join(", ")}</p></>}
          </section>
          <section className="painel">
            <div className="painel-titulo"><h2>Avaliações</h2><Estrelas nota={u.nota_media} total={u.total_avaliacoes} /></div>
            {avaliacoes.dados?.length === 0 && <p className="texto-fraco">Esta unidade ainda não recebeu avaliações.</p>}
            <ul className="lista">
              {avaliacoes.dados?.map((a) => (
                <li key={a.id} style={{ alignItems: "flex-start" }}>
                  <div className="principal">
                    <span className="estrelas" aria-label={`Nota ${a.nota}`}>{"★".repeat(a.nota)}{"☆".repeat(5 - a.nota)}</span>
                    {a.comentario && <p style={{ margin: "0.2rem 0" }}>{a.comentario}</p>}
                    <span className="texto-pequeno texto-fraco">{a.usuario_nome}{a.servico_nome ? `, ${a.servico_nome}` : ""}, {relativo(a.criado_em)}</span>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <div className="pilha">
          <section className="painel">
            <h2>Agendar</h2>
            {!podeAgendar ? (
              <Vazio titulo={usuario ? "Agendamento disponível para beneficiários" : "Entre para agendar"}
                acao={!usuario && <Link className="btn btn-primario" to="/login" state={{ de: `/app/unidades/${u.id}` }}>Entrar</Link>}>
                {!usuario && "Crie sua conta e escolha um plano para marcar consultas e exames nesta unidade."}
              </Vazio>
            ) : u.coberta_pelo_meu_plano === false ? (
              <Aviso tipo="atencao" acoes={<Link className="btn btn-secundario btn-pequeno" to="/app/planos">Ver planos</Link>}>
                Seu plano atual não cobre esta unidade. Ela está disponível a partir do plano {u.plano_minimo}.
              </Aviso>
            ) : (
              <>
                {erro && <Aviso tipo="erro">{erro}</Aviso>}
                <Campo id="servico" rotulo="Especialidade ou exame">
                  <select id="servico" value={servicoId} onChange={(e) => { setServicoId(e.target.value ? Number(e.target.value) : ""); setErro(null); }}>
                    <option value="">Selecione</option>
                    {consultas.length > 0 && <optgroup label="Consultas">{consultas.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</optgroup>}
                    {exames.length > 0 && <optgroup label="Exames">{exames.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</optgroup>}
                  </select>
                </Campo>
                <Campo id="dia" rotulo="Dia">
                  <select id="dia" value={dia} onChange={(e) => setDia(e.target.value)}>
                    {dias.map((d) => (
                      <option key={isoLocal(d)} value={isoLocal(d)}>
                        {d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" })}
                      </option>
                    ))}
                  </select>
                </Campo>
                <div className="rotulo" style={{ marginBottom: "0.4rem" }}>Horário</div>
                {horarios.carregando ? <Carregando texto="Buscando horários..." /> : horarios.dados?.length === 0 ? (
                  <p className="texto-fraco">Sem horários disponíveis em {data(dia)}. Escolha outro dia.</p>
                ) : (
                  <div className="horarios" role="group" aria-label="Horários disponíveis">
                    {horarios.dados?.map((h) => (
                      <button key={h.data_hora} type="button" className="horario" aria-pressed={horario === h.data_hora}
                        onClick={() => { setHorario(h.data_hora); setErro(null); }}>
                        {hora(h.data_hora)}<small>{h.vagas} vaga{h.vagas > 1 ? "s" : ""}</small>
                      </button>
                    ))}
                  </div>
                )}
                <div style={{ marginTop: "1rem" }}>
                  <Campo id="obs" rotulo="Observações (opcional)" dica="Ex.: primeira consulta, retorno, sintomas.">
                    <textarea id="obs" maxLength={500} value={obs} onChange={(e) => setObs(e.target.value)} />
                  </Campo>
                </div>
                <button className="btn btn-primario btn-bloco" onClick={agendar} disabled={enviando}>
                  {enviando ? "Agendando..." : "Confirmar agendamento"}
                </button>
              </>
            )}
          </section>
          <div className="painel" style={{ height: 280, padding: 0, overflow: "hidden" }}>
            <MapaUnidades unidades={[u]} destaque={u.id} linkBase={publico ? "/rede" : "/app/unidades"} />
          </div>
        </div>
      </div>
    </>
  );
  if (!publico) return conteudo;
  return (<><TopoPublico /><main className="secao" style={{ paddingTop: "1rem" }}>{conteudo}</main><RodapePublico /></>);
}
