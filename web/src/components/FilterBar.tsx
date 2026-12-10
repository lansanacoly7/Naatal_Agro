import { useState } from 'react';
import { CalendarRange, Check, ListFilter, X } from 'lucide-react';
import { PRESETS, Period, ScopeKey, periodLabel, presetRange, usePeriod } from '../core/period';
import { useApi } from '../core/useApi';
import type { Plot } from '../core/enterprise';

/**
 * Barre de filtres, toujours visible en haut de l'écran : la période, puis la parcelle et la culture
 * sur les écrans qui savent les appliquer, et en clair ce que l'on est en train de regarder.
 */
export default function FilterBar({ scopes = [] }: { scopes?: ScopeKey[] }) {
  const { period, setPeriod, scope, setScope } = usePeriod();
  const [custom, setCustom] = useState<Period>(period);
  const [open, setOpen] = useState(false);
  const plots = useApi<Plot[]>(scopes.length ? '/enterprise/plots/' : null);

  const list = plots.data || [];
  const allCrops = list.flatMap((p) => p.crops.map((id, i) => ({ id, name: p.crop_names[i], plot: p.id, plotName: p.name })));
  const crops = allCrops.filter((c) => !scope.plot || c.plot === scope.plot).sort((a, b) => a.name.localeCompare(b.name, 'fr'));
  const activePlot = scopes.includes('plot') ? list.find((p) => p.id === scope.plot) : undefined;
  const activeCrop = scopes.includes('crop') ? allCrops.find((c) => c.id === scope.crop) : undefined;

  return (
    <section className="filterbar no-print" aria-label="Filtres">
      <div className="filter-row">
        <span className="filter-title"><CalendarRange size={18} /> Période</span>
        <div className="filter-pills" role="group" aria-label="Période">
          {PRESETS.map((p) => (
            <button key={p.key} type="button" aria-pressed={period.preset === p.key} className={`pill${period.preset === p.key ? ' on' : ''}`}
              onClick={() => { setPeriod(presetRange(p.key)); setOpen(false); }}>
              {period.preset === p.key && <Check size={15} />}{p.label}
            </button>
          ))}
          <button type="button" aria-expanded={open} aria-pressed={period.preset === 'custom'} className={`pill${period.preset === 'custom' ? ' on' : ''}`}
            onClick={() => { setCustom(period); setOpen((v) => !v); }}>
            {period.preset === 'custom' && <Check size={15} />}Choisir les dates
          </button>
        </div>
      </div>

      {open && (
        <form className="filter-row filter-dates" onSubmit={(e) => {
          e.preventDefault();
          if (custom.start && custom.end && custom.start <= custom.end) { setPeriod({ ...custom, preset: 'custom' }); setOpen(false); }
        }}>
          <label>Du <input className="input" type="date" value={custom.start} max={custom.end}
            onChange={(e) => setCustom({ ...custom, start: e.target.value })} required /></label>
          <label>Au <input className="input" type="date" value={custom.end} min={custom.start}
            onChange={(e) => setCustom({ ...custom, end: e.target.value })} required /></label>
          <button className="btn btn-primary" type="submit">Appliquer</button>
        </form>
      )}

      {scopes.length > 0 && (
        <div className="filter-row">
          <span className="filter-title"><ListFilter size={18} /> Afficher</span>
          {scopes.includes('plot') && (
            <label className={`filter-select${activePlot ? ' on' : ''}`}>
              <span>Parcelle</span>
              <select value={scope.plot} onChange={(e) => setScope({ plot: e.target.value, crop: '' })}>
                <option value="">Toutes les parcelles</option>
                {list.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </label>
          )}
          {scopes.includes('crop') && (
            <label className={`filter-select${activeCrop ? ' on' : ''}`}>
              <span>Culture</span>
              <select value={scope.crop} onChange={(e) => setScope({ ...scope, crop: e.target.value })}>
                <option value="">Toutes les cultures</option>
                {crops.map((c) => <option key={c.id} value={c.id}>{c.name.includes(c.plotName) ? c.name : `${c.name} — ${c.plotName}`}</option>)}
              </select>
            </label>
          )}
          {(activePlot || activeCrop) && (
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setScope({ plot: '', crop: '' })}>
              <X size={15} /> Tout afficher
            </button>
          )}
        </div>
      )}

      <p className="filter-summary" aria-live="polite">
        Vous regardez : <strong>{periodLabel(period)}</strong>
        {activePlot && <> · parcelle <strong>{activePlot.name}</strong></>}
        {activeCrop && <> · culture <strong>{activeCrop.name}</strong></>}
        {(activePlot || activeCrop) && <span className="muted"> — seules les ventes et dépenses rattachées à ces cultures sont comptées.</span>}
      </p>
    </section>
  );
}
