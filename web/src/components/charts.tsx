import { ReactNode, useEffect, useMemo, useRef, useState } from 'react';
import { Table2, LineChart as LineIcon } from 'lucide-react';

/* ------------------------------------------------------------------------------------------------
   Graphiques en SVG, sans bibliothèque :
   - traits de 2 px, marqueurs de 8 px avec anneau de surface, extrémités arrondies ancrées à la base ;
   - info-bulle au survol (réticule sur les courbes, par barre sur les histogrammes) ;
   - une seule échelle verticale ; grille discrète ; texte toujours dans les encres de texte ;
   - chaque graphique a sa vue « Tableau ».
   Couleurs : variables CSS --series-revenue / --series-expense / --series-loss (validées pour les
   daltonismes en clair et en sombre).
   ------------------------------------------------------------------------------------------------ */

export function compactFcfa(v: number): string {
  const a = Math.abs(v);
  const sign = v < 0 ? '−' : '';
  if (a >= 1e9) return `${sign}${(a / 1e9).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} Md`;
  if (a >= 1e6) return `${sign}${(a / 1e6).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} M`;
  if (a >= 1e3) return `${sign}${Math.round(a / 1e3).toLocaleString('fr-FR').replace(/\u202f/g, '\u00a0')} k`;
  return `${sign}${Math.round(a).toLocaleString('fr-FR')}`;
}

function niceTicks(min: number, max: number, count = 4): number[] {
  if (min === max) { max = min + 1; }
  const span = max - min;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= count) || 10 * mag;
  const start = Math.floor(min / step) * step;
  const ticks: number[] = [];
  for (let v = start; v <= max + step * 0.001; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  if (ticks[ticks.length - 1] < max) ticks.push(ticks[ticks.length - 1] + step);
  return ticks;
}

