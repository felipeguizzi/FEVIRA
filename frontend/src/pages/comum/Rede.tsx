import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../../api";
import { useAuth } from "../../auth";
import MapaUnidades from "../../components/MapaUnidades";
import { Aviso, Carregando, ErroCarregar, Estrelas, Paginacao, SeloNivel, TopoPagina, useDados, Vazio } from "../../components/ui";
import { ROTULOS } from "../../format";
import type { Pagina, Servico, Unidade } from "../../types";
import { RodapePublico, TopoPublico } from "../publico/Inicio";

const POR_PAGINA = 10;

/** Pesquisa da rede credenciada com filtros, geolocalização e mapa (RF06 / UC03). */
export default function Rede({ publico = false }: { publico?: boolean }) {
  const { usuario } = useAuth();
  const [params, setParams] = useSearchParams();
  const [posicao, setPosicao] = useState<[number, number] | null>(
    usuario?.latitude != null && usuario.longitude != null ? [usuario.latitude, usuario.longitude] : null);
  const [avisoGeo, setAvisoGeo] = useState<string | null>(null);
  const [termo, setTermo] = useState(params.get("q") ?? "");
  const servicos = useDados(() => api.get<Servico[]>("/api/servicos"));

  const filtros = {
    q: params.get("q") ?? "",
    tipo: params.get("tipo") ?? "",
    servico: params.get("servico") ?? "",
    raio_km: params.get("raio") ?? "",
    ordenar: params.get("ordenar") ?? (posicao ? "distancia" : "relevancia"),
    somente_meu_plano: params.get("meu_plano") === "1",
    pagina: Number(params.get("pagina") ?? 1),
  };

  const unidades = useDados(() => api.get<Pagina<Unidade>>("/api/unidades", {
    ...filtros, raio_km: posicao ? filtros.raio_km : "", latitude: posicao?.[0], longitude: posicao?.[1],
    por_pagina: POR_PAGINA,
  }), [params.toString(), posicao?.[0], posicao?.[1]]);

  const mudar = (chave: string, valor: string) => {
    const novo = new URLSearchParams(params);
    if (valor) novo.set(chave, valor); else novo.delete(chave);
    if (chave !== "pagina") novo.delete("pagina");
    setParams(novo, { replace: true });
  };

  useEffect(() => {
    const t = setTimeout(() => termo !== filtros.q && mudar("q", termo.trim()), 400);
    return () => clearTimeout(t);
  }, [termo]); // eslint-disable-line react-hooks/exhaustive-deps

  function usarLocalizacao() {
    if (!navigator.geolocation) { setAvisoGeo("Seu navegador não permite localização."); return; }
    setAvisoGeo("Obtendo sua localização...");
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setPosicao([p.coords.latitude, p.coords.longitude]);
        setAvisoGeo(null);
        if (usuario) api.patch("/api/me", { latitude: p.coords.latitude, longitude: p.coords.longitude }).catch(() => {});
      },
      () => setAvisoGeo("Não foi possível obter sua localização. Verifique a permissão do navegador."),
      { enableHighAccuracy: false, timeout: 10000 },
    );
  }

  const base = publico ? "/rede" : "/app/unidades";
  const conteudo = (
    <>
      <TopoPagina titulo="Rede credenciada" descricao="Hospitais, clínicas e laboratórios. A cor indica o plano necessário para usar cada unidade."
        acoes={<button className="btn btn-secundario" onClick={usarLocalizacao}>Usar minha localização</button>} />
      {avisoGeo && <Aviso tipo="info">{avisoGeo}</Aviso>}
      <div className="filtros" role="search">
        <div className="campo">
          <label htmlFor="busca">Buscar</label>
          <input id="busca" type="search" placeholder="Nome, bairro ou cidade" value={termo} onChange={(e) => setTermo(e.target.value)} />
        </div>
        <div className="campo">
          <label htmlFor="servico">Especialidade ou exame</label>
          <select id="servico" value={filtros.servico} onChange={(e) => mudar("servico", e.target.value)}>
            <option value="">Todos</option>
            {servicos.dados?.map((s) => <option key={s.id} value={s.nome}>{s.nome}</option>)}
          </select>
        </div>
        <div className="campo">
          <label htmlFor="tipo">Tipo</label>
          <select id="tipo" value={filtros.tipo} onChange={(e) => mudar("tipo", e.target.value)}>
            <option value="">Todos</option>
            {Object.entries(ROTULOS.tipoUnidade).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
        {posicao && (
          <div className="campo">
            <label htmlFor="raio">Distância</label>
            <select id="raio" value={filtros.raio_km} onChange={(e) => mudar("raio", e.target.value)}>
              <option value="">Qualquer</option>
              {[2, 5, 10, 20].map((r) => <option key={r} value={r}>Até {r} km</option>)}
            </select>
          </div>
        )}
        <div className="campo">
          <label htmlFor="ordenar">Ordenar por</label>
          <select id="ordenar" value={filtros.ordenar} onChange={(e) => mudar("ordenar", e.target.value)}>
            <option value="relevancia">Relevância</option>
            {posicao && <option value="distancia">Mais perto</option>}
            <option value="nota">Melhor avaliadas</option>
            <option value="nome">Nome</option>
          </select>
        </div>
      </div>
      {usuario?.perfil === "MEMBRO" && (
        <div className="caixa-selecao">
          <input id="meu_plano" type="checkbox" checked={filtros.somente_meu_plano} onChange={(e) => mudar("meu_plano", e.target.checked ? "1" : "")} />
          <label htmlFor="meu_plano">Mostrar somente unidades cobertas pelo meu plano</label>
        </div>
      )}

      {unidades.erro && <ErroCarregar erro={unidades.erro} tentar={unidades.recarregar} />}
      <div className="rede">
        <div className="pilha" aria-live="polite">
          {unidades.carregando && !unidades.dados && <Carregando />}
          {unidades.dados && (
            <p className="texto-fraco texto-pequeno" style={{ margin: 0 }}>{unidades.dados.total} unidade(s) encontrada(s)</p>
          )}
          {unidades.dados?.itens.length === 0 && (
            <Vazio titulo="Nenhuma unidade encontrada">Tente remover algum filtro ou aumentar a distância.</Vazio>
          )}
          {unidades.dados?.itens.map((u) => (
            <Link key={u.id} to={`${base}/${u.id}`} className={`cartao-unidade nivel-${u.nivel_rede}${u.coberta_pelo_meu_plano === false ? " fora" : ""}`}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", alignItems: "flex-start" }}>
                <h3>{u.nome}</h3>
                <SeloNivel nivel={u.nivel_rede} texto={u.plano_minimo ? `A partir do ${u.plano_minimo}` : undefined} />
              </div>
              <div className="meta">
                <span>{ROTULOS.tipoUnidade[u.tipo]}</span>
                <span>{u.bairro}, {u.cidade}</span>
                {u.distancia_km !== null && <span className="numero">{u.distancia_km.toFixed(1).replace(".", ",")} km</span>}
                {u.pronto_socorro_24h && <span>Pronto-socorro 24h</span>}
              </div>
              <Estrelas nota={u.nota_media} total={u.total_avaliacoes} />
              {u.coberta_pelo_meu_plano === false && <span className="texto-pequeno" style={{ color: "var(--aviso)" }}>Não coberta pelo seu plano atual</span>}
            </Link>
          ))}
          {unidades.dados && (
            <Paginacao pagina={filtros.pagina} total={unidades.dados.total} porPagina={POR_PAGINA} mudar={(p) => mudar("pagina", String(p))} />
          )}
        </div>
        <div className="mapa" aria-label="Mapa das unidades">
          <MapaUnidades unidades={unidades.dados?.itens ?? []} minhaPosicao={posicao} linkBase={base} />
        </div>
      </div>
    </>
  );

  if (!publico) return conteudo;
  return (
    <>
      <TopoPublico />
      <main className="secao" style={{ paddingTop: "1rem" }}>{conteudo}</main>
      <RodapePublico />
    </>
  );
}
