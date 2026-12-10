import { FormEvent, useState } from 'react';
import { AxiosError } from 'axios';
import { AlertCircle, BarChart3, Bot, Eye, EyeOff, LogIn, Map, Users } from 'lucide-react';
import { useAuth } from '../core/auth';
import { errorMessage } from '../core/api';
import { normalisePhone } from '../core/format';
import { Logo, ThemeToggle } from '../components/ui';

export default function LoginPage() {
  const { login } = useAuth();
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const international = normalisePhone(phone);
    if (!international) {
      setError("Numéro invalide. Saisissez les 9 chiffres de votre numéro, par exemple 77 000 00 00.");
      return;
    }
    if (!password) {
      setError('Saisissez votre mot de passe.');
      return;
    }
    setSubmitting(true);
    try {
      await login(international, password);
    } catch (e) {
      const status = (e as AxiosError)?.response?.status;
      setError(status === 401 || status === 400
        ? 'Numéro ou mot de passe incorrect.'
        : errorMessage(e, 'Connexion impossible pour le moment. Réessayez.'));
    } finally {
      setSubmitting(false);
    }
  }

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
            <h1>Connexion</h1>
            <p>Utilisez le même compte que l'application mobile Naatal Agro.</p>
          </header>

          {error && (
            <div className="alert alert-danger" role="alert"><AlertCircle size={18} /> <span>{error}</span></div>
          )}

          <div className="field">
            <label htmlFor="phone">Numéro de téléphone</label>
            <div className="input-wrap">
              <span className="input-prefix">+221</span>
              <input
                id="phone" className="input has-prefix" type="tel" inputMode="tel" autoComplete="username"
                placeholder="77 000 00 00" value={phone} onChange={(e) => setPhone(e.target.value)} autoFocus
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="password">Mot de passe</label>
            <div className="input-wrap">
              <input
                id="password" className="input has-suffix" type={showPassword ? 'text' : 'password'}
                autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)}
              />
              <span className="input-suffix">
                <button type="button" className="icon-btn" onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}>
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </span>
            </div>
          </div>

          <button className="btn btn-primary btn-lg btn-block" type="submit" disabled={submitting}>
            {submitting ? <span className="spinner" style={{ width: 18, height: 18, borderWidth: 2 }} /> : <LogIn size={18} />}
            {submitting ? 'Connexion…' : 'Se connecter'}
          </button>

          <p className="auth-foot">
            Pas encore de compte ? Créez-le depuis l'application mobile Naatal Agro, puis revenez ici.
          </p>
        </form>
      </main>
    </div>
  );
}
