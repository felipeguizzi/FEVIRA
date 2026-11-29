import type { ReactNode } from "react";
import { brl } from "../format";
import type { Plano } from "../types";
import * as I from "./Icones";

/** Cartões de comparação de planos (UC02). */
export default function ListaPlanos({ planos, acao, atualId }: {
  planos: Plano[]; acao?: (p: Plano) => ReactNode; atualId?: number | null;
}) {
  return (
    <div className="planos" style={{ marginTop: "1rem" }}>
      {planos.map((p) => {
        const itens: [boolean, string][] = [
          [true, `${p.unidades_disponiveis} unidades da rede (nível ${p.nivel})`],
          [true, p.limite_consultas_mes === null ? "Consultas ilimitadas" : `${p.limite_consultas_mes} consultas por mês`],
          [true, p.limite_exames_mes === null ? "Exames ilimitados" : `${p.limite_exames_mes} exames por mês`],
          [p.inclui_pronto_socorro, "Pronto-socorro 24h"],
          [p.inclui_internacao, "Cobertura de internação"],
          [p.inclui_telemedicina, "Telemedicina"],
        ];
        return (
          <article key={p.id} className={`plano nivel-${p.nivel}${atualId === p.id ? " atual" : ""}`}>
            {atualId === p.id ? <span className="marcador-destaque">Seu plano atual</span>
              : p.destaque && <span className="marcador-destaque">Mais escolhido</span>}
            <h3>{p.nome}</h3>
            <div className="preco numero">{brl(p.preco_mensal)} <small>/mês</small></div>
            <p className="texto-fraco texto-pequeno" style={{ margin: 0 }}>{p.descricao}</p>
            <ul>
              {itens.map(([tem, texto]) => (
                <li key={texto} className={tem ? "" : "nao"}>
                  {tem ? <I.Check /> : <I.Xis />}
                  <span>{tem ? texto : `Sem ${texto.charAt(0).toLowerCase()}${texto.slice(1)}`}</span>
                </li>
              ))}
            </ul>
            {acao && <div className="rodape">{acao(p)}</div>}
          </article>
        );
      })}
    </div>
  );
}
