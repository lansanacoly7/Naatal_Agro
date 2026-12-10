import { FormEvent, useState } from 'react';
import { AlertCircle, ArrowRight, LogOut, Sprout } from 'lucide-react';
import { useAuth } from '../core/auth';
import { api, errorMessage } from '../core/api';
import type { Farm } from '../core/types';
import { ThemeToggle } from '../components/ui';

const REGIONS = ['Dakar', 'Diourbel', 'Fatick', 'Kaffrine', 'Kaolack', 'Kédougou', 'Kolda', 'Louga', 'Matam',
  'Saint-Louis', 'Sédhiou', 'Tambacounda', 'Thiès', 'Ziguinchor'];

/** Première visite : le compte n'a pas encore d'exploitation. */
export default function FarmSetupPage() {
  const { user, setFarm, logout } = useAuth();
  const [name, setName] = useState('');
  const [region, setRegion] = useState('');
  const [area, setArea] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!name.trim()) { setError("Donnez un nom à votre exploitation."); return; }
    const areaValue = area.trim() ? Number(area.replace(',', '.')) : null;
    if (areaValue !== null && (Number.isNaN(areaValue) || areaValue <= 0)) {
      setError('La surface doit être un nombre supérieur à 0.'); return;
    }
    setSaving(true);
    try {
      const { data } = await api.post<Farm>('/enterprise/farm/', {
        name: name.trim(), region, total_area_ha: areaValue,
      });
      setFarm(data);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="setup">
      <div style={{ position: 'fixed', top: 16, right: 16, display: 'flex', gap: 8 }}>
        <ThemeToggle />
        <button className="btn btn-ghost" onClick={logout}><LogOut size={16} /> Déconnexion</button>
      </div>
      <form className="card setup-card" onSubmit={onSubmit} noValidate>
        <div className="card-pad">
          <div className="setup-steps" aria-hidden><span className="on" /><span /><span /></div>
          <div style={{ display: 'flex', gap: 14, alignItems: 'center' }}>
            <div className="state-icon" style={{ width: 52, height: 52 }}><Sprout size={26} /></div>
            <div>
              <h1 style={{ fontSize: '1.4rem' }}>Bienvenue{user?.first_name ? `, ${user.first_name}` : ''}</h1>
              <p className="muted">Créons votre exploitation. Vous ajouterez ensuite vos parcelles, employés et matériel.</p>
            </div>
          </div>

          {error && <div className="alert alert-danger" role="alert"><AlertCircle size={18} /> <span>{error}</span></div>}

          <div className="field">
            <label htmlFor="farm-name">Nom de l'exploitation</label>
            <input id="farm-name" className="input" value={name} onChange={(e) => setName(e.target.value)}
              placeholder="Ex. : Domaine agricole de Mboro" autoFocus maxLength={160} />
          </div>
          <div className="form-grid two">
            <div className="field">
              <label htmlFor="farm-region">Région</label>
              <select id="farm-region" className="input" value={region} onChange={(e) => setRegion(e.target.value)}>
                <option value="">Choisir…</option>
                {REGIONS.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="farm-area">Surface totale (ha)</label>
              <input id="farm-area" className="input" inputMode="decimal" value={area}
                onChange={(e) => setArea(e.target.value)} placeholder="Facultatif" />
              <span className="hint">Sinon, calculée à partir de vos parcelles.</span>
            </div>
          </div>
          <button className="btn btn-primary btn-lg" type="submit" disabled={saving}>
            {saving ? 'Création…' : 'Créer mon exploitation'} <ArrowRight size={18} />
          </button>
        </div>
      </form>
    </div>
  );
}
