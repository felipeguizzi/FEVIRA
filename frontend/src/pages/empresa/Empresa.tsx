import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, ApiError, mensagemDeErro } from "../../api";
import ListaPlanos from "../../components/ListaPlanos";
import {
  Aviso, Campo, Carregando, ErroCarregar, Indicador, Modal, SeloStatus, TopoPagina, useConfirmar, useDados, useToast, Vazio,
} from "../../components/ui";
import { brl, cpfValido, data, emailValido, mascaraCnpj, mascaraCpf, mascaraTelefone, ROTULOS } from "../../format";
import type { Colaborador, Empresa, Plano } from "../../types";

interface DashEmpresa {
  empresa: Empresa;
  colaboradores_por_status: Record<string, number>;
  faturas_abertas: { id: number; valor: number; vencimento: string; status: string; descricao: string }[];
  utilizacoes_mes: number;
  top_colaboradores: { nome: string; atendimentos: number }[];
  graficos: { meses: string[]; utilizacoes_por_mes: number[]; custo_por_mes: number[] };
}

export function InicioEmpresa() {
  const d = useDados(() => api.get<DashEmpresa>("/api/dashboard"));
  if (d.carregando && !d.dados) return <Carregando />;
  if (d.erro) return <ErroCarregar erro={d.erro} tentar={d.recarregar} />;
  const x = d.dados!;
  const serie = x.graficos.meses.map((m, i) => ({ mes: m, uso: x.graficos.utilizacoes_por_mes[i], custo: x.graficos.custo_por_mes[i] }));
  const pendentes = x.colaboradores_por_status.PENDENTE_PAGAMENTO ?? 0;
  return (
    <>
      <TopoPagina titulo={x.empresa.nome_fantasia} descricao={`${x.empresa.razao_social}, CNPJ ${mascaraCnpj(x.empresa.cnpj)}`}
        acoes={<Link className="btn btn-primario" to="/app/empresa/colaboradores">Gerenciar colaboradores</Link>} />
      {!x.empresa.plano && <Aviso tipo="info" acoes={<Link className="btn btn-primario btn-pequeno" to="/app/empresa/plano">Escolher plano</Link>}>Defina o plano corporativo para cadastrar colaboradores.</Aviso>}
      {pendentes > 0 && <Aviso tipo="atencao" acoes={<Link className="btn btn-secundario btn-pequeno" to="/app/empresa/colaboradores">Ver</Link>}>{pendentes} colaborador(es) aguardando a fatura de adesão para ativar o plano.</Aviso>}
      {x.faturas_abertas.map((f) => (
        <Aviso key={f.id} tipo={f.status === "VENCIDA" ? "erro" : "atencao"} acoes={<Link className="btn btn-primario btn-pequeno" to={`/app/pagamento/${f.id}`}>Pagar</Link>}>
          {f.descricao}: {brl(f.valor)}, vencimento {data(f.vencimento)}.
        </Aviso>
      ))}
      <div className="indicadores">
        <Indicador valor={x.empresa.colaboradores_ativos} nome="Colaboradores com plano ativo" />
        <Indicador valor={brl(x.empresa.valor_mensal_estimado)} nome={`Custo mensal estimado${x.empresa.desconto_percentual ? ` (${x.empresa.desconto_percentual}% de desconto)` : ""}`} />
        <Indicador valor={x.utilizacoes_mes} nome="Atendimentos neste mês" />
        <Indicador valor={x.empresa.plano?.nome ?? "-"} nome="Plano corporativo" />
      </div>
      <div className="grade grade-2">
        <section className="painel">
          <h2>Utilização da rede por mês</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={serie}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#dbe3e0" />
                <XAxis dataKey="mes" tickLine={false} axisLine={false} />
                <YAxis allowDecimals={false} width={30} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [v, "Atendimentos"]} />
                <Bar dataKey="uso" fill="#2c62a3" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="painel">
          <h2>Custo pago por mês</h2>
          <div className="grafico">
            <ResponsiveContainer>
              <BarChart data={serie}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#dbe3e0" />
                <XAxis dataKey="mes" tickLine={false} axisLine={false} />
                <YAxis width={70} tickFormatter={(v) => brl(v).replace(",00", "")} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [brl(Number(v)), "Pago"]} />
                <Bar dataKey="custo" fill="#12443d" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>
      <section className="painel" style={{ marginTop: "1rem" }}>
        <h2>Colaboradores que mais utilizaram (6 meses)</h2>
        {x.top_colaboradores.length === 0 ? <p className="texto-fraco">Sem utilizações registradas.</p> : (
          <ul className="lista">{x.top_colaboradores.map((c) => <li key={c.nome}><div className="principal">{c.nome}</div><strong className="numero">{c.atendimentos}</strong></li>)}</ul>
        )}
        <p className="texto-pequeno texto-fraco">Por privacidade (LGPD), a empresa vê apenas a quantidade de atendimentos, nunca especialidades ou diagnósticos.</p>
      </section>
    </>
  );
}

