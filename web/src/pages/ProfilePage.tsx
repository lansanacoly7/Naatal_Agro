import { ChangeEvent, FormEvent, ReactNode, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertCircle, Bell, Camera, CheckCircle2, Download, KeyRound, LogOut, Palette, Trash2, Tractor, User as UserIcon } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useAuth } from '../core/auth';
import { initials, date } from '../core/format';
import { useTheme } from '../core/theme';
import { PRESETS } from '../core/period';
import type { Farm, Preferences, User } from '../core/types';
import { Field, apiFieldErrors } from '../components/ui';

const TABS = [
  { key: 'profil', label: 'Mon profil', icon: UserIcon },
  { key: 'exploitation', label: 'Mon exploitation', icon: Tractor },
  { key: 'preferences', label: 'Préférences', icon: Palette },
  { key: 'securite', label: 'Sécurité et données', icon: KeyRound },
] as const;

const ALERT_KINDS: [string, string][] = [
  ['finance', 'Argent : dépenses supérieures aux revenus'],
  ['harvest', 'Récoltes qui approchent'],
  ['maintenance', 'Entretiens de matériel à faire ou en retard'],
  ['equipment', 'Matériel en panne'],
  ['stock', 'Stocks presque épuisés'],
  ['workforce', 'Paie incomplète (employés)'],
  ['task', 'Tâches en retard'],
  ['invoice', 'Factures impayées'],
  ['budget', 'Budget dépassé'],
];

export default function ProfilePage() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.key === params.get('onglet'))?.key || 'profil';

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Profil et paramètres</h1>
          <p>Vos informations, votre exploitation et la façon dont le site s'affiche.</p>
        </div>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.key} type="button" role="tab" aria-selected={tab === t.key} className={`pill${tab === t.key ? ' on' : ''}`}
            onClick={() => setParams({ onglet: t.key }, { replace: true })}>
            <t.icon size={16} /> {t.label}
          </button>
        ))}
      </div>
      <div className="stack" style={{ maxWidth: 780 }}>
        {tab === 'profil' && <ProfileTab />}
        {tab === 'exploitation' && <FarmTab />}
        {tab === 'preferences' && <PreferencesTab />}
        {tab === 'securite' && <SecurityTab />}
      </div>
    </>
  );
}

function Panel({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <section className="card card-pad panel">
      <div><h2>{title}</h2>{subtitle && <p className="muted small">{subtitle}</p>}</div>
      {children}
    </section>
  );
}

function Notice({ ok, error }: { ok?: string | null; error?: string | null }) {
  if (error) return <div className="alert alert-danger" role="alert"><AlertCircle size={18} /> <span>{error}</span></div>;
  if (ok) return <div className="alert alert-success" role="status"><CheckCircle2 size={18} /> <span>{ok}</span></div>;
  return null;
}

/** Recadre la photo en carré de 256 px avant l'envoi : quelques dizaines de Ko seulement. */
function shrinkImage(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const side = Math.min(img.width, img.height);
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 256;
      canvas.getContext('2d')!.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, 256, 256);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('image')); };
    img.src = url;
  });
}

export function Avatar({ src, name, size = 36 }: { src?: string; name: string; size?: number }) {
  if (src) return <img className="avatar" src={src} alt="" width={size} height={size} style={{ width: size, height: size, objectFit: 'cover' }} />;
  return <div className="avatar" aria-hidden style={{ width: size, height: size, fontSize: size * 0.36 }}>{initials(name)}</div>;
}

