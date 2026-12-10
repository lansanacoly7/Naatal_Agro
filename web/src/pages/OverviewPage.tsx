import { Link } from 'react-router-dom';
import {
  AlertOctagon, AlertTriangle, ArrowRight, CalendarClock, Info, LandPlot, Map, Percent, Sprout, Tractor,
  TrendingUp, Users, Wallet, Wheat,
} from 'lucide-react';
import { useApi } from '../core/useApi';
import { useAuth } from '../core/auth';
import FilterBar from '../components/FilterBar';
import { useFilterQuery, usePeriod } from '../core/period';
import type { Alert, Overview } from '../core/enterprise';
import { fcfa, num, pct, date } from '../core/format';
import { ChartCard, DataTable, Legend, LineChart, PolarityBars, RankedBars } from '../components/charts';
import { Delta, SkeletonDashboard, StatTile } from '../components/dashboard';
import { EmptyState, ErrorState } from '../components/ui';

const ALERT_ICON = { danger: AlertOctagon, warning: AlertTriangle, info: Info };
const ALERT_LABEL = { danger: 'Urgent', warning: 'À surveiller', info: 'Information' };

function monthLabels(monthly: Overview['monthly']) {
  const years = new Set(monthly.map((m) => m.month.slice(0, 4)));
  return monthly.map((m) => ({ ...m, short: years.size > 1 ? m.label : m.label.replace(/ \d{4}$/, '') }));
}

function isEmptyFarm(o: Overview) {
  const f = o.finance.current;
  return !o.plots_count && !f.revenue && !f.expenses && !o.workforce.headcount && !o.equipment.count && !o.crops.length;
}

export default function OverviewPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery(['plot', 'crop']);
  const { data, error, loading, reload } = useApi<Overview>('/enterprise/overview/', query);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Vue d'ensemble</h1>
          <p>Les chiffres clés de votre exploitation sur la période choisie, comparés à la période précédente.</p>
        </div>
      </div>
      <FilterBar scopes={['plot', 'crop']} />

      {error && !data ? (
        <div className="card"><ErrorState message={error} onRetry={reload} /></div>
      ) : !data ? (
        <SkeletonDashboard />
      ) : isEmptyFarm(data) ? (
        <FirstSteps />
      ) : (
        <div className={`dash${loading ? ' is-refreshing' : ''}`}>
          <Dashboard o={data} />
        </div>
      )}
    </>
  );
}

