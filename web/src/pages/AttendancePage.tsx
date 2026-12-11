import { useEffect, useMemo, useState } from 'react';
import { Save } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import { fcfa, num } from '../core/format';
import { Pager, SearchBox, useList } from '../components/paging';
import { today } from '../components/forms';
import { ErrorState, Spinner } from '../components/ui';

interface Row { id: string; name: string; position: string; daily: boolean; present: boolean; days: number; due: number }

export default function AttendancePage() {
  const [day, setDay] = useState(today());
  const data = useApi<{ date: string; employees: Row[] }>('/enterprise/attendance/', { date: day });
  const [present, setPresent] = useState<Set<string>>(new Set());
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => { if (data.data) setPresent(new Set(data.data.employees.filter((e) => e.present).map((e) => e.id))); }, [data.data]);
  const rows = data.data?.employees || [];
  const list = useList(rows, (e) => `${e.name} ${e.position}`, 20);
  const dailyTotal = useMemo(() => rows.filter((e) => e.daily).reduce((s, e) => s + e.due, 0), [rows]);

  function toggle(id: string) {
    setMessage('');
    setPresent((p) => { const n = new Set(p); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  }

  async function save() {
    setSaving(true); setError(''); setMessage('');
    try {
      const { data: r } = await api.post('/enterprise/attendance/', { date: day, present: [...present] });
      setMessage(`${r.saved} présent(s) enregistré(s).`);
      data.reload();
    } catch (e) { setError(errorMessage(e)); } finally { setSaving(false); }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Présences et paie</h1><p>Cochez qui est venu travailler. Le salaire des journaliers du mois se calcule tout seul.</p></div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <input className="input" type="date" value={day} max={today()} onChange={(e) => setDay(e.target.value)} aria-label="Jour" />
          <button className="btn btn-primary" onClick={save} disabled={saving || !data.data}><Save size={17} /> {saving ? 'Enregistrement…' : 'Enregistrer'}</button>
        </div>
      </div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      {message && <div className="alert alert-success" role="status">{message}</div>}
      {!data.data ? (
        <div className="card">{data.error ? <ErrorState message={data.error} onRetry={data.reload} /> : <Spinner />}</div>
      ) : (
        <section className="card">
          <header className="card-section-head">
            <div>
              <h2>{present.size} présent(s) sur {rows.length}</h2>
              <p className="muted small">À payer ce mois aux journaliers : <strong>{fcfa(dailyTotal)}</strong></p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button className="btn btn-secondary btn-sm" onClick={() => setPresent(new Set(rows.map((e) => e.id)))}>Tout le monde</button>
              <button className="btn btn-secondary btn-sm" onClick={() => setPresent(new Set())}>Personne</button>
              <SearchBox list={list} label="Chercher une personne…" />
            </div>
          </header>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Présent</th><th>Employé</th><th style={{ textAlign: 'right' }}>Jours ce mois</th><th style={{ textAlign: 'right' }}>Salaire du mois</th></tr></thead>
              <tbody>
                {list.rows.map((e) => (
                  <tr key={e.id} onClick={() => toggle(e.id)} style={{ cursor: 'pointer' }}>
                    <td><input type="checkbox" checked={present.has(e.id)} onChange={() => toggle(e.id)} onClick={(ev) => ev.stopPropagation()} aria-label={`${e.name} présent`} style={{ width: 22, height: 22 }} /></td>
                    <td><strong>{e.name}</strong><div className="muted small">{e.position}</div></td>
                    <td style={{ textAlign: 'right' }}>{num(e.days)}</td>
                    <td style={{ textAlign: 'right' }}>{fcfa(e.due)}<div className="muted small">{e.daily ? 'à la journée' : 'mensuel fixe'}</div></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager list={list} />
        </section>
      )}
    </>
  );
}