function ProfileTab() {
  const { user, preferences, savePreferences, setUser } = useAuth();
  const [form, setForm] = useState({
    full_name: user?.full_name || '', email: user?.email || '', location: user?.location || '', date_of_birth: user?.date_of_birth || '',
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  async function choosePhoto(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setPhotoError(null);
    try { await savePreferences({ avatar: await shrinkImage(file) }); }
    catch (err) { setPhotoError(errorMessage(err, "Cette image n'a pas pu être lue.")); }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErrors({}); setOk(null);
    try {
      const { data } = await api.patch<User>('/users/me/', { ...form, date_of_birth: form.date_of_birth || null });
      setUser(data);
      setOk('Profil enregistré.');
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setBusy(false); }
  }

  const set = (key: keyof typeof form) => (e: ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: e.target.value });

  return (
    <>
      <Panel title="Photo de profil">
        <div className="avatar-row">
          <Avatar src={preferences.avatar} name={user?.full_name || ''} size={88} />
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={choosePhoto} />
            <button type="button" className="btn btn-primary" onClick={() => input.current?.click()}><Camera size={17} /> Choisir une photo</button>
            {preferences.avatar && <button type="button" className="btn btn-secondary" onClick={() => savePreferences({ avatar: '' })}><Trash2 size={16} /> Retirer</button>}
          </div>
        </div>
        <Notice error={photoError} />
      </Panel>
      <Panel title="Mes informations" subtitle={user ? `Compte créé le ${date(user.date_joined)}` : undefined}>
        <form className="form-grid" onSubmit={submit}>
          <Notice ok={ok} error={errors._} />
          <div className="form-grid two">
            <Field label="Nom complet" error={errors.full_name}><input className="input" value={form.full_name} onChange={set('full_name')} required /></Field>
            <Field label="Adresse e-mail" error={errors.email} hint="Sert aussi à vous connecter."><input className="input" type="email" value={form.email} onChange={set('email')} /></Field>
            <Field label="Numéro de téléphone" hint="Identifiant de connexion : il ne se modifie pas ici."><input className="input" value={user?.phone || 'Non renseigné'} disabled /></Field>
            <Field label="Localité" error={errors.location}><input className="input" value={form.location} onChange={set('location')} /></Field>
            <Field label="Date de naissance" error={errors.date_of_birth}><input className="input" type="date" value={form.date_of_birth} onChange={set('date_of_birth')} /></Field>
          </div>
          <div><button className="btn btn-primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer'}</button></div>
        </form>
      </Panel>
    </>
  );
}

function FarmTab() {
  const { farm, setFarm } = useAuth();
  const [form, setForm] = useState({ name: farm?.name || '', region: farm?.region || '', total_area_ha: farm?.total_area_ha || '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErrors({}); setOk(null);
    try {
      const { data } = await api.patch<Farm>('/enterprise/farm/', { ...form, total_area_ha: form.total_area_ha || null });
      setFarm(data);
      setOk('Exploitation enregistrée.');
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setBusy(false); }
  }

  return (
    <Panel title="Mon exploitation" subtitle="Ces informations apparaissent en haut du site et sur les rapports.">
      <form className="form-grid" onSubmit={submit}>
        <Notice ok={ok} error={errors._} />
        <div className="form-grid two">
          <Field label="Nom de l'exploitation" error={errors.name}><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></Field>
          <Field label="Région" error={errors.region}><input className="input" value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} /></Field>
          <Field label="Surface totale déclarée (ha)" error={errors.total_area_ha} hint="Utilisée seulement si aucune parcelle n'est saisie.">
            <input className="input" type="number" min="0" step="0.1" value={form.total_area_ha} onChange={(e) => setForm({ ...form, total_area_ha: e.target.value })} />
          </Field>
        </div>
        <div><button className="btn btn-primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer'}</button></div>
      </form>
    </Panel>
  );
}

function Choices<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <div className="field">
      <label>{label}</label>
      <div className="filter-pills" role="group" aria-label={label}>
        {options.map(([key, text]) => (
          <button key={key} type="button" aria-pressed={value === key} className={`pill${value === key ? ' on' : ''}`} onClick={() => onChange(key)}>{text}</button>
        ))}
      </div>
    </div>
  );
}

