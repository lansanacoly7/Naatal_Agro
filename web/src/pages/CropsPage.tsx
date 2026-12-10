import { useMemo, useState } from 'react';
import { CalendarClock, LandPlot, Smartphone, Sprout, TrendingUp, Wheat } from 'lucide-react';
import { useApi } from '../core/useApi';
import FilterBar from '../components/FilterBar';
import { Pager, SearchBox, useList } from '../components/paging';
import { useFilterQuery, usePeriod } from '../core/period';
import type { CropFigures, Overview } from '../core/enterprise';
import { date, fcfa, num } from '../core/format';
import { ChartCard, DataTable, RankedBars } from '../components/charts';
import { SkeletonDashboard, StatTile } from '../components/dashboard';
import { EmptyState, ErrorState, Money } from '../components/ui';

const STATUS_LABEL: Record<string, string> = { active: 'En cours', harvested: 'Récoltée' };
type Filter = 'all' | 'active' | 'harvested';

function shortDate(s: string) {
  return new Date(`${s}T00:00:00`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: '2-digit' });
}

export default function CropsPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery(['plot', 'crop']);
  const { data, error, loading, reload } = useApi<Overview>('/enterprise/overview/', query);
  const [filter, setFilter] = useState<Filter>('all');

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Cultures et récoltes</h1>
          <p>Avancement de chaque culture, rendement et rentabilité sur la période choisie.</p>
        </div>
      </div>
      <FilterBar scopes={['plot', 'crop']} />

      {error && !data ? (
        <div className="card"><ErrorState message={error} onRetry={reload} /></div>
      ) : !data ? (
        <SkeletonDashboard />
      ) : !data.crops.length ? (
        <div className="card">
          <EmptyState icon={<Sprout size={26} />} title="Aucune culture enregistrée">
            Les cultures se créent depuis l'application mobile Naatal Agro (menu « Mes cultures »).
            Une fois créées, leur avancement, leurs récoltes et leur rentabilité s'afficheront ici.
          </EmptyState>
        </div>
      ) : (
        <div className={`dash${loading ? ' is-refreshing' : ''}`}>
          <CropsDashboard o={data} filter={filter} setFilter={setFilter} />
        </div>
      )}
    </>
  );
}

