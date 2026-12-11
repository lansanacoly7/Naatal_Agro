import { useState } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { api } from '../core/api';
import { useApi } from '../core/useApi';
import { DeleteDialog, QuickForm } from '../components/forms';
import { ErrorState, Spinner } from '../components/ui';

interface Member { id: string; full_name: string; role: string; role_label: string; login: string }

const ROLES: [string, string][] = [['gestionnaire', 'Gestionnaire'], ['comptable', 'Comptable'], ['chef_culture', 'Chef de culture']];
const RIGHTS = [
  ['Gestionnaire', 'Voit et modifie tout, y compris avec l’assistant IA. Ne gère pas l’équipe.'],
  ['Comptable', 'Voit tout ; saisit les dépenses, ventes, achats et salaires.'],
  ['Chef de culture', 'Gère les parcelles, cultures, tâches, stocks et matériel. Pas la paie ni les écritures.'],
];

export default function TeamPage() {
  const team = useApi<Member[]>('/enterprise/team/');
  const [editing, setEditing] = useState<Member | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Member | null>(null);
  const current = editing && editing !== 'new' ? editing : null;
  const done = () => { setEditing(null); setDeleting(null); team.reload(); };

  return (
    <>
      <div className="page-head">
        <div><h1>Mon équipe</h1><p>Donnez à chacun son propre accès, avec ses droits.</p></div>
        <button className="btn btn-primary" onClick={() => setEditing('new')}><Plus size={17} /> Ajouter une personne</button>
      </div>
      {!team.data ? (
        <div className="card">{team.error ? <ErrorState message={team.error} onRetry={team.reload} /> : <Spinner />}</div>
      ) : (
        <div className="dash">
          <section className="card">
            {team.data.length ? (
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Nom</th><th>Rôle</th><th>Se connecte avec</th><th><span className="sr-only">Actions</span></th></tr></thead>
                  <tbody>
                    {team.data.map((m) => (
                      <tr key={m.id}>
                        <td><strong>{m.full_name}</strong></td>
                        <td><span className="badge badge-green">{m.role_label}</span></td>
                        <td>{m.login}</td>
                        <td className="actions">
                          <div className="row-actions">
                            <button className="icon-btn" title="Changer le rôle" aria-label={`Modifier ${m.full_name}`} onClick={() => setEditing(m)}><Pencil size={16} /></button>
                            <button className="icon-btn" title="Retirer" aria-label={`Retirer ${m.full_name}`} onClick={() => setDeleting(m)}><Trash2 size={16} /></button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p className="muted" style={{ padding: 20 }}>Vous êtes seul pour le moment.</p>}
          </section>
          <section className="card" style={{ padding: 20 }}>
            <h2>Les rôles</h2>
            {RIGHTS.map(([role, text]) => <p key={role} style={{ marginTop: 10 }}><strong>{role}</strong> — {text}</p>)}
          </section>
        </div>
      )}
      {editing && (
        <QuickForm title={current ? `Modifier ${current.full_name}` : 'Nouvelle personne'} onClose={() => setEditing(null)}
          fields={[
            { name: 'full_name', label: 'Nom complet', value: current?.full_name },
            { name: 'role', label: 'Rôle', type: 'select', options: ROLES, value: current?.role || 'chef_culture' },
            ...(current ? [] : [
              { name: 'identifier', label: 'Téléphone ou e-mail' },
              { name: 'password', label: 'Mot de passe provisoire', hint: 'Au moins 8 caractères ; communiquez-le à la personne' },
            ]),
          ]}
          onSubmit={async (v) => {
            if (current) await api.patch(`/enterprise/team/${current.id}/`, v);
            else await api.post('/enterprise/team/', v);
            done();
          }} />
      )}
      {deleting && <DeleteDialog title="Retirer de l’équipe" url={`/enterprise/team/${deleting.id}/`} onClose={() => setDeleting(null)} onDone={done}>{deleting.full_name} ne pourra plus se connecter.</DeleteDialog>}
    </>
  );
}
