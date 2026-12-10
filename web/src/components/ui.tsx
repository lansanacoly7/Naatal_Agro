import { ReactNode } from 'react';
import { AlertTriangle, Moon, RefreshCw, Sun } from 'lucide-react';
import { useTheme } from '../core/theme';
import { errorMessage } from '../core/api';
import { fcfa, NOT_COMPUTABLE } from '../core/format';

export function Spinner({ label = 'Chargement…' }: { label?: string }) {
  return (
    <div className="state" role="status" aria-live="polite">
      <div className="spinner" />
      <span className="small">{label}</span>
    </div>
  );
}

export function FullPageSpinner({ label }: { label?: string }) {
  return <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center' }}><Spinner label={label} /></div>;
}

/** État vide : explique ce qui manque et propose l'action pour le saisir. */
export function EmptyState({ icon, title, children, action }: {
  icon: ReactNode; title: string; children?: ReactNode; action?: ReactNode;
}) {
  return (
    <div className="state">
      <div className="state-icon">{icon}</div>
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state error" role="alert">
      <div className="state-icon"><AlertTriangle size={26} /></div>
      <h3>Les données n'ont pas pu être chargées</h3>
      <p>{message}</p>
      {onRetry && (
        <button className="btn btn-secondary" onClick={onRetry}><RefreshCw size={16} /> Réessayer</button>
      )}
    </div>
  );
}

export function ThemeToggle({ className = 'icon-btn', onChange }: { className?: string; onChange?: (theme: 'light' | 'dark') => void }) {
  const { theme, setMode } = useTheme();
  const next = theme === 'dark' ? 'light' : 'dark';
  const label = theme === 'dark' ? 'Passer au thème clair' : 'Passer au thème sombre';
  return (
    <button type="button" className={className} onClick={() => { setMode(next); onChange?.(next); }} title={label} aria-label={label}>
      {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}

export function Logo({ size = 38 }: { size?: number }) {
  return <img src="/logo-mark.png" alt="" width={size} height={size} style={{ objectFit: 'contain' }} />;
}

/** Champ de formulaire : libellé, contrôle, puis erreur ou aide. */
export function Field({ label, hint, error, children }: { label: string; hint?: string; error?: string; children: ReactNode }) {
  return (
    <div className="field">
      <label>{label}</label>
      {children}
      {error ? <span className="error-text">{error}</span> : hint ? <span className="hint">{hint}</span> : null}
    </div>
  );
}

/** Montant FCFA ; `null` s'affiche « non calculable », une perte en couleur de perte. */
export function Money({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) return <span className="muted">{NOT_COMPUTABLE}</span>;
  return <span className={value < 0 ? 'neg' : ''}>{fcfa(value)}</span>;
}

/** Erreurs de validation renvoyées par l'API -> { champ: message } ; `_` pour une erreur générale. */
export function apiFieldErrors(err: unknown): Record<string, string> {
  const body = (err as { response?: { data?: unknown } })?.response?.data;
  if (body && typeof body === 'object' && !Array.isArray(body) && !('detail' in body)) {
    return Object.fromEntries(Object.entries(body as Record<string, unknown>).map(([k, v]) => [k === 'non_field_errors' ? '_' : k, Array.isArray(v) ? String(v[0]) : String(v)]));
  }
  return { _: errorMessage(err) };
}
