import { FormEvent, useState } from 'react';
import { AxiosError } from 'axios';
import { AlertCircle, BarChart3, Bot, Eye, EyeOff, LogIn, Mail, Map, Smartphone, UserPlus, Users } from 'lucide-react';
import { useAuth } from '../core/auth';
import { errorMessage } from '../core/api';
import { normalisePhone } from '../core/format';
import type { Identifier } from '../core/types';
import { Logo, ThemeToggle, apiFieldErrors } from '../components/ui';

type Method = 'phone' | 'email';

export default function LoginPage() {
  const { login, register } = useAuth();
  const [creating, setCreating] = useState(false);
  const [method, setMethod] = useState<Method>('phone');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [accepted, setAccepted] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function identifier(): Identifier | null {
    if (method === 'phone') {
      const international = normalisePhone(phone);
      if (!international) setError("Numéro invalide. Saisissez les 9 chiffres de votre numéro, par exemple 77 000 00 00.");
      return international ? { phone_number: international } : null;
    }
    const clean = email.trim().toLowerCase();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(clean)) {
      setError('Adresse e-mail invalide, par exemple nom@domaine.sn.');
      return null;
    }
    return { email: clean };
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (creating && !name.trim()) { setError('Saisissez votre nom complet.'); return; }
    const who = identifier();
    if (!who) return;
    if (!password) { setError('Saisissez votre mot de passe.'); return; }
    if (creating && !accepted) { setError('Acceptez la politique de confidentialité pour créer le compte.'); return; }
    setSubmitting(true);
    try {
      if (creating) await register(who, { full_name: name.trim(), password, privacy_accepted: accepted });
      else await login(who, password);
    } catch (e) {
      const status = (e as AxiosError)?.response?.status;
      if (creating && status === 400) setError(Object.values(apiFieldErrors(e))[0]);
      else setError(status === 401 || status === 400
        ? 'Identifiant ou mot de passe incorrect.'
        : errorMessage(e, 'Connexion impossible pour le moment. Réessayez.'));
    } finally {
      setSubmitting(false);
    }
  }

  const SubmitIcon = creating ? UserPlus : LogIn;

  return (
    <div className="auth">
      <aside className="auth-visual">
        <div className="auth-brand"><img src="/logo-mark.png" alt="" /> Naatal Agro</div>
        <div className="auth-pitch">
          <span className="badge badge-gold" style={{ background: 'rgba(217,119,6,0.9)', color: '#fff' }}>Grandes exploitations</span>
          <h1 style={{ marginTop: 14 }}>Le pilote de votre exploitation agricole.</h1>
          <p>Parcelles, équipes, matériel et finances réunis au même endroit, avec une IA qui analyse vos propres chiffres.</p>
          <div className="auth-points">
            <span><Map size={15} /> Parcelles</span>
            <span><BarChart3 size={15} /> Bénéfices détaillés</span>
            <span><Users size={15} /> Employés</span>
            <span><Bot size={15} /> Assistant IA</span>
          </div>
        </div>
      </aside>

      <main className="auth-panel" style={{ position: 'relative' }}>
        <div className="auth-theme"><ThemeToggle /></div>
        <form className="auth-form" onSubmit={onSubmit} noValidate>
          <div className="auth-mobile-logo"><Logo size={72} /></div>
          <header>
            <h1>{creating ? 'Créer un compte' : 'Connexion'}</h1>
            <p>{creating ? 'Avec votre numéro de téléphone ou votre adresse e-mail.' : "Le même compte que l'application mobile Naatal Agro."}</p>
          </header>

          {error && (
            <div className="alert alert-danger" role="alert"><AlertCircle size={18} /> <span>{error}</span></div>
          )}

          <div className="method-switch" role="tablist" aria-label="Se connecter avec">
            <button type="button" role="tab" aria-selected={method === 'phone'} className={method === 'phone' ? 'on' : ''}
              onClick={() => { setMethod('phone'); setError(null); }}><Smartphone size={17} /> Téléphone</button>
            <button type="button" role="tab" aria-selected={method === 'email'} className={method === 'email' ? 'on' : ''}
              onClick={() => { setMethod('email'); setError(null); }}><Mail size={17} /> Adresse e-mail</button>
          </div>

          {creating && (
            <div className="field">
              <label htmlFor="name">Nom complet</label>
              <input id="name" className="input" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
          )}

          {method === 'phone' ? (
            <div className="field">
              <label htmlFor="phone">Numéro de téléphone</label>
              <div className="input-wrap">
                <span className="input-prefix">+221</span>
                <input id="phone" className="input has-prefix" type="tel" inputMode="tel" autoComplete="username"
                  placeholder="77 000 00 00" value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
            </div>
          ) : (
            <div className="field">
              <label htmlFor="email">Adresse e-mail</label>
              <input id="email" className="input" type="email" inputMode="email" autoComplete="username"
                placeholder="nom@domaine.sn" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
          )}

          <div className="field">
            <label htmlFor="password">Mot de passe</label>
            <div className="input-wrap">
              <input
                id="password" className="input has-suffix" type={showPassword ? 'text' : 'password'}
                autoComplete={creating ? 'new-password' : 'current-password'} value={password} onChange={(e) => setPassword(e.target.value)}
              />
              <span className="input-suffix">
                <button type="button" className="icon-btn" onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}>
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </span>
            </div>
            {creating && <span className="hint">8 caractères au minimum, pas seulement des chiffres.</span>}
          </div>

          {creating && (
            <label className="check">
              <input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
              <span>J'accepte la politique de confidentialité de Naatal Agro.</span>
            </label>
          )}

          <button className="btn btn-primary btn-lg btn-block" type="submit" disabled={submitting}>
            {submitting ? <span className="spinner" style={{ width: 18, height: 18, borderWidth: 2 }} /> : <SubmitIcon size={18} />}
            {submitting ? 'Un instant…' : creating ? 'Créer mon compte' : 'Se connecter'}
          </button>

          <p className="auth-foot">
            {creating ? 'Vous avez déjà un compte ? ' : 'Pas encore de compte ? '}
            <button type="button" className="link-btn" onClick={() => { setCreating((v) => !v); setError(null); }}>
              {creating ? 'Se connecter' : 'Créer un compte'}
            </button>
          </p>
        </form>
      </main>
    </div>
  );
}
