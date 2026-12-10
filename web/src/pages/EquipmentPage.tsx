import { FormEvent, useMemo, useState } from 'react';
import { AlertCircle, AlertOctagon, CalendarClock, Pencil, Plus, Tractor, Trash2, Wallet, Wrench } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import FilterBar from '../components/FilterBar';
import { Pager, SearchBox, useList } from '../components/paging';
import { useFilterQuery, usePeriod } from '../core/period';
import { CONDITION_OPTIONS, EQUIPMENT_TYPE_OPTIONS, Equipment, MaintenanceRecord, Overview } from '../core/enterprise';
import { date, fcfa, num } from '../core/format';
import { StatTile } from '../components/dashboard';
import Modal, { ConfirmDialog } from '../components/Modal';
import { EmptyState, ErrorState, Field, Spinner, apiFieldErrors } from '../components/ui';

const CONDITION_BADGE: Record<string, string> = { bon: 'badge-green', moyen: 'badge-warning', panne: 'badge-danger', hors_service: 'badge-muted' };

function todayIso() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
function daysUntil(d: string) {
  return Math.round((new Date(`${d}T00:00:00`).getTime() - new Date(`${todayIso()}T00:00:00`).getTime()) / 86400000);
}

export default function EquipmentPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery([]);
  const equipment = useApi<Equipment[]>('/enterprise/equipment/');
  const maintenance = useApi<MaintenanceRecord[]>('/enterprise/maintenance/', { start: period.start, end: period.end });
  const overview = useApi<Overview>('/enterprise/overview/', query);
  const [editing, setEditing] = useState<Equipment | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Equipment | null>(null);
  const [servicing, setServicing] = useState<Equipment | 'any' | null>(null);
  const [deletingRec, setDeletingRec] = useState<MaintenanceRecord | null>(null);

  const reloadAll = () => { equipment.reload(); maintenance.reload(); overview.reload(); };
  const list = equipment.data || [];
  const park = useList(list, (e) => `${e.name} ${e.equipment_type_label} ${e.condition_label}`);
  const records = useMemo(() => (maintenance.data || []).filter((m) => m.date >= period.start && m.date <= period.end), [maintenance.data, period]);
  const schedule = useMemo(() => list.filter((e) => e.next_maintenance_date)
    .map((e) => ({ e, days: daysUntil(e.next_maintenance_date as string) }))
    .sort((a, b) => a.days - b.days), [list]);
  const error = equipment.error || maintenance.error || overview.error;
  const loading = !equipment.data || !maintenance.data || !overview.data;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Matériel</h1>
          <p>Parc de matériel, état, entretiens et coûts. Chaque entretien est enregistré comme dépense « Matériel ».</p>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          {list.length > 0 && <button className="btn btn-secondary" onClick={() => setServicing('any')}><Wrench size={17} /> Enregistrer un entretien</button>}
          <button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter du matériel</button>
        </div>
      </div>
      <FilterBar />

      {error && loading ? (
        <div className="card"><ErrorState message={error} onRetry={reloadAll} /></div>
      ) : loading ? (
        <div className="card"><Spinner label="Chargement du matériel…" /></div>
      ) : !list.length ? (
        <div className="card">
          <EmptyState icon={<Tractor size={26} />} title="Aucun matériel enregistré"
            action={<button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter mon premier matériel</button>}>
            Ajoutez tracteurs, pompes, véhicules… avec leur date de prochain entretien : vous serez alerté avant l'échéance
            et le coût des entretiens sera suivi.
          </EmptyState>
        </div>
      ) : (
        <div className={`dash${overview.loading ? ' is-refreshing' : ''}`}>
          <Tiles o={overview.data!} />

          <section className="card">
            <header className="card-section-head">
              <div><h2>Parc de matériel</h2><p className="muted small">Valeurs d'achat et total des entretiens enregistrés, en FCFA.</p></div>
              <SearchBox list={park} label="Chercher un matériel, un état…" />
            </header>
            <div className="table-wrap">
              <table className="table">
                <thead><tr>
                  <th>Matériel</th><th>État</th><th>Achat</th><th style={{ textAlign: 'right' }}>Prix d'achat</th>
                  <th style={{ textAlign: 'right' }}>Entretiens (total)</th><th>Prochain entretien</th><th><span className="sr-only">Actions</span></th>
                </tr></thead>
                <tbody>
                  {park.rows.map((e) => (
                    <tr key={e.id}>
                      <td><strong>{e.name}</strong><div className="muted small">{e.equipment_type_label}</div></td>
                      <td><span className={`badge ${CONDITION_BADGE[e.condition] || 'badge-muted'}`}>{e.condition_label}</span></td>
                      <td>{e.purchase_date ? date(e.purchase_date) : <span className="muted">—</span>}</td>
                      <td style={{ textAlign: 'right' }}>{e.purchase_price === null ? <span className="muted">non renseigné</span> : fcfa(Number(e.purchase_price))}</td>
                      <td style={{ textAlign: 'right' }}>{fcfa(Number(e.maintenance_total))}</td>
                      <td><NextService d={e.next_maintenance_date} /></td>
                      <td className="actions">
                        <div className="row-actions">
                          <button className="icon-btn" title="Enregistrer un entretien" aria-label={`Entretien de ${e.name}`} onClick={() => setServicing(e)}><Wrench size={16} /></button>
                          <button className="icon-btn" title="Modifier" aria-label={`Modifier ${e.name}`} onClick={() => setEditing(e)}><Pencil size={16} /></button>
                          <button className="icon-btn" title="Supprimer" aria-label={`Supprimer ${e.name}`} onClick={() => setDeleting(e)}><Trash2 size={16} /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager list={park} />
          </section>

          <div className="grid-1-1">
            <section className="card">
              <header className="card-section-head"><div><h2>Calendrier d'entretien</h2><p className="muted small">Du plus urgent au plus lointain</p></div></header>
              {schedule.length ? (
                <ul className="timeline">
                  {schedule.slice(0, 10).map(({ e, days }) => (
                    <li key={e.id}>
                      <span className="tl-icon" style={days < 0 ? { background: 'var(--danger-soft)', color: 'var(--danger)' } : undefined}>
                        {days < 0 ? <AlertOctagon size={17} /> : <CalendarClock size={17} />}
                      </span>
                      <span className="tl-text"><strong>{e.name}</strong><span className="muted small">{date(e.next_maintenance_date)} · {e.condition_label}</span></span>
                      <span className={`badge ${days < 0 ? 'badge-danger' : days <= 14 ? 'badge-warning' : 'badge-muted'}`}>
                        {days < 0 ? `En retard de ${-days} j` : days === 0 ? "Aujourd'hui" : `Dans ${days} j`}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState icon={<CalendarClock size={24} />} title="Aucun entretien planifié">
                  Renseignez la date du prochain entretien de chaque matériel pour recevoir les alertes.
                </EmptyState>
              )}
              {list.length > schedule.length && schedule.length > 0 && (
                <p className="muted small" style={{ padding: '0 20px 16px' }}>Sans date de prochain entretien : {list.filter((e) => !e.next_maintenance_date).map((e) => e.name).join(', ')}.</p>
              )}
            </section>

            <section className="card">
              <header className="card-section-head">
                <div><h2>Entretiens de la période</h2><p className="muted small">{records.length} entretien(s) · {fcfa(records.reduce((s, r) => s + Number(r.cost), 0))}</p></div>
              </header>
              {records.length ? (
                <div className="table-wrap" style={{ maxHeight: 420, overflowY: 'auto' }}>
                  <table className="table">
                    <thead><tr><th>Date</th><th>Matériel</th><th style={{ textAlign: 'right' }}>Coût</th><th><span className="sr-only">Actions</span></th></tr></thead>
                    <tbody>
                      {records.map((r) => (
                        <tr key={r.id}>
                          <td>{date(r.date)}</td>
                          <td><strong>{r.equipment_name}</strong><div className="muted small">{r.description}</div></td>
                          <td style={{ textAlign: 'right' }}>{fcfa(Number(r.cost))}</td>
                          <td className="actions"><button className="icon-btn" title="Supprimer" aria-label={`Supprimer l'entretien ${r.description}`} onClick={() => setDeletingRec(r)}><Trash2 size={16} /></button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState icon={<Wrench size={24} />} title="Aucun entretien sur la période">
                  Enregistrez réparations et révisions : leur coût s'ajoute à vos dépenses.
                </EmptyState>
              )}
            </section>
          </div>
        </div>
      )}

      {editing && <EquipmentForm equipment={editing === 'new' ? null : editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reloadAll(); }} />}
      {servicing && <MaintenanceForm equipment={list} preset={servicing === 'any' ? null : servicing} onClose={() => setServicing(null)} onSaved={() => { setServicing(null); reloadAll(); }} />}
      {deleting && (
        <Confirm title="Supprimer le matériel" url={`/enterprise/equipment/${deleting.id}/`} onClose={() => setDeleting(null)} onDone={() => { setDeleting(null); reloadAll(); }}>
          <strong>{deleting.name}</strong> sera supprimé avec son historique d'entretien et les dépenses d'entretien correspondantes
          ({fcfa(Number(deleting.maintenance_total))}).
        </Confirm>
      )}
      {deletingRec && (
        <Confirm title="Supprimer l'entretien" url={`/enterprise/maintenance/${deletingRec.id}/`} onClose={() => setDeletingRec(null)} onDone={() => { setDeletingRec(null); reloadAll(); }}>
          L'entretien « {deletingRec.description} » de <strong>{deletingRec.equipment_name}</strong> ({fcfa(Number(deletingRec.cost))}) sera supprimé,
          ainsi que la dépense correspondante.
        </Confirm>
      )}
    </>
  );
}

function NextService({ d }: { d: string | null }) {
  if (!d) return <span className="muted">non planifié</span>;
  const days = daysUntil(d);
  return (
    <span>
      {date(d)}
      {days < 0 && <> <span className="badge badge-danger">En retard</span></>}
      {days >= 0 && days <= 14 && <> <span className="badge badge-warning">Bientôt</span></>}
    </span>
  );
}

function Tiles({ o }: { o: Overview }) {
  const eq = o.equipment;
  return (
    <div className="tiles tiles-4">
      <StatTile label="Matériels" value={num(eq.count)} icon={<Tractor size={17} />}
        foot={<span>{eq.by_condition.map((c) => `${c.count} ${c.label.toLowerCase()}`).join(' · ')}</span>} />
      <StatTile label="Valeur d'achat du parc" value={fcfa(eq.purchase_value)} icon={<Wallet size={17} />}
        foot={<span>{eq.purchase_value_unknown_count ? `hors ${eq.purchase_value_unknown_count} matériel(s) sans prix` : 'tous les prix sont renseignés'}</span>} />
      <StatTile label="Coût des entretiens" value={fcfa(eq.maintenance_cost_in_period)} icon={<Wrench size={17} />} emphasis
        foot={<span>sur la période choisie</span>} />
      <StatTile label="Entretiens en retard" value={num(eq.maintenance_overdue.length)} icon={<AlertOctagon size={17} />}
        foot={<span>{eq.out_of_order_count ? `${eq.out_of_order_count} matériel(s) en panne ou hors service` : 'aucun matériel en panne'}</span>} />
    </div>
  );
}

function EquipmentForm({ equipment, onClose, onSaved }: { equipment: Equipment | null; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState(() => ({
    name: equipment?.name || '', equipment_type: equipment?.equipment_type || 'tracteur', condition: equipment?.condition || 'bon',
    purchase_date: equipment?.purchase_date || '', purchase_price: equipment?.purchase_price ? String(Number(equipment.purchase_price)) : '',
    next_maintenance_date: equipment?.next_maintenance_date || '', notes: equipment?.notes || '',
  }));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const price = form.purchase_price ? Number(form.purchase_price.replace(/\s/g, '').replace(',', '.')) : null;
    if (!form.name.trim()) errs.name = 'Donnez un nom au matériel.';
    if (price !== null && (Number.isNaN(price) || price < 0)) errs.purchase_price = 'Montant en FCFA, ou laissez vide.';
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    const payload = {
      name: form.name.trim(), equipment_type: form.equipment_type, condition: form.condition, notes: form.notes,
      purchase_date: form.purchase_date || null, purchase_price: price === null ? null : price.toFixed(2),
      next_maintenance_date: form.next_maintenance_date || null,
    };
    try {
      if (equipment) await api.patch(`/enterprise/equipment/${equipment.id}/`, payload);
      else await api.post('/enterprise/equipment/', payload);
      onSaved();
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setSaving(false); }
  }

  return (
    <Modal wide title={equipment ? `Modifier « ${equipment.name} »` : 'Nouveau matériel'} onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="eq-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="eq-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        <div className="form-grid two">
          <Field label="Nom" error={errors.name}><input className="input" value={form.name} onChange={(e) => set('name', e.target.value)} placeholder="Ex. : Tracteur John Deere" maxLength={120} /></Field>
          <Field label="Type" error={errors.equipment_type}><select className="input" value={form.equipment_type} onChange={(e) => set('equipment_type', e.target.value)}>{EQUIPMENT_TYPE_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label="État" error={errors.condition}><select className="input" value={form.condition} onChange={(e) => set('condition', e.target.value)}>{CONDITION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label="Prochain entretien" hint="Pour être alerté avant l'échéance" error={errors.next_maintenance_date}><input className="input" type="date" value={form.next_maintenance_date} onChange={(e) => set('next_maintenance_date', e.target.value)} /></Field>
          <Field label="Date d'achat" error={errors.purchase_date}><input className="input" type="date" value={form.purchase_date} onChange={(e) => set('purchase_date', e.target.value)} /></Field>
          <Field label="Prix d'achat (FCFA)" hint="Facultatif" error={errors.purchase_price}><input className="input" inputMode="numeric" value={form.purchase_price} onChange={(e) => set('purchase_price', e.target.value)} /></Field>
        </div>
        <Field label="Notes"><textarea className="input textarea" rows={2} value={form.notes} onChange={(e) => set('notes', e.target.value)} /></Field>
      </form>
    </Modal>
  );
}

function MaintenanceForm({ equipment, preset, onClose, onSaved }: { equipment: Equipment[]; preset: Equipment | null; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState({ equipment: preset?.id || '', date: todayIso(), description: '', cost: '', next: '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const cost = Number(form.cost.replace(/\s/g, '').replace(',', '.'));
    if (!form.equipment) errs.equipment = 'Choisissez le matériel.';
    if (!form.date) errs.date = "Indiquez la date de l'entretien.";
    if (!form.description.trim()) errs.description = 'Décrivez le travail effectué.';
    if (!form.cost || Number.isNaN(cost) || cost <= 0) errs.cost = 'Coût supérieur à 0, en FCFA.';
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    try {
      await api.post('/enterprise/maintenance/', { equipment: form.equipment, date: form.date, description: form.description.trim(), cost: cost.toFixed(2) });
      if (form.next) await api.patch(`/enterprise/equipment/${form.equipment}/`, { next_maintenance_date: form.next });
      onSaved();
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setSaving(false); }
  }

  return (
    <Modal title="Enregistrer un entretien" onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="mt-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="mt-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        <Field label="Matériel" error={errors.equipment}>
          <select className="input" value={form.equipment} onChange={(e) => set('equipment', e.target.value)}>
            <option value="">Choisir…</option>
            {equipment.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
          </select>
        </Field>
        <div className="form-grid two">
          <Field label="Date" error={errors.date}><input className="input" type="date" value={form.date} onChange={(e) => set('date', e.target.value)} /></Field>
          <Field label="Coût (FCFA)" error={errors.cost}><input className="input" inputMode="numeric" value={form.cost} onChange={(e) => set('cost', e.target.value)} /></Field>
        </div>
        <Field label="Travail effectué" error={errors.description}><input className="input" value={form.description} onChange={(e) => set('description', e.target.value)} placeholder="Ex. : Vidange et filtres" maxLength={255} /></Field>
        <Field label="Prochain entretien" hint="Facultatif : met à jour la date sur la fiche du matériel"><input className="input" type="date" value={form.next} onChange={(e) => set('next', e.target.value)} /></Field>
        <p className="muted small">Cet entretien sera ajouté à vos dépenses (catégorie « Matériel et outillage »).</p>
      </form>
    </Modal>
  );
}

function Confirm({ title, url, onClose, onDone, children }: { title: string; url: string; onClose: () => void; onDone: () => void; children: React.ReactNode }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <ConfirmDialog title={title} busy={busy} onClose={onClose}
      message={<>{children}{error && <span className="error-text"><br />{error}</span>}</>}
      onConfirm={async () => {
        setBusy(true);
        try { await api.delete(url); onDone(); } catch (e) { setError(errorMessage(e)); setBusy(false); }
      }} />
  );
}
