import { useState } from 'react';
import { AlertOctagon, CalendarCheck, Check, Pencil, Play, Plus, Trash2 } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import { date } from '../core/format';
import { Employee } from '../core/enterprise';
import { Pager, SearchBox, useList } from '../components/paging';
import { DeleteDialog, QuickForm, today } from '../components/forms';
import { ErrorState, Spinner } from '../components/ui';

interface Task {
  id: string; title: string; due_date: string; status: 'todo' | 'doing' | 'done'; priority: 'normal' | 'high';
  employee: string | null; employee_name: string | null; plot: string | null; plot_name: string | null; notes: string;
}

const VIEWS = [
  ['late', 'En retard'], ['week', '7 prochains jours'], ['later', 'Plus tard'], ['done', 'Terminées'],
] as const;
type View = (typeof VIEWS)[number][0];

export default function PlanningPage() {
  const tasks = useApi<Task[]>('/enterprise/tasks/');
  const employees = useApi<Employee[]>('/enterprise/employees/', { active: 'true' });
  const plots = useApi<{ id: string; name: string }[]>('/enterprise/plots/');
  const [view, setView] = useState<View>('week');
  const [editing, setEditing] = useState<Task | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Task | null>(null);
  const [error, setError] = useState('');

  const now = today();
  const inWeek = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
  const bucket = (t: Task): View => (t.status === 'done' ? 'done' : t.due_date < now ? 'late' : t.due_date <= inWeek ? 'week' : 'later');
  const all = tasks.data || [];
  const shown = all.filter((t) => bucket(t) === view);
  if (view === 'done') shown.reverse();
  const list = useList(shown, (t) => `${t.title} ${t.employee_name || ''} ${t.plot_name || ''}`, 15);
  const done = () => { setEditing(null); setDeleting(null); tasks.reload(); };

  async function move(t: Task, status: Task['status']) {
    setError('');
    try { await api.patch(`/enterprise/tasks/${t.id}/`, { status }); tasks.reload(); } catch (e) { setError(errorMessage(e)); }
  }

  const current = editing && editing !== 'new' ? editing : null;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Planning et tâches</h1>
          <p>Qui fait quoi, sur quelle parcelle, et pour quand.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Nouvelle tâche</button>
      </div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}

      {!tasks.data ? (
        <div className="card">{tasks.error ? <ErrorState message={tasks.error} onRetry={tasks.reload} /> : <Spinner label="Chargement du planning…" />}</div>
      ) : (
        <section className="card">
          <header className="card-section-head" style={{ flexWrap: 'wrap', gap: 12 }}>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {VIEWS.map(([key, label]) => (
                <button key={key} className={`btn btn-sm ${view === key ? 'btn-primary' : 'btn-secondary'}`} aria-pressed={view === key} onClick={() => setView(key)}>
                  {key === 'late' && <AlertOctagon size={15} />} {label} ({all.filter((t) => bucket(t) === key).length})
                </button>
              ))}
            </div>
            <SearchBox list={list} label="Chercher une tâche, une personne…" />
          </header>
          {list.rows.length ? (
            <ul className="timeline">
              {list.rows.map((t) => (
                <li key={t.id}>
                  <span className="tl-icon" style={bucket(t) === 'late' ? { background: 'var(--danger-soft)', color: 'var(--danger)' } : undefined}><CalendarCheck size={17} /></span>
                  <span className="tl-text">
                    <strong>{t.title}</strong>
                    <span className="muted small">{date(t.due_date)} · {t.employee_name || 'personne désignée : aucune'}{t.plot_name ? ` · ${t.plot_name}` : ''}</span>
                  </span>
                  {t.priority === 'high' && t.status !== 'done' && <span className="badge badge-danger">Urgente</span>}
                  {t.status === 'doing' && <span className="badge badge-warning">En cours</span>}
                  <div className="row-actions">
                    {t.status === 'todo' && <button className="icon-btn" title="Commencer" aria-label={`Commencer ${t.title}`} onClick={() => move(t, 'doing')}><Play size={16} /></button>}
                    {t.status !== 'done' && <button className="icon-btn" title="Terminer" aria-label={`Terminer ${t.title}`} onClick={() => move(t, 'done')}><Check size={16} /></button>}
                    <button className="icon-btn" title="Modifier" aria-label={`Modifier ${t.title}`} onClick={() => setEditing(t)}><Pencil size={16} /></button>
                    <button className="icon-btn" title="Supprimer" aria-label={`Supprimer ${t.title}`} onClick={() => setDeleting(t)}><Trash2 size={16} /></button>
                  </div>
                </li>
              ))}
            </ul>
          ) : <p className="muted" style={{ padding: 20 }}>Aucune tâche ici.</p>}
          <Pager list={list} />
        </section>
      )}

      {editing && (
        <QuickForm title={current ? 'Modifier la tâche' : 'Nouvelle tâche'} onClose={() => setEditing(null)}
          fields={[
            { name: 'title', label: 'Que faut-il faire ?', value: current?.title },
            { name: 'due_date', label: 'Pour le', type: 'date', value: current?.due_date || now },
            { name: 'employee', label: 'Qui', type: 'select', value: current?.employee || '', options: [['', 'Personne pour le moment'], ...(employees.data || []).map((e) => [e.id, `${e.full_name} — ${e.position}`] as [string, string])] },
            { name: 'plot', label: 'Parcelle', type: 'select', value: current?.plot || '', options: [['', 'Aucune'], ...(plots.data || []).map((p) => [p.id, p.name] as [string, string])] },
            { name: 'priority', label: 'Priorité', type: 'select', value: current?.priority || 'normal', options: [['normal', 'Normale'], ['high', 'Urgente']] },
            { name: 'notes', label: 'Précisions', type: 'textarea', value: current?.notes },
          ]}
          onSubmit={async (v) => {
            const body = { ...v, employee: v.employee || null, plot: v.plot || null };
            if (current) await api.patch(`/enterprise/tasks/${current.id}/`, body);
            else await api.post('/enterprise/tasks/', body);
            done();
          }} />
      )}
      {deleting && <DeleteDialog title="Supprimer la tâche" url={`/enterprise/tasks/${deleting.id}/`} onClose={() => setDeleting(null)} onDone={done}>« {deleting.title} » sera supprimée.</DeleteDialog>}
    </>
  );
}
