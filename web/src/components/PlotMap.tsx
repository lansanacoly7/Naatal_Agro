import { useEffect, useState } from 'react';
import { CircleMarker, MapContainer, Marker, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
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

const CLUSTER_PIXELS = 70;   // deux parcelles plus proches que cela à l'écran sont regroupées
const DETAIL_ZOOM = 15;      // à partir de ce zoom, chaque parcelle est montrée

/** Regroupe les parcelles voisines à ce niveau de zoom. */
function groupPlots(map: L.Map, plots: PlotFigures[], zoom: number) {
  const groups: { center: L.Point; plots: PlotFigures[] }[] = [];
  for (const plot of plots) {
    const point = map.project([plot.latitude as number, plot.longitude as number], zoom);
    const near = zoom < DETAIL_ZOOM ? groups.find((g) => g.center.distanceTo(point) < CLUSTER_PIXELS) : undefined;
    if (!near) {
      groups.push({ center: point, plots: [plot] });
      continue;
    }
    const n = near.plots.length;
    near.center = L.point((near.center.x * n + point.x) / (n + 1), (near.center.y * n + point.y) / (n + 1));
    near.plots.push(plot);
  }
  return groups;
}

function PlotLayer({ plots, selectedId, onSelect, colors }: {
  plots: PlotFigures[]; selectedId: string | null; onSelect: (id: string) => void;
  colors: { gain: string; loss: string; none: string };
}) {
  const map = useMap();
  const [zoom, setZoom] = useState(() => map.getZoom());
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) });
  const maxArea = Math.max(...plots.map((p) => p.area_ha), 1);

  return (
    <>
      {groupPlots(map, plots, zoom).map((group) => {
        if (group.plots.length > 1) {
          const count = group.plots.length;
          const area = group.plots.reduce((sum, p) => sum + p.area_ha, 0);
          const losses = group.plots.filter((p) => p.profit !== null && p.profit < 0).length;
          const size = Math.min(40 + count, 64);
          const holdsSelected = group.plots.some((p) => p.id === selectedId);
          const bounds = L.latLngBounds(group.plots.map((p) => [p.latitude as number, p.longitude as number]));
          const zoomIn = () => map.setView(bounds.getCenter(),
            Math.min(DETAIL_ZOOM, Math.max(map.getBoundsZoom(bounds, false, L.point(80, 80)), map.getZoom() + 1)));
          return (
            <Marker key={`group-${group.plots[0].id}-${count}-${holdsSelected}`} position={map.unproject(group.center, zoom)}
              icon={L.divIcon({
                className: ['plot-cluster', losses && 'plot-cluster-loss', holdsSelected && 'plot-cluster-selected'].filter(Boolean).join(' '),
                html: `<span>${count}</span>`, iconSize: [size, size],
              })}
              eventHandlers={{ click: zoomIn }}>
              <Tooltip direction="top" offset={[0, -size / 2]}>
                <strong>{count} parcelles</strong><br />{area.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} ha
                {losses > 0 && <><br />{losses} en perte</>}
                <br />Cliquez pour zoomer
              </Tooltip>
            </Marker>
          );
        }
        const p = group.plots[0];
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
    </>
  );
}

/** Carte des parcelles (Leaflet + OpenStreetMap). Couleur = bénéfice, perte ou non calculable. */
export function PlotMap({ plots, selectedId, onSelect, theme }: {
  plots: PlotFigures[]; selectedId: string | null; onSelect: (id: string) => void; theme: string;
}) {
  const located = plots.filter((p) => p.latitude !== null && p.longitude !== null);
  const points = located.map((p) => [p.latitude as number, p.longitude as number] as [number, number]);
  const colors = { gain: cssVar('--series-revenue'), loss: cssVar('--series-loss'), none: cssVar('--muted') };
  void theme; // relit les couleurs au changement de thème

  return (
    <MapContainer center={SENEGAL} zoom={7} scrollWheelZoom className="plot-map">
      <TileLayer url={OSM_URL} attribution={OSM_ATTRIBUTION} />
      <PlotLayer plots={located} selectedId={selectedId} onSelect={onSelect} colors={colors} />
      <FitBounds points={points} />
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
