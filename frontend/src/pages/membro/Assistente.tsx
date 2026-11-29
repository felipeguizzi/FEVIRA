import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, mensagemDeErro } from "../../api";
import * as I from "../../components/Icones";
import { TopoPagina } from "../../components/ui";
import type { RespostaAssistente } from "../../types";

interface Mensagem { autor: "usuario" | "ia"; texto: string; acoes?: { rotulo: string; link: string }[] }
interface Historico { sugestoes: string[]; itens: { pergunta: string; resposta: string }[] }

/** Assistente virtual (IA de linguagem natural) que consulta os dados do próprio usuário (UC12). */
export default function Assistente() {
  const [mensagens, setMensagens] = useState<Mensagem[]>([]);
  const [sugestoes, setSugestoes] = useState<string[]>([]);
  const [texto, setTexto] = useState("");
  const [pensando, setPensando] = useState(false);
  const fim = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.get<Historico>("/api/ia/assistente/historico", { limite: 10 }).then((h) => {
      setSugestoes(h.sugestoes);
      const anteriores: Mensagem[] = h.itens.flatMap((i) => [{ autor: "usuario" as const, texto: i.pergunta }, { autor: "ia" as const, texto: i.resposta }]);
      setMensagens([...anteriores, { autor: "ia", texto: "Olá! Pergunte sobre seu plano, consultas, rede credenciada, faturas ou carteirinha." }]);
    }).catch(() => setMensagens([{ autor: "ia", texto: "Olá! Como posso ajudar?" }]));
  }, []);

  useEffect(() => { fim.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [mensagens, pensando]);

  async function perguntar(pergunta: string) {
    const limpa = pergunta.trim();
    if (!limpa || pensando) return;
    setTexto("");
    setMensagens((m) => [...m, { autor: "usuario", texto: limpa }]);
    setPensando(true);
    try {
      const r = await api.post<RespostaAssistente>("/api/ia/assistente", { mensagem: limpa.slice(0, 500) });
      setMensagens((m) => [...m, { autor: "ia", texto: r.resposta, acoes: r.acoes }]);
      if (r.sugestoes.length) setSugestoes(r.sugestoes);
    } catch (e) {
      setMensagens((m) => [...m, { autor: "ia", texto: mensagemDeErro(e) }]);
    } finally {
      setPensando(false);
    }
  }

  const enviar = (e: FormEvent) => { e.preventDefault(); perguntar(texto); };

  return (
    <>
      <TopoPagina titulo="Assistente virtual" descricao="Respostas automáticas com os seus dados. Para falar com uma pessoa, use o Suporte." />
      <section className="painel chat">
        <div className="chat-mensagens" aria-live="polite">
          {mensagens.map((m, i) => (
            <div key={i} className={`balao ${m.autor}`}>
              {m.texto}
              {m.acoes && m.acoes.length > 0 && (
                <div className="acoes-balao">
                  {m.acoes.map((a) => <Link key={a.link} className="btn btn-secundario btn-pequeno" to={a.link}>{a.rotulo}</Link>)}
                </div>
              )}
            </div>
          ))}
          {pensando && <div className="balao ia texto-fraco">Digitando...</div>}
          <div ref={fim} />
        </div>
        <div className="chips" style={{ marginBottom: "0.6rem" }}>
          {sugestoes.map((s) => <button key={s} type="button" className="chip" onClick={() => perguntar(s)}>{s}</button>)}
        </div>
        <form className="chat-entrada" onSubmit={enviar}>
          <label htmlFor="pergunta" className="sr-only">Sua pergunta</label>
          <input id="pergunta" className="entrada" placeholder="Ex.: tem dermatologista perto de mim?" value={texto}
            maxLength={500} onChange={(e) => setTexto(e.target.value)} autoComplete="off" />
          <button className="btn btn-primario" disabled={!texto.trim() || pensando} aria-label="Enviar"><I.Enviar width={18} /></button>
        </form>
      </section>
    </>
  );
}