function useWidth<T extends HTMLElement>(): [React.RefObject<T>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

/* ---------- Carte de graphique (titre, unité, bascule Graphique/Tableau) ---------- */
export function ChartCard({ title, subtitle, legend, table, children, action }: {
  title: string; subtitle?: string; legend?: ReactNode; table?: ReactNode; children: ReactNode; action?: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  return (
    <section className="card chart-card">
      <header className="chart-head">
        <div>
          <h2>{title}</h2>
          {subtitle && <p className="muted small">{subtitle}</p>}
        </div>
        <div className="chart-actions">
          {action}
          {table && (
            <button className="btn btn-ghost btn-sm" onClick={() => setAsTable((v) => !v)} aria-pressed={asTable}>
              {asTable ? <><LineIcon size={15} /> Graphique</> : <><Table2 size={15} /> Tableau</>}
            </button>
          )}
        </div>
      </header>
      {!asTable && legend}
      <div className="chart-body">{asTable ? table : children}</div>
    </section>
  );
}

export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return (
    <ul className="legend">
      {items.map((i) => (
        <li key={i.label}>
          <svg width="18" height="10" aria-hidden>
            <line x1="1" y1="5" x2="17" y2="5" stroke={i.color} strokeWidth="2.5" strokeLinecap="round"
              strokeDasharray={i.dashed ? '4 3' : undefined} />
          </svg>
          {i.label}
        </li>
      ))}
    </ul>
  );
}

function Tooltip({ x, y, width, children }: { x: number; y: number; width: number; children: ReactNode }) {
  const left = Math.min(Math.max(x + 14, 0), Math.max(width - 210, 0));
  return <div className="chart-tooltip" style={{ left, top: Math.max(y - 10, 0) }} role="status">{children}</div>;
}

/* ---------- Courbes multi-séries ---------- */
export interface LineSeries { key: string; label: string; color: string; dashed?: boolean }

export function LineChart({ data, series, format, height = 260 }: {
  data: ({ label: string } & Record<string, number | string>)[]; series: LineSeries[];
  format: (v: number) => string; height?: number;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const m = { top: 14, right: 96, bottom: 30, left: 58 };
  const w = Math.max(width - m.left - m.right, 10);
  const h = height - m.top - m.bottom;

  const values = data.flatMap((d) => series.map((s) => Number(d[s.key]) || 0));
  const ticks = niceTicks(Math.min(0, ...values), Math.max(0, ...values));
  const yMin = ticks[0], yMax = ticks[ticks.length - 1];
  const x = (i: number) => (data.length <= 1 ? w / 2 : (i / (data.length - 1)) * w);
  const y = (v: number) => h - ((v - yMin) / (yMax - yMin || 1)) * h;

  // Étiquettes de fin de courbe, écartées si elles se chevauchent
  const ends = useMemo(() => {
    if (!data.length) return [];
    const last = data[data.length - 1];
    const items = series.map((s) => ({ s, y: y(Number(last[s.key]) || 0) })).sort((a, b) => a.y - b.y);
    for (let i = 1; i < items.length; i++) if (items[i].y - items[i - 1].y < 16) items[i].y = items[i - 1].y + 16;
    return items;
  }, [data, series, w, h, yMin, yMax]); // eslint-disable-line react-hooks/exhaustive-deps

  const labelEvery = Math.ceil(data.length / Math.max(1, Math.floor(w / 70)));

  function onMove(e: React.MouseEvent<SVGRectElement>) {
    const rect = (e.currentTarget as SVGRectElement).getBoundingClientRect();
    const px = e.clientX - rect.left;
    const i = data.length <= 1 ? 0 : Math.round((px / rect.width) * (data.length - 1));
    setHover(Math.max(0, Math.min(data.length - 1, i)));
  }

  return (
    <div ref={ref} className="chart" style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={series.map((s) => s.label).join(' et ')}>
          <g transform={`translate(${m.left},${m.top})`}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={0} x2={w} y1={y(t)} y2={y(t)} className={t === 0 ? 'grid-zero' : 'grid'} />
                <text x={-10} y={y(t)} className="axis-text" textAnchor="end" dominantBaseline="middle">{compactFcfa(t)}</text>
              </g>
            ))}
            {data.map((d, i) => (i % labelEvery === 0 || i === data.length - 1) && (
              <text key={d.label} x={x(i)} y={h + 20} className="axis-text" textAnchor="middle">{d.label}</text>
            ))}
            {series.map((s) => (
              <path key={s.key} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round"
                strokeDasharray={s.dashed ? '6 4' : undefined}
                d={data.map((d, i) => `${i ? 'L' : 'M'}${x(i)},${y(Number(d[s.key]) || 0)}`).join(' ')} />
            ))}
            {ends.map(({ s, y: ly }) => (
              <g key={s.key}>
                <circle cx={w + 8} cy={ly} r={3.5} fill={s.color} />
                <text x={w + 16} y={ly} className="end-label" dominantBaseline="middle">{s.label}</text>
              </g>
            ))}
            {hover !== null && (
              <g>
                <line x1={x(hover)} x2={x(hover)} y1={0} y2={h} className="crosshair" />
                {series.map((s) => (
                  <circle key={s.key} cx={x(hover)} cy={y(Number(data[hover][s.key]) || 0)} r={4}
                    fill={s.color} stroke="var(--surface)" strokeWidth={2} />
                ))}
              </g>
            )}
            <rect width={w} height={h} fill="transparent" onMouseMove={onMove} onMouseLeave={() => setHover(null)} />
          </g>
        </svg>
      )}
      {hover !== null && width > 0 && (
        <Tooltip x={m.left + x(hover)} y={m.top} width={width}>
          <strong>{data[hover].label}</strong>
          {series.map((s) => (
            <div key={s.key} className="tt-row">
              <span className="tt-key"><i style={{ background: s.color }} />{s.label}</span>
              <b>{format(Number(data[hover][s.key]) || 0)}</b>
            </div>
          ))}
        </Tooltip>
      )}
    </div>
  );
}

