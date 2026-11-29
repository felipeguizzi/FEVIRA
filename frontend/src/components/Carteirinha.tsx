import { NIVEL_PLANO } from "../format";

/** Representação visual da carteirinha digital, na cor do nível do plano. */
export default function CartaoFevira({ nivel, numero, titular, plano, validade, empresa, invalida }: {
  nivel: number; numero: string; titular: string; plano?: string; validade?: string; empresa?: string | null;
  invalida?: boolean;
}) {
  const numeroFormatado = numero.replace(/^(FEV)(\d{4})(\d{4})(\d{5})$/, "$1 $2 $3 $4");
  return (
    <div className={`carteirinha nivel-${nivel}${invalida ? " invalida" : ""}`}
      role="img" aria-label={`Carteirinha Fevira ${plano ?? NIVEL_PLANO[nivel]} de ${titular}, número ${numero}`}>
      <div className="ct-topo">
        <span className="ct-marca">fevira</span>
        <span className="ct-plano">{plano ?? NIVEL_PLANO[nivel]}</span>
      </div>
      <div className="ct-numero">{numeroFormatado}</div>
      <div className="ct-rodape">
        <div>
          <strong>{titular}</strong>
          {empresa ? `Benefício ${empresa}` : "Titular"}
        </div>
        {validade && <div style={{ textAlign: "right" }}>Válida até<strong>{validade}</strong></div>}
      </div>
    </div>
  );
}
