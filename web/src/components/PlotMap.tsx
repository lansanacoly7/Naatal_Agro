import { useEffect } from 'react';
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import type { PlotFigures } from '../core/enterprise';

// Centre par défaut : Sénégal (quand aucune parcelle n'a de position)
const SENEGAL: [number, number] = [14.5, -14.9];
const OSM_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">contributeurs OpenStreetMap</a>';

function cssVar(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  const key = points.map((p) => p.join(',')).join(';');
  useEffect(() => {
    if (points.length === 1) map.setView(points[0], 14);
    else if (points.length > 1) map.fitBounds(points, { padding: [40, 40], maxZoom: 15 });
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

/** Carte des parcelles (Leaflet + OpenStreetMap). Couleur = bénéfice, perte ou non calculable. */
export function PlotMap({ plots, selectedId, onSelect, theme }: {
  plots: PlotFigures[]; selectedId: string | null; onSelect: (id: string) => void; theme: string;
}) {
  const located = plots.filter((p) => p.latitude !== null && p.longitude !== null);
  const points = located.map((p) => [p.latitude as number, p.longitude as number] as [number, number]);
  const maxArea = Math.max(...located.map((p) => p.area_ha), 1);
  const colors = { gain: cssVar('--series-revenue'), loss: cssVar('--series-loss'), none: cssVar('--muted') };
  void theme; // relit les couleurs au changement de thème

  return (
    <MapContainer center={SENEGAL} zoom={7} scrollWheelZoom className="plot-map">
      <TileLayer url={OSM_URL} attribution={OSM_ATTRIBUTION} />
      <FitBounds points={points} />
      {located.map((p) => {
        const color = p.profit === null ? colors.none : p.profit < 0 ? colors.loss : colors.gain;
        const selected = p.id === selectedId;
        return (
          <CircleMarker key={p.id} center={[p.latitude as number, p.longitude as number]}
            radius={10 + 16 * Math.sqrt(p.area_ha / maxArea)}
            pathOptions={{ color: selected ? '#ffffff' : color, weight: selected ? 4 : 2, fillColor: color, fillOpacity: selected ? 0.85 : 0.6 }}
            eventHandlers={{ click: () => onSelect(p.id) }}>
            <Tooltip direction="top" offset={[0, -8]}>
              <strong>{p.name}</strong><br />{p.area_ha.toLocaleString('fr-FR')} ha
            </Tooltip>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}

function ClickToPick({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({ click: (e) => onPick(e.latlng.lat, e.latlng.lng) });
  return null;
}

/** Petite carte du formulaire : un clic place la parcelle. */
export function PositionPicker({ lat, lng, onPick }: { lat: number | null; lng: number | null; onPick: (lat: number, lng: number) => void }) {
  const has = lat !== null && lng !== null;
  return (
    <MapContainer center={has ? [lat as number, lng as number] : SENEGAL} zoom={has ? 14 : 7} className="pick-map">
      <TileLayer url={OSM_URL} attribution={OSM_ATTRIBUTION} />
      <ClickToPick onPick={onPick} />
      {has && <CircleMarker center={[lat as number, lng as number]} radius={9}
        pathOptions={{ color: '#ffffff', weight: 3, fillColor: cssVar('--series-revenue'), fillOpacity: 0.9 }} />}
    </MapContainer>
  );
}
