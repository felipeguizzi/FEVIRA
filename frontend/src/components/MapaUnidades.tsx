import "leaflet/dist/leaflet.css";
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";
import { useEffect } from "react";
import { Link } from "react-router-dom";
import { ROTULOS } from "../format";
import type { Unidade } from "../types";

const COR_NIVEL: Record<number, string> = { 1: "#5f8a58", 2: "#2c62a3", 3: "#6a3d99" };

function Enquadrar({ pontos }: { pontos: [number, number][] }) {
  const mapa = useMap();
  useEffect(() => {
    if (pontos.length === 1) mapa.setView(pontos[0], 14);
    else if (pontos.length > 1) mapa.fitBounds(pontos, { padding: [30, 30], maxZoom: 14 });
  }, [mapa, JSON.stringify(pontos)]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

/** Mapa (OpenStreetMap) com as unidades coloridas pelo nível de rede e a posição do usuário. */
export default function MapaUnidades({ unidades, minhaPosicao, destaque, linkBase = "/app/unidades" }: {
  unidades: Unidade[]; minhaPosicao?: [number, number] | null; destaque?: number | null; linkBase?: string;
}) {
  const pontos: [number, number][] = unidades.map((u) => [u.latitude, u.longitude]);
  if (minhaPosicao) pontos.push(minhaPosicao);
  const centro: [number, number] = pontos[0] ?? [-23.5505, -46.6333];
  return (
    <MapContainer center={centro} zoom={12} style={{ height: "100%", width: "100%" }} scrollWheelZoom>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <Enquadrar pontos={pontos} />
      {minhaPosicao && (
        <CircleMarker center={minhaPosicao} radius={9} pathOptions={{ color: "#fff", weight: 3, fillColor: "#f2c14e", fillOpacity: 1 }}>
          <Popup>Você está aqui</Popup>
        </CircleMarker>
      )}
      {unidades.map((u) => (
        <CircleMarker key={u.id} center={[u.latitude, u.longitude]} radius={u.id === destaque ? 12 : 8}
          pathOptions={{ color: "#fff", weight: 2, fillColor: COR_NIVEL[u.nivel_rede], fillOpacity: u.coberta_pelo_meu_plano === false ? 0.45 : 0.95 }}>
          <Popup>
            <strong>{u.nome}</strong><br />
            {ROTULOS.tipoUnidade[u.tipo]}, {u.bairro}<br />
            <Link to={`${linkBase}/${u.id}`}>Ver unidade</Link>
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
