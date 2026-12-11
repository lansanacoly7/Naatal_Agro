import { useState } from 'react';
import { Pencil } from 'lucide-react';
import { api } from '../core/api';
import { useApi } from '../core/useApi';
import { fcfa } from '../core/format';
import { QuickForm, decimal } from '../components/forms';
import { ErrorState, Spinner } from '../components/ui';

interface Row { category: string; label: string; planned: number | null; spent: number; used_pct: number | null }

export default function BudgetPage() {
  const current = new Date().getFullYear();
  const [year, setYear] = useState(current);
  const budget = useApi<{ year: number; rows: Row[] }>('/enterprise/budget/', { year: String(year) });
  const [editing, setEditing] = useState<Row | null>(null);
  const rows = budget.data?.rows || [];
  const planned = rows.reduce((s, r) => s + (r.planned || 0), 0);
  const spent = rows.reduce((s, r) => s + r.spent, 0);

  return (
    <>
      <div className="page-head">
        <div><h1>Budget</h1><p>Ce que vous aviez prévu de dépenser, et ce que vous avez vraiment dépensé.</p></div>
        <select className="input" value={year} onChange={(e) => setYear(Number(e.target.value))} aria-label="Année" style={{ width: 120 }}>
          {[current + 1, current, current - 1, current - 2].map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      </div>
      {!budget.data ? (
        <div className="card">{budget.error ? <ErrorState message={budget.error} onRetry={budget.reload} /> : <Spinner />}</div>
      ) : (
        <section className="card">
          <header className="card-section-head">
            <div>
              <h2>{year} : {fcfa(spent)} dépensés{planned ? ` sur ${fcfa(planned)} prévus` : ''}</h2>
              <p className="muted small">Cliquez sur le crayon pour fixer le montant prévu d'une catégorie.</p>
            </div>
          </header>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Catégorie</th><th style={{ textAlign: 'right' }}>Prévu</th><th style={{ textAlign: 'right' }}>Dépensé</th><th style={{ width: '32%' }}>Consommé</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {rows.map((r) => {
                  const pct = r.used_pct;
                  const color = pct === null ? 'var(--muted)' : pct > 100 ? 'var(--series-loss)' : pct > 85 ? '#d89614' : 'var(--series-revenue)';
                  return (
                    <tr key={r.category}>
                      <td><strong>{r.label}</strong></td>
                      <td style={{ textAlign: 'right' }}>{r.planned === null ? <span className="muted">non prévu</span> : fcfa(r.planned)}</td>
                      <td style={{ textAlign: 'right' }}>{fcfa(r.spent)}</td>
                      <td>
                        {pct === null ? <span className="muted small">—</span> : (
                          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                            <div className="ranked-track" style={{ flex: 1 }}><div className="ranked-bar" style={{ width: `${Math.min(pct, 100)}%`, background: color }} /></div>
                            <strong style={{ color, minWidth: 48, textAlign: 'right' }}>{pct} %</strong>
                          </div>
                        )}
                        {pct !== null && pct > 100 && <div className="small" style={{ color }}>Dépassement de {fcfa(r.spent - (r.planned || 0))}</div>}
                      </td>
                      <td className="actions"><button className="icon-btn" title="Fixer le prévu" aria-label={`Budget ${r.label}`} onClick={() => setEditing(r)}><Pencil size={16} /></button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {editing && (
        <QuickForm title={`Budget ${year} : ${editing.label}`} onClose={() => setEditing(null)}
          fields={[{ name: 'amount', label: 'Montant prévu (FCFA)', type: 'number', value: editing.planned?.toString(), hint: 'Laissez vide pour retirer' }]}
          onSubmit={async (v) => {
            await api.post('/enterprise/budget/', { year, category: editing.category, amount: decimal(v.amount) });
            setEditing(null); budget.reload();
          }} />
      )}
    </>
  );
}
