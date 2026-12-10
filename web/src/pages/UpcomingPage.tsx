import { Hammer } from 'lucide-react';
import type { NavItem } from '../routes';

/** Écran pas encore construit : on le dit franchement, sans chiffre de remplissage. */
export default function UpcomingPage({ item }: { item: NavItem }) {
  return (
    <>
      <div className="page-head">
        <div>
          <h1>{item.label}</h1>
          <p>Cet écran est en cours de construction.</p>
        </div>
      </div>
      <div className="card card-pad soon">
        <div style={{ display: 'flex', gap: 14, alignItems: 'center' }}>
          <div className="state-icon"><Hammer size={24} /></div>
          <div>
            <h2>Bientôt disponible</h2>
            <p className="muted">Les données existent déjà côté serveur ; l'affichage arrive à l'étape suivante.</p>
          </div>
        </div>
        <div>
          <h3 style={{ marginBottom: 8 }}>Ce que contiendra cet écran</h3>
          <ul>{item.plan.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      </div>
    </>
  );
}
