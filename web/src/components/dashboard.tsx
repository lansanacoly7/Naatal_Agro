import { ReactNode } from 'react';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import { NOT_COMPUTABLE } from '../core/format';

/** Sépare « 22 791 900 FCFA » en nombre + unité pour l'affichage en tuile. */
function splitUnit(value: string): [string, string | null] {
  const m = value.match(/^(.*?)\s(FCFA|ha|%)$/);
  return m ? [m[1], m[2]] : [value, null];
}

/** Évolution par rapport à la période précédente. `goodWhenUp=false` pour les dépenses. */
export function Delta({ value, goodWhenUp = true }: { value: number | null; goodWhenUp?: boolean }) {
  if (value === null || value === undefined) {
    return <span className="delta neutral" title="Pas de base de comparaison sur la période précédente">— {NOT_COMPUTABLE}</span>;
  }
  const up = value > 0;
  const flat = Math.abs(value) < 0.05;
  const good = flat ? null : up === goodWhenUp;
  const Icon = flat ? Minus : up ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={`delta ${good === null ? 'neutral' : good ? 'good' : 'bad'}`}>
      <Icon size={14} aria-hidden />
      {up ? '+' : ''}{value.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} %
      <span className="sr-only">{good === null ? 'stable' : good ? 'favorable' : 'défavorable'}</span>
    </span>
  );
}

export function StatTile({ label, value, icon, foot, emphasis = false }: {
  label: string; value: string; icon: ReactNode; foot?: ReactNode; emphasis?: boolean;
}) {
  const nc = value === NOT_COMPUTABLE;
  return (
    <div className={`card tile${emphasis ? ' tile-hero' : ''}`}>
      <div className="tile-top"><span className="tile-label">{label}</span><span className="tile-icon">{icon}</span></div>
      <div className={`tile-value${nc ? ' nc' : ''}`} title={value}>
        {nc ? value : (() => { const [n, u] = splitUnit(value); return <>{n}{u && <small> {u}</small>}</>; })()}
      </div>
      {foot && <div className="tile-foot">{foot}</div>}
    </div>
  );
}

export function SkeletonDashboard() {
  return (
    <div className="dash" aria-busy="true" aria-label="Chargement des indicateurs">
      <div className="tiles">{Array.from({ length: 6 }).map((_, i) => <div key={i} className="card tile"><div className="skeleton" style={{ height: 14, width: '60%' }} /><div className="skeleton" style={{ height: 30, width: '80%', marginTop: 14 }} /><div className="skeleton" style={{ height: 12, width: '40%', marginTop: 12 }} /></div>)}</div>
      <div className="grid-2-1"><div className="card skeleton" style={{ height: 340 }} /><div className="card skeleton" style={{ height: 340 }} /></div>
    </div>
  );
}
