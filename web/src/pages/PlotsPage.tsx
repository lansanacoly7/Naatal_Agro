import { FormEvent, useEffect, useMemo, useState } from 'react';
import { AlertCircle, Droplets, Layers, Map as MapIcon, MapPin, Pencil, Plus, Sprout, Trash2, Users } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import FilterBar from '../components/FilterBar';
import { Pager, SearchBox, useList } from '../components/paging';
import { useFilterQuery, usePeriod } from '../core/period';
import { useTheme } from '../core/theme';
import { CropOption, IRRIGATION_OPTIONS, Overview, Plot, PlotFigures, SOIL_OPTIONS } from '../core/enterprise';
import { fcfa, num } from '../core/format';
import { PlotMap, PositionPicker } from '../components/PlotMap';
import Modal, { ConfirmDialog } from '../components/Modal';
import { EmptyState, ErrorState, Field, Money, Spinner, apiFieldErrors } from '../components/ui';

export default function PlotsPage() {
  const { period, scope } = usePeriod();
  const query = useFilterQuery([]);
  const { theme } = useTheme();
  const plots = useApi<Plot[]>('/enterprise/plots/');
  const overview = useApi<Overview>('/enterprise/overview/', query);
  const crops = useApi<CropOption[]>('/agriculture/crops/');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [editing, setEditing] = useState<Plot | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Plot | null>(null);

  const figures = useMemo(() => new Map((overview.data?.plots || []).map((p) => [p.id, p])), [overview.data]);
  const rows: PlotFigures[] = useMemo(() => (overview.data?.plots || []), [overview.data]);
  const table = useList(rows, (p) => `${p.name} ${p.soil_type} ${p.irrigation} ${p.crops.map((c) => c.name).join(' ')}`);

  // Parcelle à sélectionner dès qu'elle apparaît (juste enregistrée : la liste n'est pas encore rechargée)
  const [pendingId, setPendingId] = useState<string | null>(null);

  useEffect(() => {
    if (pendingId) {
      if (rows.some((r) => r.id === pendingId)) { setSelectedId(pendingId); setPendingId(null); }
      return; // ne jamais retomber sur une autre parcelle en attendant
    }
    if (!selectedId && rows.length) setSelectedId(rows[0].id);
    if (selectedId && rows.length && !rows.some((r) => r.id === selectedId)) setSelectedId(rows[0]?.id ?? null);
  }, [rows, selectedId, pendingId]);

  const reloadAll = () => { plots.reload(); overview.reload(); crops.reload(); };
  // La fiche et ses boutons n'existent que si la parcelle affichée et l'enregistrement sont bien la même
  const selected = selectedId && !pendingId ? figures.get(selectedId) : undefined;
  const selectedRecord = plots.data?.find((p) => p.id === selectedId);
  const unlocated = rows.filter((p) => p.latitude === null || p.longitude === null);
  const totalArea = rows.reduce((s, p) => s + p.area_ha, 0);

  const error = plots.error || overview.error;
  const loading = !plots.data || !overview.data;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Parcelles</h1>
          <p>{rows.length ? `${rows.length} parcelle(s) · ${num(totalArea, 'ha')} au total` : 'Carte, rentabilité et rendement de chaque parcelle.'}</p>
        </div>
        <button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter une parcelle</button>
      </div>
      <FilterBar />

      {error && loading ? (
        <div className="card"><ErrorState message={error} onRetry={reloadAll} /></div>
      ) : loading ? (
        <div className="card"><Spinner label="Chargement des parcelles…" /></div>
      ) : !rows.length ? (
        <div className="card">
          <EmptyState icon={<MapIcon size={26} />} title="Aucune parcelle enregistrée"
            action={<button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter ma première parcelle</button>}>
            Ajoutez vos parcelles avec leur surface et leur position : la carte, la rentabilité par hectare et les rendements s'afficheront ici.
          </EmptyState>
        </div>
      ) : (
        <>
          <div className="plots-layout">
            <section className="card map-card">
              <PlotMap plots={rows} selectedId={selectedId} onSelect={setSelectedId} theme={theme} />
              <div className="map-legend">
                <span><i style={{ background: 'var(--series-revenue)' }} /> Bénéfice</span>
                <span><i style={{ background: 'var(--series-loss)' }} /> Perte</span>
                <span><i style={{ background: 'var(--muted)' }} /> Non calculable</span>
                <span className="muted">Taille du cercle = surface</span>
              </div>
              {unlocated.length > 0 && (
                <p className="map-note"><MapPin size={14} /> Sans position sur la carte : {unlocated.map((p) => p.name).join(', ')}.</p>
              )}
            </section>
            {selected && selectedRecord && selectedRecord.id === selected.id && (
              <PlotSheet plot={selected} onEdit={() => setEditing(selectedRecord)}
                onDelete={() => setDeleting(selectedRecord)} />
            )}
          </div>

          <section className="card" style={{ marginTop: 20 }}>
            <header className="chart-head">
              <div><h2>Toutes les parcelles</h2><p className="muted small">Chiffres de la période choisie, en FCFA. Cliquez une ligne pour afficher sa fiche.</p></div>
              <SearchBox list={table} label="Chercher une parcelle ou une culture…" />
            </header>
            <div className="table-wrap">
              <table className="table table-hover">
                <thead><tr>
                  <th>Parcelle</th><th style={{ textAlign: 'right' }}>Surface</th><th>Cultures</th>
                  <th style={{ textAlign: 'right' }}>Revenus</th><th style={{ textAlign: 'right' }}>Coûts</th>
                  <th style={{ textAlign: 'right' }}>Bénéfice</th><th style={{ textAlign: 'right' }}>Bénéfice/ha</th><th>Rendement</th>
                </tr></thead>
                <tbody>
                  {table.rows.map((p) => (
                    <tr key={p.id} className={p.id === selectedId ? 'is-selected' : ''} onClick={() => setSelectedId(p.id)}
                      tabIndex={0} onKeyDown={(e) => { if (e.key === 'Enter') setSelectedId(p.id); }}>
                      <td><strong>{p.name}</strong><div className="muted small">{p.soil_type} · {p.irrigation}</div></td>
                      <td style={{ textAlign: 'right' }}>{num(p.area_ha, 'ha')}</td>
                      <td>{p.crops.length ? <CropNames names={p.crops.map((c) => c.name)} /> : <span className="muted">aucune</span>}</td>
                      <td style={{ textAlign: 'right' }}>{fcfa(p.revenue)}</td>
                      <td style={{ textAlign: 'right' }}>{fcfa(p.costs)}</td>
                      <td style={{ textAlign: 'right' }}><Money value={p.profit} /></td>
                      <td style={{ textAlign: 'right' }}><Money value={p.profit_per_ha} /></td>
                      <td>{p.harvest.length ? p.harvest.map((h) => `${num(h.yield_per_ha)} ${h.unit}/ha`).join(', ') : <span className="muted">—</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager list={table} />
          </section>
        </>
      )}

      {editing && (
        <PlotForm plot={editing === 'new' ? null : editing} crops={crops.data || []} allPlots={plots.data || []}
          onClose={() => setEditing(null)}
          onSaved={(saved) => { setEditing(null); setPendingId(saved.id); reloadAll(); }} />
      )}
      {deleting && <DeletePlot plot={deleting} onClose={() => setDeleting(null)} onDeleted={() => { setDeleting(null); setSelectedId(null); reloadAll(); }} />}
    </>
  );
}

/** Les deux premières cultures, puis le nombre des autres. */
function CropNames({ names }: { names: string[] }) {
  return (
    <span title={names.join('\n')}>
      {names.slice(-2).join(', ')}{names.length > 2 && <span className="muted"> + {names.length - 2} autre(s)</span>}
    </span>
  );
}

function PlotSheet({ plot, onEdit, onDelete }: { plot: PlotFigures; onEdit: () => void; onDelete: () => void }) {
  return (
    <aside className="card plot-sheet" aria-label={`Fiche de ${plot.name}`}>
      <header>
        <div>
          <h2>{plot.name}</h2>
          <p className="muted small">{num(plot.area_ha, 'ha')}{plot.latitude !== null && plot.longitude !== null ? ` · ${plot.latitude.toFixed(4)}, ${plot.longitude.toFixed(4)}` : ' · position non renseignée'}</p>
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          <button className="icon-btn" onClick={onEdit} title="Modifier" aria-label="Modifier la parcelle"><Pencil size={16} /></button>
          <button className="icon-btn" onClick={onDelete} title="Supprimer" aria-label="Supprimer la parcelle"><Trash2 size={16} /></button>
        </div>
      </header>
      <dl className="facts">
        <div><dt><Layers size={14} /> Sol</dt><dd>{plot.soil_type}</dd></div>
        <div><dt><Droplets size={14} /> Irrigation</dt><dd>{plot.irrigation}</dd></div>
        <div><dt><Users size={14} /> Employés affectés</dt><dd>{plot.employees_count}</dd></div>
        <div><dt><Sprout size={14} /> Cultures</dt><dd>{plot.crops.length ? plot.crops.map((c) => c.name).join(', ') : 'aucune'}</dd></div>
      </dl>
      <div className="sheet-figures">
        <div><span>Revenus</span><strong>{fcfa(plot.revenue)}</strong></div>
        <div><span>Coûts</span><strong>{fcfa(plot.costs)}</strong></div>
        <div className="hl"><span>Bénéfice</span><strong><Money value={plot.profit} /></strong></div>
        <div className="hl"><span>Bénéfice par hectare</span><strong><Money value={plot.profit_per_ha} /></strong></div>
      </div>
      <div>
        <h3 style={{ marginBottom: 6 }}>Rendement</h3>
        {plot.harvest.length ? (
          <ul className="plain">{plot.harvest.map((h) => <li key={h.unit}>{num(h.quantity, h.unit)} récoltés · <strong>{num(h.yield_per_ha)} {h.unit}/ha</strong></li>)}</ul>
        ) : <p className="muted small">Aucune récolte enregistrée sur la période.</p>}
      </div>
      {!plot.crops.length && (
        <div className="alert alert-info"><AlertCircle size={16} /><span>Rattachez une culture à cette parcelle pour calculer sa rentabilité.</span></div>
      )}
    </aside>
  );
}

interface FormState {
  name: string; area_ha: string; latitude: string; longitude: string; soil_type: string; irrigation: string; crops: string[]; notes: string;
}

function PlotForm({ plot, crops, allPlots, onClose, onSaved }: {
  plot: Plot | null; crops: CropOption[]; allPlots: Plot[]; onClose: () => void; onSaved: (p: Plot) => void;
}) {
  const [form, setForm] = useState<FormState>(() => ({
    name: plot?.name || '', area_ha: plot?.area_ha || '', latitude: plot?.latitude || '', longitude: plot?.longitude || '',
    soil_type: plot?.soil_type || 'inconnu', irrigation: plot?.irrigation || 'pluvial', crops: plot?.crops || [], notes: plot?.notes || '',
  }));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const takenBy = useMemo(() => {
    const m = new Map<string, string>();
    allPlots.filter((p) => p.id !== plot?.id).forEach((p) => p.crops.forEach((c) => m.set(c, p.name)));
    return m;
  }, [allPlots, plot]);

  const set = (k: keyof FormState, v: string | string[]) => setForm((f) => ({ ...f, [k]: v }));
  const lat = form.latitude ? Number(form.latitude) : null;
  const lng = form.longitude ? Number(form.longitude) : null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const area = Number(form.area_ha.replace(',', '.'));
    if (!form.name.trim()) errs.name = 'Donnez un nom à la parcelle.';
    if (!form.area_ha || Number.isNaN(area) || area <= 0) errs.area_ha = 'Surface supérieure à 0 (en hectares).';
    if ((form.latitude && !form.longitude) || (!form.latitude && form.longitude)) errs.latitude = 'Renseignez latitude et longitude, ou aucune des deux.';
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setSaving(true);
    const payload = {
      name: form.name.trim(), area_ha: area.toFixed(2), soil_type: form.soil_type, irrigation: form.irrigation, crops: form.crops,
      notes: form.notes, latitude: form.latitude ? Number(form.latitude).toFixed(6) : null, longitude: form.longitude ? Number(form.longitude).toFixed(6) : null,
    };
    try {
      const { data } = plot ? await api.patch<Plot>(`/enterprise/plots/${plot.id}/`, payload) : await api.post<Plot>('/enterprise/plots/', payload);
      onSaved(data);
    } catch (err) {
      setErrors(apiFieldErrors(err));
    } finally { setSaving(false); }
  }

  return (
    <Modal wide title={plot ? `Modifier « ${plot.name} »` : 'Nouvelle parcelle'} onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="plot-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="plot-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        <div className="form-grid two">
          <Field label="Nom" error={errors.name}><input className="input" value={form.name} onChange={(e) => set('name', e.target.value)} maxLength={120} placeholder="Ex. : Bloc Nord" /></Field>
          <Field label="Surface (ha)" error={errors.area_ha}><input className="input" inputMode="decimal" value={form.area_ha} onChange={(e) => set('area_ha', e.target.value)} placeholder="Ex. : 12,5" /></Field>
          <Field label="Type de sol"><select className="input" value={form.soil_type} onChange={(e) => set('soil_type', e.target.value)}>{SOIL_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label="Irrigation"><select className="input" value={form.irrigation} onChange={(e) => set('irrigation', e.target.value)}>{IRRIGATION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
        </div>

        <Field label="Position" hint="Cliquez sur la carte pour placer la parcelle, ou saisissez ses coordonnées." error={errors.latitude || errors.longitude}>
          <PositionPicker lat={lat} lng={lng} onPick={(a, b) => setForm((f) => ({ ...f, latitude: a.toFixed(6), longitude: b.toFixed(6) }))} />
          <div className="form-grid two" style={{ marginTop: 10 }}>
            <input className="input" inputMode="decimal" aria-label="Latitude" placeholder="Latitude (ex. 14.7432)" value={form.latitude} onChange={(e) => set('latitude', e.target.value)} />
            <input className="input" inputMode="decimal" aria-label="Longitude" placeholder="Longitude (ex. -17.1601)" value={form.longitude} onChange={(e) => set('longitude', e.target.value)} />
          </div>
        </Field>

        <Field label="Cultures rattachées" hint="Une culture ne peut appartenir qu'à une parcelle (sinon ses chiffres compteraient deux fois)." error={errors.crops}>
          {crops.length ? (
            <div className="check-grid">
              {crops.map((c) => {
                const other = takenBy.get(c.id);
                const checked = form.crops.includes(c.id);
                return (
                  <label key={c.id} className={`check${other ? ' disabled' : ''}`}>
                    <input type="checkbox" checked={checked} disabled={Boolean(other)}
                      onChange={() => set('crops', checked ? form.crops.filter((x) => x !== c.id) : [...form.crops, c.id])} />
                    <span><strong>{c.name}</strong><span className="muted small">{other ? `déjà sur « ${other} »` : `${num(c.area_size, 'ha')} · ${c.crop_type}`}</span></span>
                  </label>
                );
              })}
            </div>
          ) : <p className="muted small">Aucune culture enregistrée. Les cultures se créent depuis l'application mobile.</p>}
        </Field>

        <Field label="Notes"><textarea className="input textarea" rows={2} value={form.notes} onChange={(e) => set('notes', e.target.value)} /></Field>
      </form>
    </Modal>
  );
}

function DeletePlot({ plot, onClose, onDeleted }: { plot: Plot; onClose: () => void; onDeleted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <ConfirmDialog title="Supprimer la parcelle" busy={busy} onClose={onClose}
      message={<>La parcelle <strong>{plot.name}</strong> sera supprimée. Ses cultures, ventes et dépenses sont conservées
        (elles ne seront simplement plus rattachées à une parcelle).{error && <span className="error-text"><br />{error}</span>}</>}
      onConfirm={async () => {
        setBusy(true);
        try { await api.delete(`/enterprise/plots/${plot.id}/`); onDeleted(); } catch (e) { setError(errorMessage(e)); setBusy(false); }
      }} />
  );
}