function PreferencesTab() {
  const { preferences, savePreferences } = useAuth();
  const { setMode } = useTheme();
  const [error, setError] = useState<string | null>(null);

  async function save(changes: Partial<Preferences>) {
    setError(null);
    if (changes.theme) setMode(changes.theme);
    try { await savePreferences(changes); } catch (e) { setError(errorMessage(e)); }
  }

  const toggleAlert = (kind: string) => save({
    hidden_alerts: preferences.hidden_alerts.includes(kind) ? preferences.hidden_alerts.filter((k) => k !== kind) : [...preferences.hidden_alerts, kind],
  });

  return (
    <>
      <Panel title="Affichage" subtitle="Chaque choix est enregistré aussitôt.">
        <Notice error={error} />
        <Choices label="Thème" value={preferences.theme} onChange={(theme) => save({ theme })}
          options={[['system', "Comme l'appareil"], ['light', 'Clair'], ['dark', 'Sombre']]} />
        <Choices label="Taille du texte" value={preferences.text_size} onChange={(text_size) => save({ text_size })}
          options={[['normal', 'Normal'], ['large', 'Grand']]} />
        <Choices label="Période affichée à l'ouverture" value={preferences.default_period} onChange={(default_period) => save({ default_period })}
          options={PRESETS.map((p) => [p.key, p.label])} />
      </Panel>
      <Panel title="Alertes affichées" subtitle="Décochez ce que vous ne voulez pas voir sur la vue d'ensemble.">
        <div className="check-grid">
          {ALERT_KINDS.map(([kind, label]) => (
            <label key={kind} className="check">
              <input type="checkbox" checked={!preferences.hidden_alerts.includes(kind)} onChange={() => toggleAlert(kind)} />
              <span><span><Bell size={13} /> {label}</span></span>
            </label>
          ))}
        </div>
      </Panel>
    </>
  );
}

function SecurityTab() {
  const { user, login, logout } = useAuth();
  const [form, setForm] = useState({ old_password: '', new_password: '', again: '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setErrors({}); setOk(null);
    if (form.new_password !== form.again) { setErrors({ again: 'Les deux mots de passe sont différents.' }); return; }
    setBusy(true);
    try {
      await api.post('/users/auth/password/change/', { old_password: form.old_password, new_password: form.new_password });
      setForm({ old_password: '', new_password: '', again: '' });
      setOk('Mot de passe changé. Les autres appareils ont été déconnectés.');
      // Le serveur révoque toutes les sessions : on en ouvre une nouvelle ici
      if (user) await login(user.phone ? { phone_number: user.phone } : { email: user.email }, form.new_password);
    } catch (err) { setErrors(apiFieldErrors(err)); } finally { setBusy(false); }
  }

  async function exportData() {
    setExportError(null);
    try {
      const { data } = await api.get('/privacy/export/');
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
      const a = document.createElement('a');
      a.href = url; a.download = 'mes-donnees-naatal-agro.json';
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setExportError(errorMessage(e)); }
  }

  const field = (key: keyof typeof form, label: string, autoComplete: string) => (
    <Field label={label} error={errors[key]}>
      <input className="input" type="password" autoComplete={autoComplete} value={form[key]} required
        onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
    </Field>
  );

  return (
    <>
      <Panel title="Changer le mot de passe">
        <form className="form-grid" onSubmit={submit}>
          <Notice ok={ok} error={errors._} />
          {field('old_password', 'Mot de passe actuel', 'current-password')}
          <div className="form-grid two">
            {field('new_password', 'Nouveau mot de passe', 'new-password')}
            {field('again', 'Nouveau mot de passe, encore', 'new-password')}
          </div>
          <div><button className="btn btn-primary" disabled={busy}>{busy ? 'Un instant…' : 'Changer le mot de passe'}</button></div>
        </form>
      </Panel>
      <Panel title="Mes données" subtitle="Téléchargez tout ce que Naatal Agro conserve sur votre compte.">
        <Notice error={exportError} />
        <div><button type="button" className="btn btn-secondary" onClick={exportData}><Download size={17} /> Télécharger mes données</button></div>
      </Panel>
      <Panel title="Session">
        <div><button type="button" className="btn btn-danger" onClick={logout}><LogOut size={17} /> Se déconnecter</button></div>
      </Panel>
    </>
  );
}
