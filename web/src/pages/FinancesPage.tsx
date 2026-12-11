import { FormEvent, useMemo, useState } from 'react';
import { AlertCircle, Info, Percent, Plus, Receipt, Search, TrendingDown, TrendingUp, Wallet } from 'lucide-react';
import { api } from '../core/api';
import { useApi } from '../core/useApi';
import FilterBar from '../components/FilterBar';
import { useFilterQuery, usePeriod } from '../core/period';
import { CropOption, EXPENSE_CATEGORY_OPTIONS, FinanceTotals, Overview, Sale, Transaction } from '../core/enterprise';
import { date, fcfa, num, pct } from '../core/format';
import { ChartCard, DataTable, Legend, LineChart, RankedBars } from '../components/charts';
import { Delta, SkeletonDashboard, StatTile } from '../components/dashboard';
import Modal from '../components/Modal';
import { EmptyState, ErrorState, Field, Money, apiFieldErrors } from '../components/ui';

type TypeFilter = 'all' | 'income' | 'expense';
const PAGE = 25;

/** Quand un filtre parcelle/culture est actif, ne garde que les opérations rattachées à ces cultures. */
function scoped<T extends { crop: string | null }>(rows: T[], cropIds: string[] | null): T[] {
  if (!cropIds) return rows;
  const ids = new Set(cropIds);
  return rows.filter((r) => r.crop && ids.has(r.crop));
}

export default function FinancesPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery(['plot', 'crop']);
  const overview = useApi<Overview>('/enterprise/overview/', query);
  const transactions = useApi<Transaction[]>('/enterprise/transactions/');
  const sales = useApi<Sale[]>('/enterprise/sales/');
  const crops = useApi<CropOption[]>('/enterprise/crops/');
  const [adding, setAdding] = useState<'income' | 'expense' | null>(null);
  const reloadAll = () => { overview.reload(); transactions.reload(); sales.reload(); };

  const o = overview.data;
  const error = overview.error || transactions.error || sales.error;
  const ready = o && transactions.data && sales.data;
  const empty = o && !o.finance.current.revenue && !o.finance.current.expenses && !o.finance.previous.revenue && !o.finance.previous.expenses
    && !(transactions.data || []).length && !(sales.data || []).length;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Finances</h1>
          <p>Revenus, dépenses et bénéfice, calculés à partir de vos ventes et dépenses enregistrées.</p>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button className="btn btn-secondary" onClick={() => setAdding('income')}><TrendingUp size={17} /> Ajouter un revenu</button>
          <button className="btn btn-primary" onClick={() => setAdding('expense')}><Plus size={17} /> Ajouter une dépense</button>
        </div>
      </div>
      <FilterBar scopes={['plot', 'crop']} />

      {error && !ready ? (
        <div className="card"><ErrorState message={error} onRetry={reloadAll} /></div>
      ) : !ready ? (
        <SkeletonDashboard />
      ) : empty ? (
        <div className="card">
          <EmptyState icon={<Wallet size={26} />} title="Aucune opération enregistrée"
            action={<button className="btn btn-primary" onClick={() => setAdding('expense')}><Plus size={17} /> Saisir ma première dépense</button>}>
            Enregistrez vos dépenses et vos revenus ici, ou vos ventes depuis l'application mobile : le bénéfice, la marge
            et leur évolution mois par mois s'afficheront automatiquement.
          </EmptyState>
        </div>
      ) : (
        <div className={`dash${overview.loading ? ' is-refreshing' : ''}`}>
          <FinanceDashboard o={o!} transactions={scoped(transactions.data!, o!.filter.crop_ids)} sales={scoped(sales.data!, o!.filter.crop_ids)} />
        </div>
      )}

      {adding && <TransactionForm type={adding} crops={crops.data || []} onClose={() => setAdding(null)} onSaved={() => { setAdding(null); reloadAll(); }} />}
    </>
  );
}