export function Colaboradores() {
  const empresa = useDados(() => api.get<Empresa>("/api/empresa"));
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const lista = useDados(() => api.get<Colaborador[]>("/api/empresa/colaboradores", { q, status }), [q, status]);
  const [aberto, setAberto] = useState(false);
  const [f, setF] = useState({ nome: "", email: "", cpf: "", data_nascimento: "", telefone: "" });
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [criado, setCriado] = useState<Colaborador | null>(null);
  const toast = useToast();
  const navegar = useNavigate();
  const { confirmar, elemento } = useConfirmar();
  const pendentes = lista.dados?.filter((c) => c.status_assinatura === "PENDENTE_PAGAMENTO").length ?? 0;

  async function adicionar(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.nome.trim().split(/\s+/).length < 2) v.nome = "Informe nome e sobrenome.";
    if (!emailValido(f.email)) v.email = "Informe um e-mail válido.";
    if (!cpfValido(f.cpf)) v.cpf = "CPF inválido.";
    if (!f.data_nascimento) v.data_nascimento = "Informe a data de nascimento.";
    setErros(v);
    if (Object.keys(v).length) return;
    try {
      const c = await api.post<Colaborador>("/api/empresa/colaboradores", { ...f, telefone: f.telefone || null });
      setCriado(c);
      setF({ nome: "", email: "", cpf: "", data_nascimento: "", telefone: "" });
      setErro(null);
      lista.recarregar();
      empresa.recarregar();
    } catch (err) {
      if (err instanceof ApiError) setErros(err.campos);
      setErro(mensagemDeErro(err));
    }
  }

  async function remover(c: Colaborador) {
    if (!(await confirmar(`Desvincular ${c.nome}? O plano corporativo dele(a) é cancelado imediatamente.`, true))) return;
    try {
      const r = await api.delete<{ mensagem: string }>(`/api/empresa/colaboradores/${c.usuario_id}`);
      toast(r.mensagem);
      lista.recarregar();
      empresa.recarregar();
    } catch (err) { toast(mensagemDeErro(err), true); }
  }

  async function gerarFatura() {
    try {
      const r = await api.post<{ fatura_id: number; mensagem: string }>("/api/empresa/faturas/gerar");
      toast(r.mensagem);
      navegar(`/app/pagamento/${r.fatura_id}`);
    } catch (err) { toast(mensagemDeErro(err), true); }
  }

  const semPlano = empresa.dados && !empresa.dados.plano;
  return (
    <>
      {elemento}
      <TopoPagina titulo="Colaboradores" descricao={empresa.dados?.plano ? `Plano corporativo: ${empresa.dados.plano.nome}. ${empresa.dados.desconto_percentual ? `Desconto atual de ${empresa.dados.desconto_percentual}% por volume.` : "Desconto de 10% a partir de 10 colaboradores e 15% a partir de 50."}` : undefined}
        acoes={<>
          {pendentes > 0 && <button className="btn btn-destaque" onClick={gerarFatura}>Gerar fatura de adesão ({pendentes})</button>}
          <button className="btn btn-primario" disabled={!!semPlano} onClick={() => { setAberto(true); setCriado(null); setErro(null); setErros({}); }}>Adicionar colaborador</button>
        </>} />
      {semPlano && <Aviso tipo="info" acoes={<Link className="btn btn-primario btn-pequeno" to="/app/empresa/plano">Escolher plano</Link>}>Defina o plano corporativo antes de cadastrar colaboradores.</Aviso>}
      <div className="filtros">
        <div className="campo"><label htmlFor="c-q">Buscar</label><input id="c-q" type="search" placeholder="Nome do colaborador" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div className="campo" style={{ maxWidth: 260 }}><label htmlFor="c-status">Situação do plano</label>
          <select id="c-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(ROTULOS.assinatura).filter(([v]) => v !== "CANCELADA").map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select></div>
      </div>
      <section className="painel">
        {lista.erro && <ErroCarregar erro={lista.erro} tentar={lista.recarregar} />}
        {lista.carregando && !lista.dados ? <Carregando /> : lista.dados?.length === 0 ? (
          <Vazio titulo="Nenhum colaborador">Adicione colaboradores para oferecer o benefício de saúde.</Vazio>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead><tr><th>Nome</th><th>CPF</th><th>Plano</th><th>Situação</th><th>Atendimentos no mês</th><th /></tr></thead>
              <tbody>
                {lista.dados?.map((c) => (
                  <tr key={c.usuario_id}>
                    <td>{c.nome}<div className="texto-pequeno texto-fraco">{c.email}</div></td>
                    <td>{c.cpf_mascarado}</td>
                    <td>{c.plano ?? "-"}</td>
                    <td>{c.status_assinatura ? <SeloStatus status={c.status_assinatura} /> : "-"}</td>
                    <td className="numero">{c.utilizacoes_mes}</td>
                    <td className="acoes"><button className="btn btn-perigo btn-pequeno" onClick={() => remover(c)}>Desvincular</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Modal titulo="Adicionar colaborador" aberto={aberto} aoFechar={() => setAberto(false)}>
        {criado ? (
          <>
            <Aviso tipo="ok">
              <p><strong>{criado.nome}</strong> foi cadastrado(a). O plano será ativado após o pagamento da fatura de adesão.</p>
              {criado.senha_temporaria && <p>Senha provisória para o primeiro acesso: <strong className="numero">{criado.senha_temporaria}</strong>. Repasse ao colaborador com segurança; ela não será exibida novamente.</p>}
            </Aviso>
            <div className="linha-acoes fim">
              <button className="btn btn-secundario" onClick={() => setCriado(null)}>Adicionar outro</button>
              <button className="btn btn-primario" onClick={() => setAberto(false)}>Concluir</button>
            </div>
          </>
        ) : (
          <form onSubmit={adicionar} noValidate>
            {erro && <Aviso tipo="erro">{erro}</Aviso>}
            <Campo id="c-nome" rotulo="Nome completo" erro={erros.nome}><input id="c-nome" value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} /></Campo>
            <div className="grade-form">
              <Campo id="c-email" rotulo="E-mail" erro={erros.email}><input id="c-email" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Campo>
              <Campo id="c-cpf" rotulo="CPF" erro={erros.cpf}><input id="c-cpf" inputMode="numeric" value={f.cpf} onChange={(e) => setF({ ...f, cpf: mascaraCpf(e.target.value) })} /></Campo>
            </div>
            <div className="grade-form">
              <Campo id="c-nasc" rotulo="Data de nascimento" erro={erros.data_nascimento}><input id="c-nasc" type="date" value={f.data_nascimento} onChange={(e) => setF({ ...f, data_nascimento: e.target.value })} /></Campo>
              <Campo id="c-tel" rotulo="Telefone (opcional)" erro={erros.telefone}><input id="c-tel" inputMode="tel" value={f.telefone} onChange={(e) => setF({ ...f, telefone: mascaraTelefone(e.target.value) })} /></Campo>
            </div>
            <div className="linha-acoes fim">
              <button type="button" className="btn btn-secundario" onClick={() => setAberto(false)}>Voltar</button>
              <button className="btn btn-primario">Cadastrar</button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}

export function PlanoEmpresa() {
  const empresa = useDados(() => api.get<Empresa>("/api/empresa"));
  const planos = useDados(() => api.get<Plano[]>("/api/planos"));
  const toast = useToast();
  const { confirmar, elemento } = useConfirmar();
  if ((empresa.carregando && !empresa.dados) || (planos.carregando && !planos.dados)) return <Carregando />;
  if (empresa.erro) return <ErroCarregar erro={empresa.erro} tentar={empresa.recarregar} />;
  const atual = empresa.dados!.plano;

  async function definir(p: Plano) {
    if (atual && !(await confirmar(`Mudar o plano corporativo para o ${p.nome}? Colaboradores já ativos mudam na próxima renovação de cada um.`))) return;
    try {
      empresa.setDados(await api.put<Empresa>("/api/empresa/plano", { plano_id: p.id }));
      toast(`Plano corporativo definido: ${p.nome}.`);
    } catch (e) { toast(mensagemDeErro(e), true); }
  }

  return (
    <>
      {elemento}
      <TopoPagina titulo="Plano corporativo" descricao="Um único plano para todos os colaboradores, com fatura única e desconto por volume." />
      <div className="indicadores">
        <Indicador valor="10%" nome="de desconto a partir de 10 colaboradores" />
        <Indicador valor="15%" nome="de desconto a partir de 50 colaboradores" />
        <Indicador valor={empresa.dados!.colaboradores_total} nome="colaboradores cadastrados" />
      </div>
      <ListaPlanos planos={planos.dados ?? []} atualId={atual?.id} acao={(p) => atual?.id === p.id
        ? <span className="texto-pequeno texto-fraco" style={{ textAlign: "center" }}>Plano atual da empresa</span>
        : <button className="btn btn-primario btn-bloco" onClick={() => definir(p)}>{atual ? `Mudar para o ${p.nome}` : `Escolher o ${p.nome}`}</button>} />
    </>
  );
}
