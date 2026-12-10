import { useState } from 'react';
import { AlertCircle, Download, FileText, Printer } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import FilterBar from '../components/FilterBar';
import { periodLabel, useFilterQuery, usePeriod } from '../core/period';
import type { Overview } from '../core/enterprise';
import { date, fcfa, num, pct } from '../core/format';
import { ErrorState, Logo, Money, Spinner } from '../components/ui';

const SECTIONS: [string, string][] = [
  ['finances', 'Synthèse financière'], ['monthly', 'Évolution mensuelle'], ['expenses', 'Dépenses par catégorie'],
  ['plots', 'Parcelles'], ['crops', 'Cultures'], ['workforce', 'Main-d\'œuvre'], ['equipment', 'Matériel'], ['stock', 'Stock'],
];

type Report = Overview & { sections: string[] };

export default function ReportsPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery(['plot', 'crop']);
  const [chosen, setChosen] = useState<string[]>(SECTIONS.map(([k]) => k));
  const [downloading, setDownloading] = useState(false);
  const [dlError, setDlError] = useState<string | null>(null);
  const params = { ...query, sections: chosen.join(',') };
  const { data, error, loading, reload } = useApi<Report>(chosen.length ? '/enterprise/reports/' : null, params);

  const toggle = (k: string) => setChosen((c) => (c.includes(k) ? c.filter((x) => x !== k) : SECTIONS.map(([s]) => s).filter((s) => s === k || c.includes(s))));

  async function downloadCsv() {
    setDownloading(true); setDlError(null);
    try {
      const res = await api.get('/enterprise/reports/', { params: { ...params, export: 'csv' }, responseType: 'blob' });
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement('a');
      a.href = url; a.download = `rapport-naatal-${period.start}-au-${period.end}.csv`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setDlError(errorMessage(e)); } finally { setDownloading(false); }
  }

  function print() {
    // Impression toujours en clair, quel que soit le thème affiché
    const root = document.documentElement;
    const previous = root.getAttribute('data-theme');
    root.setAttribute('data-theme', 'light');
    const restore = () => { if (previous) root.setAttribute('data-theme', previous); window.removeEventListener('afterprint', restore); };
    window.addEventListener('afterprint', restore);
    window.print();
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Rapports</h1>
          <p>Choisissez la période et les rubriques, puis imprimez le rapport (ou enregistrez-le en PDF) ou téléchargez-le pour Excel.</p>
        </div>
      </div>
      <FilterBar scopes={['plot', 'crop']} />

      <section className="card no-print" style={{ marginBottom: 20 }}>
        <div className="report-controls">
          <div className="check-grid" role="group" aria-label="Rubriques du rapport">
            {SECTIONS.map(([k, l]) => (
              <label key={k} className="check"><input type="checkbox" checked={chosen.includes(k)} onChange={() => toggle(k)} /><span><strong>{l}</strong></span></label>
            ))}
          </div>
          <div className="actions">
            <button className="btn btn-primary" onClick={print} disabled={!data || !chosen.length}><Printer size={17} /> Imprimer / PDF</button>
            <button className="btn btn-secondary" onClick={downloadCsv} disabled={!chosen.length || downloading}><Download size={17} /> {downloading ? 'Préparation…' : 'Télécharger (CSV pour Excel)'}</button>
          </div>
          {dlError && <div className="alert alert-danger"><AlertCircle size={16} /><span>{dlError}</span></div>}
        </div>
      </section>

      {!chosen.length ? (
        <div className="card"><p className="muted" style={{ padding: 24 }}>Cochez au moins une rubrique pour composer le rapport.</p></div>
      ) : error && !data ? (
        <div className="card"><ErrorState message={error} onRetry={reload} /></div>
      ) : !data ? (
        <div className="card"><Spinner label="Préparation du rapport…" /></div>
      ) : (
        <article className={`card report-sheet${loading ? ' is-refreshing' : ''}`} style={loading ? { opacity: 0.6 } : undefined}>
          <header>
            <div>
              <p className="muted small" style={{ fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em' }}>Rapport d'activité</p>
              <h1 style={{ fontSize: '1.5rem' }}>{data.farm.name}</h1>
              <p className="muted">{data.farm.region ? `${data.farm.region} · ` : ''}{periodLabel(data.period)}</p>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 800 }}><Logo size={30} /> Naatal Agro</div>
              <p className="muted small">Établi le {date(data.generated_at)}</p>
            </div>
          </header>
          <ReportBody r={data} />
          <footer className="muted small" style={{ borderTop: '1px solid var(--border)', paddingTop: 12 }}>
            <FileText size={13} style={{ verticalAlign: '-2px' }} /> Chiffres calculés à partir des ventes, dépenses, salaires et entretiens enregistrés dans Naatal Agro.
            « non calculable » signifie qu'une donnée nécessaire manque (par exemple aucune vente ou aucune surface renseignée).
          </footer>
        </article>
      )}
    </>
  );
}