function FinanceDashboard({ o, transactions, sales }: { o: Overview; transactions: Transaction[]; sales: Sale[] }) {
  const f = o.finance.current;
  const prev = o.finance.previous;
  const years = new Set(o.monthly.map((m) => m.month.slice(0, 4)));
  const monthly = o.monthly.map((m) => ({ ...m, short: years.size > 1 ? m.label : m.label.replace(/ \d{4}$/, '') }));
  const inPeriod = (d: string) => d >= o.period.start && d <= o.period.end;
  const periodSales = sales.filter((s) => inPeriod(s.date));

  return (
    <>
      <div className="tiles tiles-4">
        <StatTile label="Revenus" value={fcfa(f.revenue)} icon={<TrendingUp size={17} />}
          foot={<><Delta value={o.finance.change_pct.revenue} /><span>vs {fcfa(prev.revenue)}</span></>} />
        <StatTile label="Dépenses" value={fcfa(f.expenses)} icon={<TrendingDown size={17} />}
          foot={<><Delta value={o.finance.change_pct.expenses} goodWhenUp={false} /><span>vs {fcfa(prev.expenses)}</span></>} />
        <StatTile label="Bénéfice net" value={fcfa(f.net_profit)} icon={<Wallet size={17} />} emphasis
          foot={<><Delta value={o.finance.change_pct.net_profit} /><span>vs {fcfa(prev.net_profit)}</span></>} />
        <StatTile label="Marge nette" value={pct(f.net_margin_pct)} icon={<Percent size={17} />}
          foot={<span>{f.net_margin_pct === null ? 'aucun revenu sur la période' : `période précédente : ${pct(prev.net_margin_pct)}`}</span>} />
      </div>

      <div>
        <ChartCard title="Revenus et dépenses par mois" subtitle="En FCFA"
          legend={<Legend items={[{ label: 'Revenus', color: 'var(--series-revenue)' }, { label: 'Dépenses', color: 'var(--series-expense)', dashed: true }]} />}
          table={<DataTable columns={[{ key: 'm', label: 'Mois' }, { key: 'r', label: 'Revenus', align: 'right' }, { key: 'e', label: 'Dépenses', align: 'right' }, { key: 'n', label: 'Bénéfice', align: 'right' }]}
            rows={monthly.map((m) => ({ m: m.label, r: fcfa(m.revenue), e: fcfa(m.expenses), n: <Money value={m.net_profit} /> }))} />}>
          <LineChart format={fcfa}
            data={monthly.map((m) => ({ label: m.short, revenue: m.revenue, expenses: m.expenses }))}
            series={[{ key: 'revenue', label: 'Revenus', color: 'var(--series-revenue)' }, { key: 'expenses', label: 'Dépenses', color: 'var(--series-expense)', dashed: true }]} />
        </ChartCard>
      </div>

      <div className="grid-1-1">
        <Comparison o={o} />
        <ChartCard title="Dépenses par catégorie" subtitle="Total de la période, en FCFA et en part du total"
          table={<DataTable columns={[{ key: 'c', label: 'Catégorie' }, { key: 'a', label: 'Montant', align: 'right' }, { key: 's', label: 'Part', align: 'right' }]}
            rows={o.expenses_by_category.map((c) => ({ c: c.label, a: fcfa(c.amount), s: pct(c.share_pct) }))} />}>
          {o.expenses_by_category.length
            ? <RankedBars color="var(--series-expense)" format={fcfa} rows={o.expenses_by_category.map((c) => ({ label: c.label, value: c.amount, note: pct(c.share_pct) }))} />
            : <p className="muted small">Aucune dépense sur la période.</p>}
        </ChartCard>
      </div>

      <div>
        <section className="card">
          <header className="card-section-head">
            <div><h2>Ventes de la période</h2><p className="muted small">{num(periodSales.length)} vente(s) · {fcfa(f.sales_revenue)}</p></div>
          </header>
          {periodSales.length ? (
            <div className="table-wrap" style={{ maxHeight: 380, overflowY: 'auto' }}>
              <table className="table">
                <thead><tr><th>Date</th><th>Produit</th><th style={{ textAlign: 'right' }}>Quantité</th><th style={{ textAlign: 'right' }}>Prix unitaire</th><th style={{ textAlign: 'right' }}>Total</th></tr></thead>
                <tbody>
                  {periodSales.map((s) => (
                    <tr key={s.id}>
                      <td style={{ whiteSpace: 'nowrap' }}>{date(s.date)}</td>
                      <td><strong>{s.crop_name || s.product_name}</strong>{s.buyer && <div className="muted small">{s.buyer}</div>}</td>
                      <td style={{ textAlign: 'right' }}>{num(s.quantity_sold)}</td>
                      <td style={{ textAlign: 'right' }}>{fcfa(Number(s.price_per_unit))}</td>
                      <td style={{ textAlign: 'right' }}><strong>{fcfa(s.total_revenue)}</strong></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState icon={<Receipt size={24} />} title="Aucune vente sur la période">Les ventes se saisissent depuis l'application mobile.</EmptyState>
          )}
        </section>
      </div>

      <Ledger transactions={transactions.filter((t) => inPeriod(t.date))} />
    </>
  );
}

function Comparison({ o }: { o: Overview }) {
  const c = o.finance.current, p = o.finance.previous;
  const rows: { label: string; key: keyof FinanceTotals; money?: boolean; goodWhenUp?: boolean }[] = [
    { label: 'Ventes', key: 'sales_revenue', money: true },
    { label: 'Autres revenus', key: 'other_income', money: true },
    { label: 'Revenus', key: 'revenue', money: true },
    { label: 'Dépenses', key: 'expenses', money: true, goodWhenUp: false },
    { label: 'Bénéfice net', key: 'net_profit', money: true },
  ];
  const change = (a: number, b: number) => (b === 0 ? null : ((a - b) / Math.abs(b)) * 100);
  return (
    <section className="card chart-card">
      <header className="chart-head">
        <div>
          <h2>Comparaison</h2>
          <p className="muted small">Période choisie et période précédente de même durée ({date(o.period.previous_start)} – {date(o.period.previous_end)})</p>
        </div>
      </header>
      <div className="table-wrap" style={{ padding: '0 6px 8px' }}>
        <table className="table">
          <thead><tr><th>Poste</th><th style={{ textAlign: 'right' }}>Actuelle</th><th style={{ textAlign: 'right' }}>Précédente</th><th style={{ textAlign: 'right' }}>Évolution</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key}>
                <td>{r.key === 'net_profit' || r.key === 'revenue' ? <strong>{r.label}</strong> : r.label}</td>
                <td style={{ textAlign: 'right' }}><Money value={c[r.key] as number} /></td>
                <td style={{ textAlign: 'right' }}><Money value={p[r.key] as number} /></td>
                <td style={{ textAlign: 'right' }}><Delta value={change(c[r.key] as number, p[r.key] as number)} goodWhenUp={r.goodWhenUp ?? true} /></td>
              </tr>
            ))}
            <tr>
              <td>Marge nette</td>
              <td style={{ textAlign: 'right' }}>{pct(c.net_margin_pct)}</td>
              <td style={{ textAlign: 'right' }}>{pct(p.net_margin_pct)}</td>
              <td style={{ textAlign: 'right' }} className="muted small">
                {c.net_margin_pct !== null && p.net_margin_pct !== null ? `${c.net_margin_pct - p.net_margin_pct >= 0 ? '+' : ''}${num(c.net_margin_pct - p.net_margin_pct)} pts` : 'non calculable'}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="muted small" style={{ padding: '0 20px 16px', display: 'flex', gap: 6 }}>
        <Info size={14} style={{ flexShrink: 0, marginTop: 2 }} /> Les salaires et les entretiens de matériel enregistrés dans Naatal Agro sont inclus dans les dépenses.
      </p>
    </section>
  );
}