function CropsDashboard({ o, filter, setFilter }: { o: Overview; filter: Filter; setFilter: (f: Filter) => void }) {
  const crops = o.crops;
  const active = crops.filter((c) => c.status === 'active');
  const activeArea = active.reduce((s, c) => s + c.area_ha, 0);
  const computable = crops.filter((c) => c.profit !== null);
  const totalProfit = computable.length ? computable.reduce((s, c) => s + (c.profit as number), 0) : null;
  const visible = filter === 'all' ? crops : crops.filter((c) => c.status === filter);

  const perHa = useMemo(() => crops
    .filter((c) => c.profit_per_ha !== null)
    .sort((a, b) => (b.profit_per_ha as number) - (a.profit_per_ha as number))
    .map((c) => ({ label: c.name, value: c.profit_per_ha as number, note: num(c.area_ha, 'ha') })), [crops]);
  const notComputable = crops.filter((c) => c.profit_per_ha === null);
  // Les cultures en cours d'abord, puis les récoltes les plus récentes
  const ordered = [...visible].sort((a, b) => (a.status === b.status
    ? b.expected_harvest_date.localeCompare(a.expected_harvest_date)
    : a.status === 'active' ? -1 : 1));
  const cycle = useList(ordered, (c) => `${c.name} ${c.crop_type} ${c.location}`, 10);

  return (
    <>
      <div className="tiles tiles-4">
        <StatTile label="Cultures en cours" value={num(active.length)} icon={<Sprout size={17} />}
          foot={<span>{num(crops.length)} culture(s) au total</span>} />
        <StatTile label="Surface en culture" value={num(activeArea, 'ha')} icon={<LandPlot size={17} />}
          foot={<span>cultures en cours uniquement</span>} />
        <StatTile label="Récoltes dans les 30 jours" value={num(o.upcoming_harvests.length)} icon={<CalendarClock size={17} />}
          foot={<span>{o.upcoming_harvests.length ? o.upcoming_harvests.map((h) => h.name).slice(0, 2).join(', ') : 'aucune prévue'}</span>} />
        <StatTile label="Bénéfice des cultures" value={fcfa(totalProfit)} icon={<TrendingUp size={17} />} emphasis
          foot={<span>ventes moins dépenses rattachées</span>} />
      </div>

      <section className="card">
        <header className="card-section-head">
          <div>
            <h2>Cycle de chaque culture</h2>
            <p className="muted small">De la date de semis à la récolte prévue. Chiffres en FCFA sur la période choisie.</p>
          </div>
          <SearchBox list={cycle} label="Chercher une culture ou une parcelle…" />
          <div className="segmented" role="group" aria-label="Filtrer par état">
            {([['all', 'Toutes'], ['active', 'En cours'], ['harvested', 'Récoltées']] as [Filter, string][]).map(([k, l]) => (
              <button key={k} type="button" className={filter === k ? 'on' : ''} onClick={() => setFilter(k)}>{l}</button>
            ))}
          </div>
        </header>
        {visible.length ? (
          <>
            <ul className="crop-list">{cycle.rows.map((c) => <CropRow key={c.id} c={c} />)}</ul>
            <Pager list={cycle} />
          </>
        ) : (
          <p className="muted small" style={{ padding: '0 20px 20px' }}>Aucune culture dans cet état.</p>
        )}
      </section>

      <div className="grid-1-1">
        <ChartCard title="Bénéfice par hectare" subtitle="Les 12 meilleures cultures de la période, en FCFA/ha (tout le détail dans « Tableau »)"
          table={<DataTable columns={[{ key: 'c', label: 'Culture' }, { key: 'a', label: 'Surface', align: 'right' }, { key: 'v', label: 'Bénéfice/ha', align: 'right' }]}
            rows={crops.map((c) => ({ c: c.name, a: num(c.area_ha, 'ha'), v: <Money value={c.profit_per_ha} /> }))} />}>
          {perHa.length ? <RankedBars rows={perHa.slice(0, 12)} format={fcfa} /> : <p className="muted small">Aucune culture n'a encore de vente ni de dépense sur la période.</p>}
          {notComputable.length > 0 && perHa.length > 0 && (
            <p className="muted small" style={{ marginTop: 14 }}>{notComputable.length} culture(s) sans vente ni dépense : bénéfice non calculable.</p>
          )}
        </ChartCard>

        <section className="card chart-card">
          <header className="chart-head"><div><h2>Rendements</h2><p className="muted small">Récoltes enregistrées sur la période, rapportées à la surface</p></div></header>
          <Yields crops={crops} />
        </section>
      </div>

      <p className="muted small" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
        <Smartphone size={14} /> Les cultures, activités et récoltes se saisissent sur l'application mobile ; elles apparaissent ici automatiquement.
      </p>
    </>
  );
}

function CropRow({ c }: { c: CropFigures }) {
  const done = c.status === 'harvested';
  const late = !done && c.days_to_harvest < 0;
  return (
    <li className="crop-row">
      <div className="crop-name">
        <strong title={c.name}>{c.name}</strong>
        <span className="muted small">{c.crop_type} · {num(c.area_ha, 'ha')}{c.location ? ` · ${c.location}` : ''}</span>
        <span>
          <span className={`badge ${done ? 'badge-muted' : late ? 'badge-warning' : 'badge-green'}`}>{STATUS_LABEL[c.status] || c.status}</span>
        </span>
      </div>
      <div className="cycle" aria-label={`Avancement ${c.progress_pct === null ? 'non calculable' : `${c.progress_pct} %`}`}>
        <div className="cycle-track">
          {c.progress_pct !== null && <div className={`cycle-fill${done ? ' done' : ''}`} style={{ width: `${c.progress_pct}%` }} />}
        </div>
        <div className="cycle-dates">
          <span>Semis {shortDate(c.planting_date)}</span>
          <span>{done ? 'Récoltée' : c.progress_pct === null ? 'non calculable' : `${c.progress_pct} %`}</span>
          <span>Récolte {shortDate(c.expected_harvest_date)}</span>
        </div>
        {!done && (
          <span className={`small ${late ? '' : 'muted'}`} style={late ? { color: 'var(--warning)', fontWeight: 600 } : undefined}>
            {late ? `Récolte prévue dépassée de ${-c.days_to_harvest} jour(s) : pensez à mettre à jour la culture.`
              : c.days_to_harvest === 0 ? "Récolte prévue aujourd'hui" : `Récolte dans ${c.days_to_harvest} jour(s) (${date(c.expected_harvest_date)})`}
          </span>
        )}
      </div>
      <div className="crop-fig"><span>Revenus</span><strong>{fcfa(c.revenue)}</strong></div>
      <div className="crop-fig"><span>Coûts</span><strong>{fcfa(c.costs)}</strong></div>
      <div className="crop-fig"><span>Bénéfice</span><strong><Money value={c.profit} /></strong></div>
    </li>
  );
}

function Yields({ crops }: { crops: CropFigures[] }) {
  const rows = crops.flatMap((c) => c.harvest.map((h) => ({ crop: c, h })));
  const paged = useList(rows, (r) => r.crop.name, 10);
  if (!rows.length) {
    return (
      <EmptyState icon={<Wheat size={24} />} title="Aucune récolte sur la période">
        Enregistrez vos récoltes dans l'application mobile pour suivre le rendement à l'hectare.
      </EmptyState>
    );
  }
  return (
    <div className="table-wrap" style={{ padding: '0 6px 8px' }}>
      <table className="table">
        <thead><tr><th>Culture</th><th style={{ textAlign: 'right' }}>Récolté</th><th style={{ textAlign: 'right' }}>Surface</th><th style={{ textAlign: 'right' }}>Rendement</th></tr></thead>
        <tbody>
          {paged.rows.map(({ crop, h }) => (
            <tr key={`${crop.id}-${h.unit}`}>
              <td><strong>{crop.name}</strong></td>
              <td style={{ textAlign: 'right' }}>{num(h.quantity, h.unit)}</td>
              <td style={{ textAlign: 'right' }}>{num(crop.area_ha, 'ha')}</td>
              <td style={{ textAlign: 'right' }}><strong>{h.yield_per_ha === null ? 'non calculable' : `${num(h.yield_per_ha)} ${h.unit}/ha`}</strong></td>
            </tr>
          ))}
        </tbody>
      </table>
      <Pager list={paged} />
    </div>
  );
}