function Dashboard({ o }: { o: Overview }) {
  // Les alertes masquées dans les préférences ne sont pas affichées
  const { preferences } = useAuth();
  const alerts = o.alerts.filter((a) => !preferences.hidden_alerts.includes(a.kind));
  const f = o.finance.current;
  const prev = o.finance.previous;
  const monthly = monthLabels(o.monthly);
  const wf = o.workforce;

  const plotsKnown = o.plots.filter((p) => p.profit_per_ha !== null).sort((a, b) => (b.profit_per_ha ?? 0) - (a.profit_per_ha ?? 0));
  const plotsUnknown = o.plots.filter((p) => p.profit_per_ha === null);

  return (
    <>
      <div className="tiles">
        <StatTile emphasis label="Bénéfice net" icon={<TrendingUp size={18} />} value={fcfa(f.net_profit)}
          foot={<><Delta value={o.finance.change_pct.net_profit} /> <span>vs {fcfa(prev.net_profit)}</span></>} />
        <StatTile label="Chiffre d'affaires" icon={<Wallet size={18} />} value={fcfa(f.revenue)}
          foot={<><Delta value={o.finance.change_pct.revenue} /> <span>{f.sales_count} vente(s)</span></>} />
        <StatTile label="Dépenses" icon={<Wheat size={18} />} value={fcfa(f.expenses)}
          foot={<><Delta value={o.finance.change_pct.expenses} goodWhenUp={false} /> <span>vs {fcfa(prev.expenses)}</span></>} />
        <StatTile label="Marge nette" icon={<Percent size={18} />} value={pct(f.net_margin_pct)}
          foot={<span>Période précédente : {pct(prev.net_margin_pct)}</span>} />
        <StatTile label="Surface suivie" icon={<LandPlot size={18} />} value={num(o.area_ha, 'ha')}
          foot={<span>{o.plots_count} parcelle(s) · {o.finance.profit_per_ha === null ? 'bénéfice/ha non calculable' : `${fcfa(o.finance.profit_per_ha)}/ha`}</span>} />
        <StatTile label="Effectif actif" icon={<Users size={18} />} value={`${wf.headcount}`}
          foot={<span>Masse salariale : {wf.monthly_payroll === null ? 'non calculable' : `${fcfa(wf.monthly_payroll)}/mois`}
            {wf.monthly_payroll_unknown_count > 0 && ` (+${wf.monthly_payroll_unknown_count} non chiffré)`}</span>} />
      </div>

      <div className="grid-2-1">
        <ChartCard title="Revenus et dépenses par mois" subtitle="En FCFA"
          legend={<Legend items={[{ label: 'Revenus', color: 'var(--series-revenue)' }, { label: 'Dépenses', color: 'var(--series-expense)', dashed: true }]} />}
          table={<DataTable columns={[{ key: 'm', label: 'Mois' }, { key: 'r', label: 'Revenus', align: 'right' }, { key: 'e', label: 'Dépenses', align: 'right' }, { key: 'n', label: 'Bénéfice', align: 'right' }]}
            rows={monthly.map((m) => ({ m: m.label, r: fcfa(m.revenue), e: fcfa(m.expenses), n: fcfa(m.net_profit) }))} />}>
          <LineChart format={fcfa}
            data={monthly.map((m) => ({ label: m.short, revenue: m.revenue, expenses: m.expenses }))}
            series={[{ key: 'revenue', label: 'Revenus', color: 'var(--series-revenue)' }, { key: 'expenses', label: 'Dépenses', color: 'var(--series-expense)', dashed: true }]} />
        </ChartCard>
        <AlertsCard alerts={alerts} />
      </div>

      <div className="grid-1-1">
        <ChartCard title="Bénéfice net par mois" subtitle="Revenus moins dépenses, en FCFA"
          legend={<Legend items={[{ label: 'Bénéfice', color: 'var(--series-revenue)' }, { label: 'Perte', color: 'var(--series-loss)' }]} />}
          table={<DataTable columns={[{ key: 'm', label: 'Mois' }, { key: 'n', label: 'Bénéfice net', align: 'right' }]}
            rows={monthly.map((m) => ({ m: m.label, n: fcfa(m.net_profit) }))} />}>
          <PolarityBars height={300} format={fcfa} data={monthly.map((m) => ({ label: m.short, value: m.net_profit }))} />
        </ChartCard>
        <ChartCard title="Dépenses par catégorie" subtitle="Total de la période, en FCFA et en part du total"
          table={<DataTable columns={[{ key: 'c', label: 'Catégorie' }, { key: 'a', label: 'Montant', align: 'right' }, { key: 's', label: 'Part', align: 'right' }]}
            rows={o.expenses_by_category.map((c) => ({ c: c.label, a: fcfa(c.amount), s: pct(c.share_pct) }))} />}>
          {o.expenses_by_category.length ? (
            <RankedBars color="var(--series-expense)" format={fcfa}
              rows={o.expenses_by_category.map((c) => ({ label: c.label, value: c.amount, note: pct(c.share_pct) }))} />
          ) : <EmptyState icon={<Wheat size={24} />} title="Aucune dépense sur la période" />}
        </ChartCard>
      </div>

      <div className="grid-1-1">
        <ChartCard title="Bénéfice par hectare et par parcelle" subtitle="Les 10 meilleures parcelles, en FCFA/ha"
          action={<Link className="btn btn-ghost btn-sm" to="/parcelles">Parcelles <ArrowRight size={15} /></Link>}
          table={<DataTable columns={[{ key: 'p', label: 'Parcelle' }, { key: 'a', label: 'Surface', align: 'right' }, { key: 'b', label: 'Bénéfice', align: 'right' }, { key: 'h', label: 'Bénéfice/ha', align: 'right' }]}
            rows={o.plots.map((p) => ({ p: p.name, a: num(p.area_ha, 'ha'), b: fcfa(p.profit), h: fcfa(p.profit_per_ha) }))} />}>
          {o.plots.length ? (
            <>
              <RankedBars format={(v) => `${fcfa(v)}/ha`} rows={[...plotsKnown].sort((a, b) => (b.profit_per_ha as number) - (a.profit_per_ha as number)).slice(0, 10).map((p) => ({ label: p.name, value: p.profit_per_ha as number, note: `${num(p.area_ha)} ha` }))} />
              {plotsUnknown.length > 0 && (
                <p className="muted small" style={{ marginTop: 12 }}>
                  Non calculable (aucune culture rattachée) : {plotsUnknown.map((p) => p.name).join(', ')}.
                </p>
              )}
            </>
          ) : (
            <EmptyState icon={<Map size={24} />} title="Aucune parcelle"
              action={<Link className="btn btn-primary" to="/parcelles">Ajouter une parcelle</Link>}>
              Ajoutez vos parcelles pour voir leur rentabilité.
            </EmptyState>
          )}
        </ChartCard>
        <UpcomingCard o={o} />
      </div>
    </>
  );
}