function ReportBody({ r }: { r: Report }) {
  const has = (k: string) => r.sections.includes(k);
  const f = r.finance.current, p = r.finance.previous;
  return (
    <>
      {has('finances') && (
        <section>
          <h2>Synthèse financière</h2>
          <div className="report-kv">
            <div><span>Revenus</span><strong>{fcfa(f.revenue)}</strong></div>
            <div><span>dont ventes</span><strong>{fcfa(f.sales_revenue)}</strong></div>
            <div><span>Dépenses</span><strong>{fcfa(f.expenses)}</strong></div>
            <div><span>Bénéfice net</span><strong><Money value={f.net_profit} /></strong></div>
            <div><span>Marge nette</span><strong>{pct(f.net_margin_pct)}</strong></div>
            <div><span>Bénéfice par hectare</span><strong><Money value={r.finance.profit_per_ha} /></strong></div>
          </div>
          <p className="muted small" style={{ marginTop: 8 }}>
            Période précédente ({date(r.period.previous_start)} – {date(r.period.previous_end)}) : revenus {fcfa(p.revenue)}, dépenses {fcfa(p.expenses)},
            bénéfice net {fcfa(p.net_profit)}.
          </p>
        </section>
      )}
      {has('monthly') && (
        <Table title="Évolution mensuelle" head={['Mois', 'Revenus', 'Dépenses', 'Bénéfice net']}
          rows={r.monthly.map((m) => [m.label, fcfa(m.revenue), fcfa(m.expenses), <Money value={m.net_profit} />])} />
      )}
      {has('expenses') && (
        <Table title="Dépenses par catégorie" head={['Catégorie', 'Montant', 'Part']} empty="Aucune dépense sur la période."
          rows={r.expenses_by_category.map((c) => [c.label, fcfa(c.amount), pct(c.share_pct)])} />
      )}
      {has('plots') && (
        <Table title="Parcelles" head={['Parcelle', 'Surface', 'Revenus', 'Coûts', 'Bénéfice', 'Bénéfice/ha']} empty="Aucune parcelle enregistrée."
          rows={r.plots.map((x) => [x.name, num(x.area_ha, 'ha'), fcfa(x.revenue), fcfa(x.costs), <Money value={x.profit} />, <Money value={x.profit_per_ha} />])} />
      )}
      {has('crops') && (
        <Table title="Cultures" head={['Culture', 'Surface', 'Récolte prévue', 'Revenus', 'Coûts', 'Bénéfice', 'Rendement']} empty="Aucune culture enregistrée."
          rows={r.crops.map((c) => [c.name, num(c.area_ha, 'ha'), date(c.expected_harvest_date), fcfa(c.revenue), fcfa(c.costs), <Money value={c.profit} />,
            c.harvest.length ? c.harvest.map((h) => (h.yield_per_ha === null ? 'non calculable' : `${num(h.yield_per_ha)} ${h.unit}/ha`)).join(', ') : '—'])} />
      )}
      {has('workforce') && (
        <section>
          <h2>Main-d'œuvre</h2>
          <div className="report-kv">
            <div><span>Employés actifs</span><strong>{num(r.workforce.headcount)}</strong></div>
            <div><span>Masse salariale mensuelle</span><strong>{fcfa(r.workforce.monthly_payroll)}</strong></div>
            <div><span>Salaires versés</span><strong>{fcfa(r.workforce.paid_in_period)}</strong></div>
            <div><span>Main-d'œuvre par hectare</span><strong>{fcfa(r.workforce.labour_cost_per_ha)}</strong></div>
          </div>
          {r.workforce.monthly_payroll_unknown_count > 0 && <p className="muted small" style={{ marginTop: 8 }}>Masse salariale hors {r.workforce.monthly_payroll_unknown_count} journalier(s) sans nombre de jours par mois.</p>}
        </section>
      )}
      {has('equipment') && (
        <section>
          <h2>Matériel</h2>
          <div className="report-kv">
            <div><span>Matériels</span><strong>{num(r.equipment.count)}</strong></div>
            <div><span>Valeur d'achat</span><strong>{fcfa(r.equipment.purchase_value)}</strong></div>
            <div><span>Coût des entretiens</span><strong>{fcfa(r.equipment.maintenance_cost_in_period)}</strong></div>
            <div><span>Entretiens en retard</span><strong>{num(r.equipment.maintenance_overdue.length)}</strong></div>
          </div>
          {r.equipment.maintenance_overdue.length > 0 && (
            <p className="small" style={{ marginTop: 8 }}>En retard : {r.equipment.maintenance_overdue.map((m) => `${m.name} (${date(m.next_maintenance_date)})`).join(', ')}.</p>
          )}
        </section>
      )}
      {has('stock') && (
        <Table title="Stock" head={['Article', 'Quantité', 'Alerte']} empty="Aucun article en stock."
          rows={r.stock.items.map((s) => [s.name, num(s.quantity, s.unit), s.alert ? <span className="badge badge-warning">Stock bas</span> : 'non'])} />
      )}
    </>
  );
}

function Table({ title, head, rows, empty }: { title: string; head: string[]; rows: React.ReactNode[][]; empty?: string }) {
  return (
    <section>
      <h2>{title}</h2>
      {rows.length ? (
        <div className="table-wrap">
          <table className="table">
            <thead><tr>{head.map((h, i) => <th key={h} style={{ textAlign: i ? 'right' : 'left' }}>{h}</th>)}</tr></thead>
            <tbody>{rows.map((row, i) => <tr key={i}>{row.map((c, j) => <td key={j} style={{ textAlign: j ? 'right' : 'left' }}>{c}</td>)}</tr>)}</tbody>
          </table>
        </div>
      ) : <p className="muted small">{empty}</p>}
    </section>
  );
}
