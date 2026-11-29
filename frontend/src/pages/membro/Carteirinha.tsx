import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import CartaoFevira from "../../components/Carteirinha";
import { Aviso, Carregando, ErroCarregar, SeloStatus, TopoPagina, useDados, Vazio } from "../../components/ui";
import { data } from "../../format";
import type { Carteirinha as TCarteirinha } from "../../types";

/** Carteirinha digital com QR Code assinado que se renova automaticamente (RF05 / UC05). */
export default function Carteirinha() {
  const c = useDados(() => api.get<TCarteirinha>("/api/carteirinha"));
  const [restante, setRestante] = useState(0);

  useEffect(() => {
    if (!c.dados?.qr_token) return;
    const total = c.dados.qr_expira_em_segundos;
    const inicio = Date.now();
    setRestante(total);
    const id = setInterval(() => {
      const r = Math.max(0, total - Math.floor((Date.now() - inicio) / 1000));
      setRestante(r);
      if (r <= 0) { clearInterval(id); c.recarregar(); }
    }, 1000);
    return () => clearInterval(id);
  }, [c.dados?.qr_token]); // eslint-disable-line react-hooks/exhaustive-deps

  if (c.carregando && !c.dados) return <Carregando />;
  if (c.erro) {
    return (
      <>
        <TopoPagina titulo="Carteirinha digital" />
        {c.erro.includes("emitida após") ? (
          <section className="painel">
            <Vazio titulo="Sua carteirinha ainda não foi emitida" acao={<Link className="btn btn-primario" to="/app/planos">Ver meu plano</Link>}>
              Ela fica disponível assim que o pagamento da primeira mensalidade é confirmado.
            </Vazio>
          </section>
        ) : <ErroCarregar erro={c.erro} tentar={c.recarregar} />}
      </>
    );
  }
  const d = c.dados!;
  const total = d.qr_expira_em_segundos;
  const min = Math.floor(restante / 60);
  const seg = String(restante % 60).padStart(2, "0");

  return (
    <>
      <TopoPagina titulo="Carteirinha digital" descricao="Apresente na recepção da unidade credenciada." acoes={<SeloStatus status={d.status_assinatura} />} />
      {!d.valida && (
        <Aviso tipo="erro" acoes={<Link className="btn btn-primario btn-pequeno" to="/app/faturas">Regularizar</Link>}>
          Carteirinha inválida: plano {d.status_assinatura === "SUSPENSA" ? "suspenso por falta de pagamento" : "inativo"}.
        </Aviso>
      )}
      <div className="grade grade-2" style={{ alignItems: "start" }}>
        <CartaoFevira nivel={d.nivel} numero={d.numero} titular={d.titular} plano={d.plano}
          validade={d.valida_ate ? data(d.valida_ate) : undefined} empresa={d.empresa} invalida={!d.valida} />
        <section className="painel">
          {d.valida && d.qr_token ? (
            <>
              <h2>QR Code</h2>
              <div className="qr-caixa">
                <div className="qr"><QRCodeSVG value={d.qr_token} size={180} level="M" title="QR Code da carteirinha" /></div>
                <div>
                  <div className="anel" style={{ ["--p" as string]: (restante / total) * 100 }} aria-hidden="true"><span>{min}:{seg}</span></div>
                  <p className="texto-pequeno texto-fraco" style={{ marginTop: "0.6rem", maxWidth: "26ch" }}>
                    O código se renova sozinho a cada {total / 60} minutos para impedir o uso de capturas de tela antigas.
                  </p>
                </div>
              </div>
            </>
          ) : <p className="texto-fraco">O QR Code fica disponível com o plano ativo.</p>}
          <ul className="lista" style={{ marginTop: "1rem" }}>
            <li><div className="principal"><strong>Número</strong><span className="numero">{d.numero}</span></div>
              <button className="btn btn-fantasma btn-pequeno" onClick={() => navigator.clipboard?.writeText(d.numero)}>Copiar</button></li>
            <li><div className="principal"><strong>CPF</strong>{d.cpf_mascarado ?? "-"}</div></li>
            <li><div className="principal"><strong>Emitida em</strong>{data(d.emitida_em)}</div></li>
          </ul>
          <p className="texto-pequeno texto-fraco">Sem conexão? Informe o número da carteirinha e um documento com foto na recepção.</p>
        </section>
      </div>
    </>
  );
}