function AlertsCard({ alerts }: { alerts: Alert[] }) {
  return (
    <section className="card chart-card alerts-card">
      <header className="chart-head">
        <div><h2>Alertes à traiter</h2><p className="muted small">{alerts.length ? `${alerts.length} point(s)` : 'Rien à signaler'}</p></div>
      </header>
      {alerts.length ? (
        <ul className="alert-list">
          {alerts.map((a, i) => {
            const Icon = ALERT_ICON[a.level];
            return (
              <li key={i} className={`al al-${a.level}`}>
                <Icon size={17} aria-hidden />
                <div><span className="al-tag">{ALERT_LABEL[a.level]}</span><p>{a.message}</p></div>
              </li>
            );
          })}
        </ul>
      ) : (
        <EmptyState icon={<Info size={24} />} title="Aucune alerte">Entretiens, stocks et récoltes sont à jour.</EmptyState>
      )}
    </section>
  );
}

function UpcomingCard({ o }: { o: Overview }) {
  const items = [
    ...o.upcoming_harvests.map((h) => ({ key: `h${h.id}`, icon: <Sprout size={16} />, title: `Récolte : ${h.name}`, sub: `${num(h.area_ha, 'ha')} · ${date(h.expected_harvest_date)}`, days: h.days })),
    ...o.equipment.maintenance_upcoming.map((e) => ({ key: `m${e.id}`, icon: <Tractor size={16} />, title: `Entretien : ${e.name}`, sub: `${e.type} · ${date(e.next_maintenance_date)}`, days: e.days })),
  ].sort((a, b) => a.days - b.days);
  return (
    <section className="card chart-card">
      <header className="chart-head"><div><h2>Dans les 30 prochains jours</h2><p className="muted small">Récoltes prévues et entretiens programmés</p></div></header>
      {items.length ? (
        <ul className="timeline">
          {items.slice(0, 8).map((i) => (
            <li key={i.key}>
              <span className="tl-icon">{i.icon}</span>
              <div className="tl-text"><strong>{i.title}</strong><span className="muted small">{i.sub}</span></div>
              <span className="tl-days">{i.days === 0 ? "aujourd'hui" : `J−${i.days}`}</span>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState icon={<CalendarClock size={24} />} title="Rien de prévu">Aucune récolte ni aucun entretien dans les 30 prochains jours.</EmptyState>
      )}
    </section>
  );
}

function FirstSteps() {
  const steps = [
    { to: '/parcelles', icon: <Map size={20} />, title: 'Ajoutez vos parcelles', text: 'Surface, position, sol et irrigation.' },
    { to: '/employes', icon: <Users size={20} />, title: 'Enregistrez vos employés', text: 'Postes, contrats et salaires.' },
    { to: '/materiel', icon: <Tractor size={20} />, title: 'Recensez votre matériel', text: 'Tracteurs, pompes, outils et entretiens.' },
  ];
  return (
    <div className="card card-pad">
      <EmptyState icon={<Sprout size={26} />} title="Votre exploitation est prête">
        Aucune donnée pour le moment : les indicateurs apparaîtront dès vos premières saisies. Les ventes et dépenses
        saisies dans l'application mobile sont reprises automatiquement.
      </EmptyState>
      <div className="first-steps">
        {steps.map((s) => (
          <Link key={s.to} to={s.to} className="first-step">
            <span className="state-icon" style={{ width: 44, height: 44 }}>{s.icon}</span>
            <span><strong>{s.title}</strong><span className="muted small">{s.text}</span></span>
            <ArrowRight size={18} />
          </Link>
        ))}
      </div>
    </div>
  );
}
