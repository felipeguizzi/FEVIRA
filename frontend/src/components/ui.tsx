import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type DependencyList,
  type ReactNode,
} from "react";
import { mensagemDeErro } from "../api";
import { NIVEL_PLANO, ROTULOS } from "../format";
import * as I from "./Icones";

/* ------------------------------------------------------------------ dados assíncronos */
export function useDados<T>(carregar: () => Promise<T>, deps: DependencyList = []) {
  const [dados, setDados] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const ref = useRef(carregar);
  ref.current = carregar;

  const recarregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      setDados(await ref.current());
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    recarregar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { dados, erro, carregando, recarregar, setDados };
}

/* ------------------------------------------------------------------ toasts */
interface Toast { id: number; texto: string; erro?: boolean }
const ContextoToast = createContext<(texto: string, erro?: boolean) => void>(() => {});

export function ProvedorToast({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const mostrar = useCallback((texto: string, erro = false) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, texto, erro }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), erro ? 7000 : 4500);
  }, []);
  return (
    <ContextoToast.Provider value={mostrar}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast${t.erro ? " erro" : ""}`}>{t.texto}</div>
        ))}
      </div>
    </ContextoToast.Provider>
  );
}

export const useToast = () => useContext(ContextoToast);

/* ------------------------------------------------------------------ estados */
export const Carregando = ({ texto = "Carregando..." }: { texto?: string }) => (
  <div className="carregando" role="status">{texto}</div>
);

export function Aviso({ tipo = "info", children, acoes }: {
  tipo?: "erro" | "ok" | "info" | "atencao"; children: ReactNode; acoes?: ReactNode;
}) {
  return (
    <div className={`aviso aviso-${tipo}`} role={tipo === "erro" ? "alert" : undefined}>
      <div>{children}</div>
      {acoes && <div className="acoes">{acoes}</div>}
    </div>
  );
}

export function ErroCarregar({ erro, tentar }: { erro: string; tentar: () => void }) {
  return (
    <Aviso tipo="erro" acoes={<button className="btn btn-secundario btn-pequeno" onClick={tentar}>Tentar de novo</button>}>
      {erro}
    </Aviso>
  );
}

export function Vazio({ titulo, children, acao }: { titulo: string; children?: ReactNode; acao?: ReactNode }) {
  return (
    <div className="vazio">
      <h3>{titulo}</h3>
      {children && <p>{children}</p>}
      {acao}
    </div>
  );
}

/* ------------------------------------------------------------------ formulário */
export function Campo({ rotulo, erro, dica, children, id }: {
  rotulo: string; erro?: string; dica?: string; children: ReactNode; id: string;
}) {
  return (
    <div className={`campo${erro ? " com-erro" : ""}`}>
      <label htmlFor={id}>{rotulo}</label>
      {children}
      {dica && !erro && <span className="dica" id={`${id}-dica`}>{dica}</span>}
      {erro && <span className="erro-campo" id={`${id}-erro`}>{erro}</span>}
    </div>
  );
}

/* ------------------------------------------------------------------ modal */
export function Modal({ titulo, aberto, aoFechar, children, largura }: {
  titulo: string; aberto: boolean; aoFechar: () => void; children: ReactNode; largura?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!aberto) return;
    const anterior = document.activeElement as HTMLElement | null;
    ref.current?.querySelector<HTMLElement>("input, select, textarea, button:not(.fechar)")?.focus();
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && aoFechar();
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("keydown", tecla);
      anterior?.focus();
    };
  }, [aberto, aoFechar]);
  if (!aberto) return null;
  return (
    <div className="fundo-modal" onMouseDown={(e) => e.target === e.currentTarget && aoFechar()}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-modal" ref={ref}
        style={largura ? { width: `min(${largura}px, 100%)` } : undefined}>
        <div className="modal-topo">
          <h2 id="titulo-modal">{titulo}</h2>
          <button className="btn btn-fantasma fechar" onClick={aoFechar} aria-label="Fechar"><I.Xis width={20} /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function useConfirmar() {
  const [estado, setEstado] = useState<{ texto: string; resolver: (v: boolean) => void; perigo?: boolean } | null>(null);
  const confirmar = (texto: string, perigo = false) =>
    new Promise<boolean>((resolver) => setEstado({ texto, resolver, perigo }));
  const fechar = (v: boolean) => {
    estado?.resolver(v);
    setEstado(null);
  };
  const elemento = (
    <Modal titulo="Confirmar" aberto={!!estado} aoFechar={() => fechar(false)} largura={460}>
      <p>{estado?.texto}</p>
      <div className="linha-acoes fim">
        <button className="btn btn-secundario" onClick={() => fechar(false)}>Voltar</button>
        <button className={`btn ${estado?.perigo ? "btn-perigo" : "btn-primario"}`} onClick={() => fechar(true)}>Confirmar</button>
      </div>
    </Modal>
  );
  return { confirmar, elemento };
}

/* ------------------------------------------------------------------ selos */
const TOM_STATUS: Record<string, string> = {
  ATIVA: "ok", PAGA: "ok", REALIZADO: "ok", APROVADO: "ok", RESOLVIDO: "ok",
  PENDENTE_PAGAMENTO: "aviso", PENDENTE: "aviso", AGENDADO: "info", EM_ATENDIMENTO: "info", ABERTO: "aviso",
  SUSPENSA: "erro", VENCIDA: "erro", FALTOU: "erro", RECUSADO: "erro",
  CANCELADA: "", CANCELADO: "",
};
const TODOS_ROTULOS: Record<string, string> = {
  ...ROTULOS.assinatura, ...ROTULOS.fatura, ...ROTULOS.agendamento, ...ROTULOS.ticket, ...ROTULOS.pagamento,
};

export const SeloStatus = ({ status }: { status: string }) => (
  <span className={`selo ${TOM_STATUS[status] ? `selo-${TOM_STATUS[status]}` : ""}`}>{TODOS_ROTULOS[status] ?? status}</span>
);

export const SeloNivel = ({ nivel, texto }: { nivel: number; texto?: string }) => (
  <span className={`selo selo-nivel-${nivel}`} title={`Rede nível ${nivel}`}>{texto ?? `Rede ${NIVEL_PLANO[nivel]}`}</span>
);

export function Estrelas({ nota, total }: { nota: number | null; total?: number }) {
  if (nota === null) return <span className="texto-fraco texto-pequeno">Sem avaliações</span>;
  const cheias = Math.round(nota);
  return (
    <span className="texto-pequeno" aria-label={`Nota ${nota.toFixed(1)} de 5`}>
      <span className="estrelas" aria-hidden="true">{"★".repeat(cheias)}{"☆".repeat(5 - cheias)}</span>{" "}
      <strong>{nota.toFixed(1).replace(".", ",")}</strong>
      {total !== undefined && <span className="texto-fraco"> ({total})</span>}
    </span>
  );
}

export function BarraCota({ rotulo, usados, limite }: { rotulo: string; usados: number; limite: number | null }) {
  const pct = limite === null ? Math.min(usados * 10, 100) : limite === 0 ? 100 : Math.min((usados / limite) * 100, 100);
  return (
    <div className="cota">
      <div className="cota-topo">
        <span>{rotulo}</span>
        <strong className="numero">{limite === null ? `${usados} usadas (ilimitado)` : `${usados} de ${limite}`}</strong>
      </div>
      <div className={`barra${limite !== null && usados >= limite ? " cheia" : ""}`} role="progressbar"
        aria-valuenow={usados} aria-valuemin={0} aria-valuemax={limite ?? undefined} aria-label={rotulo}>
        <span style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function Paginacao({ pagina, total, porPagina, mudar }: {
  pagina: number; total: number; porPagina: number; mudar: (p: number) => void;
}) {
  const paginas = Math.max(1, Math.ceil(total / porPagina));
  if (paginas <= 1) return null;
  return (
    <nav className="paginacao" aria-label="Paginação">
      <span className="texto-fraco texto-pequeno">Página {pagina} de {paginas} ({total} registros)</span>
      <button className="btn btn-secundario btn-pequeno" disabled={pagina <= 1} onClick={() => mudar(pagina - 1)}>Anterior</button>
      <button className="btn btn-secundario btn-pequeno" disabled={pagina >= paginas} onClick={() => mudar(pagina + 1)}>Próxima</button>
    </nav>
  );
}

export function TopoPagina({ titulo, descricao, acoes }: { titulo: string; descricao?: ReactNode; acoes?: ReactNode }) {
  useEffect(() => {
    document.title = `${titulo} – Fevira`;
  }, [titulo]);
  return (
    <div className="topo-pagina">
      <div>
        <h1>{titulo}</h1>
        {descricao && <p>{descricao}</p>}
      </div>
      {acoes && <div className="linha-acoes">{acoes}</div>}
    </div>
  );
}

export function Indicador({ valor, nome }: { valor: ReactNode; nome: string }) {
  return (
    <div className="indicador">
      <div className="valor">{valor}</div>
      <div className="nome">{nome}</div>
    </div>
  );
}
