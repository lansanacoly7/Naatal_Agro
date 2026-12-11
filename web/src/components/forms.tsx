import { FormEvent, ReactNode, useState } from 'react';
import { AlertCircle } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import Modal, { ConfirmDialog } from './Modal';
import { Field, apiFieldErrors } from './ui';

export interface FormField {
  name: string;
  label: string;
  type?: 'text' | 'number' | 'date' | 'select' | 'textarea';
  options?: [string, string][];
  /** Propositions pour un champ texte (saisie libre possible). */
  suggestions?: string[];
  hint?: string;
  value?: string;
}

/** Fenêtre de saisie décrite par une liste de champs ; les erreurs de l'API s'affichent sous chaque champ. */
export function QuickForm({ title, fields, onClose, onSubmit, note }: {
  title: string; fields: FormField[]; onClose: () => void; note?: ReactNode;
  onSubmit: (values: Record<string, string>) => Promise<unknown>;
}) {
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(fields.map((f) => [f.name, f.value || ''])));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true); setErrors({});
    try { await onSubmit(values); } catch (err) { setErrors(apiFieldErrors(err)); setSaving(false); }
  }

  return (
    <Modal title={title} onClose={onClose}
      footer={<>
        <button className="btn btn-secondary" onClick={onClose}>Annuler</button>
        <button className="btn btn-primary" form="quick-form" type="submit" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
      </>}>
      <form id="quick-form" className="form-grid" onSubmit={submit} noValidate>
        {errors._ && <div className="alert alert-danger"><AlertCircle size={16} /><span>{errors._}</span></div>}
        {fields.map((f) => {
          const props = {
            className: f.type === 'textarea' ? 'input textarea' : 'input',
            value: values[f.name],
            onChange: (e: { target: { value: string } }) => setValues((v) => ({ ...v, [f.name]: e.target.value })),
          };
          return (
            <Field key={f.name} label={f.label} hint={f.hint} error={errors[f.name]}>
              {f.type === 'select' ? <select {...props}>{f.options!.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
                : f.type === 'textarea' ? <textarea {...props} rows={3} />
                  : <input {...props} type={f.type === 'date' ? 'date' : 'text'} inputMode={f.type === 'number' ? 'decimal' : undefined}
                    list={f.suggestions ? `list-${f.name}` : undefined} />}
              {f.suggestions && <datalist id={`list-${f.name}`}>{f.suggestions.map((s) => <option key={s} value={s} />)}</datalist>}
            </Field>
          );
        })}
        {note && <p className="muted small">{note}</p>}
      </form>
    </Modal>
  );
}

export function DeleteDialog({ title, url, onClose, onDone, children }: {
  title: string; url: string; onClose: () => void; onDone: () => void; children: ReactNode;
}) {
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

export const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

/** « 150 000,5 » -> "150000.5" (vide conservé). */
export const decimal = (v: string) => v.replace(/\s/g, '').replace(',', '.');