function Ledger({ transactions }: { transactions: Transaction[] }) {
  const [type, setType] = useState<TypeFilter>('all');
  const [category, setCategory] = useState('');
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState(PAGE);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return transactions.filter((t) => (type === 'all' || t.transaction_type === type)
      && (!category || t.category === category)
      && (!q || t.description.toLowerCase().includes(q) || (t.crop_name || '').toLowerCase().includes(q)));
  }, [transactions, type, category, query]);
  const total = rows.reduce((s, t) => s + (t.transaction_type === 'income' ? 1 : -1) * Number(t.amount), 0);

  return (
    <section className="card">
      <header className="card-section-head">
        <div><h2>Journal des opérations</h2><p className="muted small">Toutes les entrées et sorties d'argent de la période</p></div>
      </header>
      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Type d'opération">
          {([['all', 'Toutes'], ['income', 'Revenus'], ['expense', 'Dépenses']] as [TypeFilter, string][]).map(([k, l]) => (
            <button key={k} type="button" className={type === k ? 'on' : ''} onClick={() => { setType(k); setLimit(PAGE); }}>{l}</button>
          ))}
        </div>
        <select className="input" aria-label="Catégorie" value={category} onChange={(e) => { setCategory(e.target.value); setLimit(PAGE); }}>
          <option value="">Toutes les catégories</option>
          {EXPENSE_CATEGORY_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <div className="input-icon" style={{ position: 'relative' }}>
          <Search size={15} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--muted)' }} />
          <input className="input" style={{ paddingLeft: 34 }} placeholder="Rechercher un libellé" value={query} onChange={(e) => { setQuery(e.target.value); setLimit(PAGE); }} aria-label="Rechercher" />
        </div>
        <span className="grow" />
        <span className="small"><span className="muted">{num(rows.length)} opération(s) · solde </span><strong><Money value={total} /></strong></span>
      </div>
      {rows.length ? (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Date</th><th>Libellé</th><th>Catégorie</th><th>Culture</th><th style={{ textAlign: 'right' }}>Montant</th></tr></thead>
              <tbody>
                {rows.slice(0, limit).map((t) => (
                  <tr key={t.id}>
                    <td style={{ whiteSpace: 'nowrap' }}>{date(t.date)}</td>
                    <td>{t.description}</td>
                    <td>{t.transaction_type === 'income' ? <span className="badge badge-green">Revenu</span> : <span className="muted small">{t.category_label || '—'}</span>}</td>
                    <td>{t.crop_name || <span className="muted">—</span>}</td>
                    <td style={{ textAlign: 'right' }}>
                      <strong>{t.transaction_type === 'expense' ? '− ' : '+ '}{fcfa(Number(t.amount))}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {rows.length > limit && (
            <div style={{ padding: '4px 20px 18px' }}>
              <button className="btn btn-secondary btn-sm" onClick={() => setLimit((l) => l + PAGE * 2)}>Afficher plus ({num(rows.length - limit)} restantes)</button>
            </div>
          )}
        </>
      ) : <p className="muted small" style={{ padding: '0 20px 20px' }}>Aucune opération ne correspond à ces filtres sur la période.</p>}
    </section>
  );
}

function TransactionForm({ type, crops, onClose, onSaved }: { type: 'income' | 'expense'; crops: CropOption[]; onClose: () => void; onSaved: () => void }) {
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const [form, setForm] = useState({ date: today, description: '', amount: '', category: '', crop: '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));
  const expense = type === 'expense';

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const amount = Number(form.amount.replace(/\s/g, '').replace(',', '.'));
    if (!form.description.trim()) errs.description = 'Indiquez un libellé.';
    if (!form.amount || Number.isNaN(amount) || amount <= 0) errs.amount = 'Montant supérieur à 0, en FCFA.';
    if (!form.date) errs.date = 'Indiquez la date.';
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    try {
      await api.post('/enterprise/transactions/', {
        transaction_type: type, date: form.date, description: form.description.trim(), amount: amount.toFixed(2),
        crop: form.crop || null, ...(expense && form.category ? { category: form.category } : {}),
      });
      onSaved();
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setSaving(false); }
  }

  return (
    <Modal title={expense ? 'Nouvelle dépense' : 'Nouveau revenu'} onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="tx-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="tx-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        <Field label="Libellé" error={errors.description}>
          <input className="input" value={form.description} onChange={(e) => set('description', e.target.value)} maxLength={255}
            placeholder={expense ? 'Ex. : Achat engrais NPK 15-15-15' : 'Ex. : Location du tracteur à un voisin'} />
        </Field>
        <div className="form-grid two">
          <Field label="Montant (FCFA)" error={errors.amount}><input className="input" inputMode="numeric" value={form.amount} onChange={(e) => set('amount', e.target.value)} /></Field>
          <Field label="Date" error={errors.date}><input className="input" type="date" value={form.date} onChange={(e) => set('date', e.target.value)} /></Field>
          {expense && (
            <Field label="Catégorie" hint="Laissée vide, elle est déduite du libellé." error={errors.category}>
              <select className="input" value={form.category} onChange={(e) => set('category', e.target.value)}>
                <option value="">Déduire du libellé</option>
                {EXPENSE_CATEGORY_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          )}
          <Field label="Culture concernée" hint="Facultatif : sert au calcul de rentabilité" error={errors.crop}>
            <select className="input" value={form.crop} onChange={(e) => set('crop', e.target.value)}>
              <option value="">Aucune</option>
              {crops.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
        </div>
        {!expense && <p className="muted small">Les ventes de récoltes se saisissent depuis l'application mobile (elles mettent aussi le stock à jour).</p>}
      </form>
    </Modal>
  );
}
