import { FormEvent, useMemo, useState } from 'react';
import { AlertCircle, Banknote, LandPlot, Pencil, Plus, Trash2, UserCheck, UserX, Users, Wallet } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import FilterBar from '../components/FilterBar';
import { Pager, SearchBox, useList } from '../components/paging';
import { useFilterQuery, usePeriod } from '../core/period';
import { CONTRACT_OPTIONS, Employee, Overview, PAY_BASIS_OPTIONS, PayrollPayment, Plot } from '../core/enterprise';
import { date, fcfa, num } from '../core/format';
import { ChartCard, DataTable, RankedBars } from '../components/charts';
import { StatTile } from '../components/dashboard';
import Modal, { ConfirmDialog } from '../components/Modal';
import { EmptyState, ErrorState, Field, Spinner, apiFieldErrors } from '../components/ui';

const inPeriod = (d: string, p: { start: string; end: string }) => d >= p.start && d <= p.end;

export default function EmployeesPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery(['plot']);
  const employees = useApi<Employee[]>('/enterprise/employees/');
  const payroll = useApi<PayrollPayment[]>('/enterprise/payroll/', { start: period.start, end: period.end });
  const plots = useApi<Plot[]>('/enterprise/plots/');
  const overview = useApi<Overview>('/enterprise/overview/', query);
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<Employee | 'new' | null>(null);
  const [paying, setPaying] = useState<Employee | 'any' | null>(null);
  const [toggling, setToggling] = useState<Employee | null>(null);
  const [deletingPay, setDeletingPay] = useState<PayrollPayment | null>(null);

  const reloadAll = () => { employees.reload(); payroll.reload(); overview.reload(); };
  const list = employees.data || [];
  const inScope = scope.plot ? list.filter((e) => e.plot === scope.plot) : list;
  const visible = showInactive ? inScope : inScope.filter((e) => e.is_active);
  const payments = useMemo(() => {
    const ids = scope.plot ? new Set((employees.data || []).filter((e) => e.plot === scope.plot).map((e) => e.id)) : null;
    return (payroll.data || []).filter((p) => inPeriod(p.date, period) && (!ids || ids.has(p.employee)));
  }, [payroll.data, employees.data, period, scope.plot]);
  const team = useList(visible, (e) => `${e.full_name} ${e.position} ${e.contract_type_label} ${e.plot_name || ''}`);
  const pay = useList(payments, (p) => `${p.employee_name} ${p.period_label}`);
  const error = employees.error || payroll.error || overview.error;
  const loading = !employees.data || !payroll.data || !overview.data;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Employés</h1>
          <p>Équipe, contrats, salaires et paie. Chaque paiement est enregistré comme dépense « Main-d'œuvre ».</p>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          {list.some((e) => e.is_active) && <button className="btn btn-secondary" onClick={() => setPaying('any')}><Banknote size={17} /> Enregistrer un paiement</button>}
          <button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter un employé</button>
        </div>
      </div>
      <FilterBar scopes={['plot']} />

      {error && loading ? (
        <div className="card"><ErrorState message={error} onRetry={reloadAll} /></div>
      ) : loading ? (
        <div className="card"><Spinner label="Chargement de l'équipe…" /></div>
      ) : !list.length ? (
        <div className="card">
          <EmptyState icon={<Users size={26} />} title="Aucun employé enregistré"
            action={<button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter mon premier employé</button>}>
            Ajoutez votre équipe avec son contrat et son salaire : la masse salariale, le coût de main-d'œuvre par hectare
            et la paie apparaîtront ici.
          </EmptyState>
        </div>
      ) : (
        <div className={`dash${overview.loading ? ' is-refreshing' : ''}`}>
          <Tiles o={overview.data!} />

          <section className="card">
            <header className="card-section-head">
              <div><h2>L'équipe</h2><p className="muted small">Coût mensuel prévu selon le contrat, en FCFA.</p></div>
              <SearchBox list={team} label="Chercher un nom, un poste, une parcelle…" />
              <label className="check" style={{ padding: '6px 10px' }}>
                <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
                <span>Afficher les anciens employés ({list.filter((e) => !e.is_active).length})</span>
              </label>
            </header>
            <div className="table-wrap">
              <table className="table">
                <thead><tr>
                  <th>Employé</th><th>Contrat</th><th style={{ textAlign: 'right' }}>Rémunération</th>
                  <th style={{ textAlign: 'right' }}>Coût mensuel</th><th>Parcelle</th><th>Embauche</th><th><span className="sr-only">Actions</span></th>
                </tr></thead>
                <tbody>
                  {team.rows.map((e) => (
                    <tr key={e.id} className={e.is_active ? '' : 'inactive'}>
                      <td><strong>{e.full_name}</strong><div className="muted small">{e.position}{e.phone ? ` · ${e.phone}` : ''}</div></td>
                      <td><span className="badge badge-green">{e.contract_type_label}</span>{!e.is_active && <> <span className="badge badge-muted">Inactif</span></>}</td>
                      <td style={{ textAlign: 'right' }}>{fcfa(Number(e.pay_rate))}<div className="muted small">{e.pay_basis === 'daily' ? 'par jour' : 'par mois'}</div></td>
                      <td style={{ textAlign: 'right' }}>
                        {e.monthly_cost === null
                          ? <span className="muted" title="Paie à la journée sans nombre de jours par mois">non calculable</span>
                          : fcfa(Number(e.monthly_cost))}
                        {e.pay_basis === 'daily' && e.days_per_month && <div className="muted small">{e.days_per_month} j/mois</div>}
                      </td>
                      <td>{e.plot_name || <span className="muted">—</span>}</td>
                      <td>{e.hire_date ? date(e.hire_date) : <span className="muted">—</span>}</td>
                      <td className="actions">
                        <div className="row-actions">
                          {e.is_active && <button className="icon-btn" title="Enregistrer un paiement" aria-label={`Payer ${e.full_name}`} onClick={() => setPaying(e)}><Banknote size={16} /></button>}
                          <button className="icon-btn" title="Modifier" aria-label={`Modifier ${e.full_name}`} onClick={() => setEditing(e)}><Pencil size={16} /></button>
                          <button className="icon-btn" title={e.is_active ? 'Désactiver' : 'Réactiver'} aria-label={`${e.is_active ? 'Désactiver' : 'Réactiver'} ${e.full_name}`} onClick={() => setToggling(e)}>
                            {e.is_active ? <UserX size={16} /> : <UserCheck size={16} />}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {!visible.length && <tr><td colSpan={7} className="muted">Aucun employé actif. Cochez « Afficher les anciens employés ».</td></tr>}
                </tbody>
              </table>
            </div>
            <Pager list={team} />
          </section>

          <div className="grid-2-1">
            <section className="card">
              <header className="card-section-head">
                <div><h2>Paiements de la période</h2><p className="muted small">{payments.length} paiement(s) · {fcfa(payments.reduce((s, p) => s + Number(p.amount), 0))}</p></div>
              </header>
              {payments.length ? (
                <>
                <div className="toolbar"><SearchBox list={pay} label="Chercher un employé ou un mois…" /></div>
                <div className="table-wrap">
                  <table className="table">
                    <thead><tr><th>Date</th><th>Employé</th><th>Période payée</th><th style={{ textAlign: 'right' }}>Jours</th><th style={{ textAlign: 'right' }}>Montant</th><th><span className="sr-only">Actions</span></th></tr></thead>
                    <tbody>
                      {pay.rows.map((p) => (
                        <tr key={p.id}>
                          <td>{date(p.date)}</td>
                          <td><strong>{p.employee_name}</strong>{p.note && <div className="muted small">{p.note}</div>}</td>
                          <td>{p.period_label || <span className="muted">—</span>}</td>
                          <td style={{ textAlign: 'right' }}>{p.days_worked ?? <span className="muted">—</span>}</td>
                          <td style={{ textAlign: 'right' }}>{fcfa(Number(p.amount))}</td>
                          <td className="actions"><button className="icon-btn" title="Supprimer" aria-label={`Supprimer le paiement de ${p.employee_name} du ${date(p.date)}`} onClick={() => setDeletingPay(p)}><Trash2 size={16} /></button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pager list={pay} />
                </>
              ) : (
                <EmptyState icon={<Wallet size={24} />} title="Aucun paiement sur la période">
                  Enregistrez les salaires versés : ils comptent automatiquement dans vos dépenses.
                </EmptyState>
              )}
            </section>

            <ChartCard title="Répartition par contrat" subtitle="Employés actifs"
              table={<DataTable columns={[{ key: 'l', label: 'Contrat' }, { key: 'n', label: 'Employés', align: 'right' }]}
                rows={overview.data!.workforce.by_contract.map((c) => ({ l: c.label, n: num(c.count) }))} />}>
              {overview.data!.workforce.by_contract.length
                ? <RankedBars rows={overview.data!.workforce.by_contract.map((c) => ({ label: c.label, value: c.count }))} format={(v) => `${num(v)} pers.`} />
                : <p className="muted small">Aucun employé actif.</p>}
            </ChartCard>
          </div>
        </div>
      )}

      {editing && (
        <EmployeeForm employee={editing === 'new' ? null : editing} plots={plots.data || []}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reloadAll(); }} />
      )}
      {paying && (
        <PaymentForm employees={list.filter((e) => e.is_active)} preset={paying === 'any' ? null : paying}
          onClose={() => setPaying(null)} onSaved={() => { setPaying(null); reloadAll(); }} />
      )}
      {toggling && <ToggleEmployee employee={toggling} onClose={() => setToggling(null)} onDone={() => { setToggling(null); reloadAll(); }} />}
      {deletingPay && <DeletePayment payment={deletingPay} onClose={() => setDeletingPay(null)} onDone={() => { setDeletingPay(null); reloadAll(); }} />}
    </>
  );
}

function Tiles({ o }: { o: Overview }) {
  const wf = o.workforce;
  return (
    <div className="tiles tiles-4">
      <StatTile label="Employés actifs" value={num(wf.headcount)} icon={<Users size={17} />}
        foot={<span>{wf.inactive_count ? `${wf.inactive_count} ancien(s) employé(s)` : 'toute l\'équipe est active'}</span>} />
      <StatTile label="Masse salariale mensuelle" value={fcfa(wf.monthly_payroll)} icon={<Wallet size={17} />}
        foot={<span>{wf.monthly_payroll_unknown_count ? `hors ${wf.monthly_payroll_unknown_count} journalier(s) sans jours/mois` : 'coût prévu selon les contrats'}</span>} />
      <StatTile label="Salaires versés" value={fcfa(wf.paid_in_period)} icon={<Banknote size={17} />} emphasis
        foot={<span>sur la période choisie</span>} />
      <StatTile label="Main-d'œuvre par hectare" value={fcfa(wf.labour_cost_per_ha)} icon={<LandPlot size={17} />}
        foot={<span>{wf.labour_cost_per_ha === null ? 'renseignez la surface des parcelles' : 'salaires versés ÷ surface'}</span>} />
    </div>
  );
}

interface EmpForm {
  full_name: string; position: string; phone: string; contract_type: string; pay_basis: string;
  pay_rate: string; days_per_month: string; hire_date: string; plot: string;
}

function EmployeeForm({ employee, plots, onClose, onSaved }: { employee: Employee | null; plots: Plot[]; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState<EmpForm>(() => ({
    full_name: employee?.full_name || '', position: employee?.position || '', phone: employee?.phone || '',
    contract_type: employee?.contract_type || 'cdi', pay_basis: employee?.pay_basis || 'monthly',
    pay_rate: employee ? String(Number(employee.pay_rate)) : '', days_per_month: employee?.days_per_month ? String(employee.days_per_month) : '',
    hire_date: employee?.hire_date || '', plot: employee?.plot || '',
  }));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = (k: keyof EmpForm, v: string) => setForm((f) => ({ ...f, [k]: v }));
  const daily = form.pay_basis === 'daily';

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const rate = Number(form.pay_rate.replace(/\s/g, '').replace(',', '.'));
    if (!form.full_name.trim()) errs.full_name = 'Indiquez le nom complet.';
    if (!form.position.trim()) errs.position = 'Indiquez le poste.';
    if (!form.pay_rate || Number.isNaN(rate) || rate < 0) errs.pay_rate = 'Montant en FCFA (0 ou plus).';
    if (daily && form.days_per_month && !(Number(form.days_per_month) >= 1 && Number(form.days_per_month) <= 31)) errs.days_per_month = 'Entre 1 et 31 jours.';
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    const payload = {
      full_name: form.full_name.trim(), position: form.position.trim(), phone: form.phone.trim(),
      contract_type: form.contract_type, pay_basis: form.pay_basis, pay_rate: rate.toFixed(2),
      days_per_month: daily && form.days_per_month ? Number(form.days_per_month) : null,
      hire_date: form.hire_date || null, plot: form.plot || null,
    };
    try {
      if (employee) await api.patch(`/enterprise/employees/${employee.id}/`, payload);
      else await api.post('/enterprise/employees/', payload);
      onSaved();
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setSaving(false); }
  }

  return (
    <Modal wide title={employee ? `Modifier « ${employee.full_name} »` : 'Nouvel employé'} onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="emp-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="emp-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        <div className="form-grid two">
          <Field label="Nom complet" error={errors.full_name}><input className="input" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} maxLength={150} /></Field>
          <Field label="Poste" error={errors.position}><input className="input" value={form.position} onChange={(e) => set('position', e.target.value)} placeholder="Ex. : Chef d'équipe" maxLength={120} /></Field>
          <Field label="Téléphone" error={errors.phone}><input className="input" inputMode="tel" value={form.phone} onChange={(e) => set('phone', e.target.value)} placeholder="Ex. : 77 000 00 00" /></Field>
          <Field label="Contrat" error={errors.contract_type}><select className="input" value={form.contract_type} onChange={(e) => set('contract_type', e.target.value)}>{CONTRACT_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label="Mode de paie" error={errors.pay_basis}><select className="input" value={form.pay_basis} onChange={(e) => set('pay_basis', e.target.value)}>{PAY_BASIS_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label={daily ? 'Tarif journalier (FCFA)' : 'Salaire mensuel (FCFA)'} error={errors.pay_rate}><input className="input" inputMode="numeric" value={form.pay_rate} onChange={(e) => set('pay_rate', e.target.value)} /></Field>
          {daily && (
            <Field label="Jours travaillés par mois" hint="Sans cette valeur, le coût mensuel reste « non calculable »." error={errors.days_per_month}>
              <input className="input" inputMode="numeric" value={form.days_per_month} onChange={(e) => set('days_per_month', e.target.value)} />
            </Field>
          )}
          <Field label="Date d'embauche" error={errors.hire_date}><input className="input" type="date" value={form.hire_date} onChange={(e) => set('hire_date', e.target.value)} /></Field>
          <Field label="Parcelle d'affectation" error={errors.plot}>
            <select className="input" value={form.plot} onChange={(e) => set('plot', e.target.value)}>
              <option value="">Aucune</option>
              {plots.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </Field>
        </div>
      </form>
    </Modal>
  );
}

function monthName(d: string) {
  return new Date(`${d}T00:00:00`).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' });
}

function PaymentForm({ employees, preset, onClose, onSaved }: { employees: Employee[]; preset: Employee | null; onClose: () => void; onSaved: () => void }) {
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const [form, setForm] = useState({ employee: preset?.id || '', date: today, period_label: monthName(today), days_worked: '', amount: '', note: '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const emp = employees.find((e) => e.id === form.employee);
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  // Montant proposé à partir du contrat saisi (modifiable) : jamais une valeur inventée
  const suggestion = emp ? (emp.pay_basis === 'monthly' ? Number(emp.pay_rate)
    : form.days_worked ? Number(emp.pay_rate) * Number(form.days_worked) : null) : null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const amount = Number(form.amount.replace(/\s/g, '').replace(',', '.'));
    if (!form.employee) errs.employee = 'Choisissez un employé.';
    if (!form.date) errs.date = 'Indiquez la date du paiement.';
    if (!form.amount || Number.isNaN(amount) || amount <= 0) errs.amount = 'Montant supérieur à 0, en FCFA.';
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    try {
      await api.post('/enterprise/payroll/', {
        employee: form.employee, date: form.date, period_label: form.period_label.trim(), note: form.note.trim(),
        days_worked: form.days_worked ? Number(form.days_worked) : null, amount: amount.toFixed(2),
      });
      onSaved();
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setSaving(false); }
  }

  return (
    <Modal title="Enregistrer un paiement de salaire" onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="pay-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="pay-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        <Field label="Employé" error={errors.employee}>
          <select className="input" value={form.employee} onChange={(e) => set('employee', e.target.value)}>
            <option value="">Choisir…</option>
            {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} — {e.position}</option>)}
          </select>
        </Field>
        <div className="form-grid two">
          <Field label="Date du paiement" error={errors.date}><input className="input" type="date" value={form.date} onChange={(e) => set('date', e.target.value)} /></Field>
          <Field label="Période payée" error={errors.period_label}><input className="input" value={form.period_label} onChange={(e) => set('period_label', e.target.value)} maxLength={60} /></Field>
          <Field label="Jours travaillés" hint="Facultatif" error={errors.days_worked}><input className="input" inputMode="numeric" value={form.days_worked} onChange={(e) => set('days_worked', e.target.value)} /></Field>
          <Field label="Montant (FCFA)" error={errors.amount}>
            <input className="input" inputMode="numeric" value={form.amount} onChange={(e) => set('amount', e.target.value)} />
          </Field>
        </div>
        {suggestion !== null && String(suggestion) !== form.amount && (
          <button type="button" className="btn btn-ghost btn-sm" style={{ justifySelf: 'start' }} onClick={() => set('amount', String(suggestion))}>
            Utiliser le montant du contrat : {fcfa(suggestion)}{emp?.pay_basis === 'daily' ? ` (${form.days_worked} j × ${fcfa(Number(emp.pay_rate))})` : ''}
          </button>
        )}
        <Field label="Note" error={errors.note}><input className="input" value={form.note} onChange={(e) => set('note', e.target.value)} maxLength={255} /></Field>
        <p className="muted small">Ce paiement sera ajouté à vos dépenses (catégorie « Main-d'œuvre et travaux »).</p>
      </form>
    </Modal>
  );
}

function ToggleEmployee({ employee, onClose, onDone }: { employee: Employee; onClose: () => void; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const deactivate = employee.is_active;
  return (
    <ConfirmDialog title={deactivate ? "Désactiver l'employé" : "Réactiver l'employé"} busy={busy} onClose={onClose}
      confirmLabel={deactivate ? 'Désactiver' : 'Réactiver'}
      message={<>{deactivate
        ? <><strong>{employee.full_name}</strong> ne comptera plus dans l'effectif ni la masse salariale. Ses paiements passés restent dans vos dépenses.</>
        : <><strong>{employee.full_name}</strong> comptera de nouveau dans l'effectif et la masse salariale.</>}
        {error && <span className="error-text"><br />{error}</span>}</>}
      onConfirm={async () => {
        setBusy(true);
        try { await api.patch(`/enterprise/employees/${employee.id}/`, { is_active: !deactivate }); onDone(); } catch (e) { setError(errorMessage(e)); setBusy(false); }
      }} />
  );
}

function DeletePayment({ payment, onClose, onDone }: { payment: PayrollPayment; onClose: () => void; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <ConfirmDialog title="Supprimer le paiement" busy={busy} onClose={onClose}
      message={<>Le paiement de <strong>{fcfa(Number(payment.amount))}</strong> à <strong>{payment.employee_name}</strong> du {date(payment.date)} sera
        supprimé, ainsi que la dépense correspondante.{error && <span className="error-text"><br />{error}</span>}</>}
      onConfirm={async () => {
        setBusy(true);
        try { await api.delete(`/enterprise/payroll/${payment.id}/`); onDone(); } catch (e) { setError(errorMessage(e)); setBusy(false); }
      }} />
  );
}