/* ---------- Histogramme à polarité (bénéfice / perte) ---------- */
export function PolarityBars({ data, format, height = 240, positiveLabel = 'Bénéfice', negativeLabel = 'Perte' }: {
  data: { label: string; value: number }[]; format: (v: number) => string; height?: number;
  positiveLabel?: string; negativeLabel?: string;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const m = { top: 12, right: 12, bottom: 30, left: 58 };
  const w = Math.max(width - m.left - m.right, 10);
  const h = height - m.top - m.bottom;
  const values = data.map((d) => d.value);
  const ticks = niceTicks(Math.min(0, ...values), Math.max(0, ...values));
  const yMin = ticks[0], yMax = ticks[ticks.length - 1];
  const y = (v: number) => h - ((v - yMin) / (yMax - yMin || 1)) * h;
  const band = w / Math.max(data.length, 1);
  const barW = Math.max(Math.min(band - 2, 36), 4); // 2 px d'écart entre barres voisines
  const labelEvery = Math.ceil(data.length / Math.max(1, Math.floor(w / 70)));

  function barPath(i: number, v: number) {
    const x0 = i * band + (band - barW) / 2;
    const top = y(Math.max(v, 0)), bottom = y(Math.min(v, 0));
    const r = Math.min(4, barW / 2, Math.abs(bottom - top));
    if (v >= 0) { // arrondi en haut (extrémité de la donnée), base droite sur zéro
      return `M${x0},${bottom} V${top + r} Q${x0},${top} ${x0 + r},${top} H${x0 + barW - r} Q${x0 + barW},${top} ${x0 + barW},${top + r} V${bottom} Z`;
    }
    return `M${x0},${top} V${bottom - r} Q${x0},${bottom} ${x0 + r},${bottom} H${x0 + barW - r} Q${x0 + barW},${bottom} ${x0 + barW},${bottom - r} V${top} Z`;
  }

  return (
    <div ref={ref} className="chart" style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={`${positiveLabel} ou ${negativeLabel.toLowerCase()} par période`}>
          <g transform={`translate(${m.left},${m.top})`}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={0} x2={w} y1={y(t)} y2={y(t)} className={t === 0 ? 'grid-zero' : 'grid'} />
                <text x={-10} y={y(t)} className="axis-text" textAnchor="end" dominantBaseline="middle">{compactFcfa(t)}</text>
              </g>
            ))}
            {data.map((d, i) => (
              <g key={d.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                <rect x={i * band} y={0} width={band} height={h} fill="transparent" />
                <path d={barPath(i, d.value)} fill={d.value < 0 ? 'var(--series-loss)' : 'var(--series-revenue)'}
                  opacity={hover === null || hover === i ? 1 : 0.55} />
                {(i % labelEvery === 0 || i === data.length - 1) && (
                  <text x={i * band + band / 2} y={h + 20} className="axis-text" textAnchor="middle">{d.label}</text>
                )}
              </g>
            ))}
          </g>
        </svg>
      )}
      {hover !== null && width > 0 && (
        <Tooltip x={m.left + hover * band + band / 2} y={m.top} width={width}>
          <strong>{data[hover].label}</strong>
          <div className="tt-row">
            <span className="tt-key">
              <i style={{ background: data[hover].value < 0 ? 'var(--series-loss)' : 'var(--series-revenue)' }} />
              {data[hover].value < 0 ? negativeLabel : positiveLabel}
            </span>
            <b>{format(data[hover].value)}</b>
          </div>
        </Tooltip>
      )}
    </div>
  );
}

/* ---------- Barres horizontales classées (une seule série) ---------- */
export function RankedBars({ rows, format, color = 'var(--series-revenue)' }: {
  rows: { label: string; value: number; note?: string }[]; format: (v: number) => string; color?: string;
}) {
  const max = Math.max(...rows.map((r) => Math.abs(r.value)), 1);
  return (
    <ul className="ranked">
      {rows.map((r, i) => (
        <li key={`${i}-${r.label}`} title={`${r.label} : ${format(r.value)}${r.note ? ` (${r.note})` : ''}`}>
          <div className="ranked-top">
            <span className="ranked-label">{r.label}</span>
            <span className="ranked-value">{format(r.value)}{r.note && <em> · {r.note}</em>}</span>
          </div>
          <div className="ranked-track">
            <div className="ranked-bar" style={{ width: `${(Math.abs(r.value) / max) * 100}%`, background: r.value < 0 ? 'var(--series-loss)' : color }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

/* ---------- Tableau simple pour la vue « Tableau » ---------- */
export function DataTable({ columns, rows }: {
  columns: { key: string; label: string; align?: 'right' }[]; rows: Record<string, ReactNode>[];
}) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr>{columns.map((c) => <th key={c.key} style={{ textAlign: c.align || 'left' }}>{c.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{columns.map((c) => <td key={c.key} style={{ textAlign: c.align || 'left' }}>{r[c.key]}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
