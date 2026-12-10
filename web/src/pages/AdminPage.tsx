import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertOctagon, BookCheck, Bot, Bug, Check, ChevronLeft, ChevronRight, ExternalLink, Gauge, Landmark, MapPin, Search, ShieldAlert,
  ShieldCheck, Sigma, Store, UserCheck, UserX, Users, X,
} from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useAuth } from '../core/auth';
import { useApi } from '../core/useApi';
import { date, num, pct } from '../core/format';
import type { AIUsage, AdminSummary, AdminUser, MarketsOverview, PestsOverview, Proposal, ProposalList, UserPage } from '../core/admin';
import { ChartCard, DataTable, Legend, LineChart, RankedBars } from '../components/charts';
import { StatTile } from '../components/dashboard';
import { ConfirmDialog } from '../components/Modal';
import { EmptyState, ErrorState, Spinner } from '../components/ui';

/* Espace Administration de Naatal Agro.
   L'accès est vérifié par le serveur sur chaque route (403 pour un exploitant) : cette page ne fait qu'afficher.
   Aucune donnée inventée : « non calculable » quand une base manque, et aucun contenu de conversation. */

const TABS = [
  { key: 'utilisateurs', label: 'Utilisateurs', icon: Users },
  { key: 'ia', label: "Usage de l'IA", icon: Bot },
  { key: 'marches', label: 'Marchés et prix', icon: Store },
  { key: 'ravageurs', label: 'Alertes ravageurs', icon: Bug },
  { key: 'contenus', label: 'Contenus à valider', icon: BookCheck },
] as const;
type TabKey = typeof TABS[number]['key'];

const dateTime = (iso: string | null) => (iso
  ? new Date(iso).toLocaleString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
  : '—');

export default function AdminPage() {
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find((t) => t.key === params.get('onglet'))?.key || 'utilisateurs') as TabKey;
  const summary = useApi<AdminSummary>('/administration/summary/');

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Administration</h1>
          <p>Suivi de la plateforme Naatal Agro : comptes, usage de l'IA, sources des prix, ravageurs signalés et contenus à valider.</p>
        </div>
      </div>

      {summary.error && !summary.data ? (
        <div className="card" style={{ marginBottom: 20 }}><ErrorState message={summary.error} onRetry={summary.reload} /></div>
      ) : summary.data ? <SummaryTiles s={summary.data} /> : (
        <div className="tiles tiles-5" style={{ marginBottom: 20 }}>{TABS.map((t) => <div key={t.key} className="card tile skeleton" style={{ height: 112 }} />)}</div>
      )}

      <div className="tabs" role="tablist" aria-label="Rubriques de l'administration">
        {TABS.map((t) => (
          <button key={t.key} type="button" role="tab" aria-selected={tab === t.key} className={`pill${tab === t.key ? ' on' : ''}`}
            onClick={() => setParams({ onglet: t.key }, { replace: true })}>
            <t.icon size={16} /> {t.label}
            {t.key === 'contenus' && summary.data && summary.data.proposals.pending > 0 && <span className="count-dot">{summary.data.proposals.pending}</span>}
          </button>
        ))}
      </div>

      <div role="tabpanel">
        {tab === 'utilisateurs' && <UsersTab onChanged={summary.reload} />}
        {tab === 'ia' && <AIUsageTab />}
        {tab === 'marches' && <MarketsTab />}
        {tab === 'ravageurs' && <PestsTab />}
        {tab === 'contenus' && <ProposalsTab onChanged={summary.reload} />}
      </div>
    </>
  );
}

function SummaryTiles({ s }: { s: AdminSummary }) {
  return (
    <div className="tiles tiles-5" style={{ marginBottom: 20 }}>
      <StatTile label="Comptes actifs" value={num(s.users.active)} icon={<Users size={17} />}
        foot={<span>{num(s.users.total)} au total · {num(s.users.new_30d)} nouveau(x) en 30 j</span>} />
      <StatTile label="Questions à l'IA (30 j)" value={num(s.ai.calls_30d)} icon={<Bot size={17} />}
        foot={<span>{s.ai.failure_pct === null ? "taux d'échec non calculable" : `${pct(s.ai.failure_pct)} d'échecs`}</span>} />
      <StatTile label="Prix officiels" value={pct(s.markets.wfp_pct)} icon={<Landmark size={17} />}
        foot={<span>{s.markets.last_wfp_date ? `dernier relevé : ${date(s.markets.last_wfp_date)}` : 'aucun relevé officiel'}</span>} />
      <StatTile label="Alertes ravageurs" value={num(s.pests.alerts)} icon={<Bug size={17} />}
        foot={<span>{num(s.pests.reports_30d)} signalement(s) en 30 j</span>} />
      <StatTile label="Contenus à valider" value={num(s.proposals.pending)} icon={<BookCheck size={17} />} emphasis={s.proposals.pending > 0}
        foot={<span>{num(s.proposals.approved)} approuvé(s) · {num(s.proposals.rejected)} rejeté(s)</span>} />
    </div>
  );
}

/* ------------------------------------------------------------------ Utilisateurs */
function UsersTab({ onChanged }: { onChanged: () => void }) {
  const { user: me } = useAuth();
  const [typed, setTyped] = useState('');
  const [search, setSearch] = useState('');
  const [role, setRole] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [toggling, setToggling] = useState<AdminUser | null>(null);
  const { data, error, loading, reload } = useApi<UserPage>('/administration/users/', {
    search: search || undefined, role: role || undefined, status: status || undefined, page: String(page), page_size: '25',
  });

  // La recherche part 350 ms après la dernière frappe
  useEffect(() => {
    const t = setTimeout(() => { setSearch(typed.trim()); setPage(1); }, 350);
    return () => clearTimeout(t);
  }, [typed]);

  return (
    <section className="card">
      <header className="card-section-head">
        <div><h2>Comptes</h2><p className="muted small">Exploitants et administrateurs. Un compte désactivé ne peut plus se connecter.</p></div>
      </header>
      <div className="toolbar">
        <label className="search">
          <Search size={17} aria-hidden />
          <input type="search" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="Nom, téléphone, e-mail, exploitation…" aria-label="Rechercher un compte" />
        </label>
        <select className="input" aria-label="Rôle" value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }}>
          <option value="">Tous les rôles</option>
          <option value="farmer">Exploitants</option>
          <option value="admin">Administrateurs</option>
        </select>
        <select className="input" aria-label="État" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">Actifs et désactivés</option>
          <option value="active">Actifs</option>
          <option value="inactive">Désactivés</option>
        </select>
        <span className="grow" />
        {data && <span className="muted small">{num(data.count)} compte(s)</span>}
      </div>

      {error && !data ? <ErrorState message={error} onRetry={reload} />
        : !data ? <Spinner label="Chargement des comptes…" />
          : !data.results.length ? (
            <EmptyState icon={<Users size={24} />} title="Aucun compte ne correspond">Modifiez la recherche ou les filtres.</EmptyState>
          ) : (
            <div className={`table-wrap${loading ? ' is-refreshing' : ''}`}>
              <table className="table">
                <thead><tr>
                  <th>Compte</th><th>Exploitation</th><th>Rôle</th><th>Activité</th>
                  <th style={{ textAlign: 'right' }}>IA (30 j)</th><th>État</th><th><span className="sr-only">Actions</span></th>
                </tr></thead>
                <tbody>
                  {data.results.map((u) => (
                    <tr key={u.id} className={u.is_active ? '' : 'inactive'}>
                      <td><strong>{u.full_name}</strong><div className="muted small">{[u.phone, u.email].filter(Boolean).join(' · ') || u.username}</div></td>
                      <td>{u.farm ? <>{u.farm.name}{u.farm.is_demo && <> <span className="badge badge-gold">Démo</span></>}</> : <span className="muted">aucune</span>}</td>
                      <td>{u.is_platform_admin ? <span className="badge badge-info"><ShieldCheck size={12} /> Administrateur</span> : <span className="badge badge-muted">Exploitant</span>}</td>
                      <td className="small" style={{ whiteSpace: 'nowrap' }}>
                        <div>Inscrit le {date(u.date_joined)}</div>
                        <div className="muted">{u.last_login ? `Vu le ${dateTime(u.last_login)}` : 'Jamais connecté'}</div>
                      </td>
                      <td style={{ textAlign: 'right' }}>{u.ai_calls_30d === null ? <span className="muted">—</span> : num(u.ai_calls_30d)}</td>
                      <td>{u.is_active ? <span className="badge badge-green">Actif</span> : <span className="badge badge-danger">Désactivé</span>}</td>
                      <td className="actions">
                        {u.id !== me?.id && (
                          <button className="btn btn-secondary btn-sm" onClick={() => setToggling(u)}>
                            {u.is_active ? <><UserX size={15} /> Désactiver</> : <><UserCheck size={15} /> Réactiver</>}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

      {data && data.pages > 1 && (
        <nav className="pager" aria-label="Pages">
          <span className="muted small">{(data.page - 1) * data.page_size + 1}–{Math.min(data.page * data.page_size, data.count)} sur {data.count}</span>
          <button type="button" className="btn btn-secondary btn-sm" disabled={data.page <= 1} onClick={() => setPage(data.page - 1)}><ChevronLeft size={15} /> Précédent</button>
          <span className="small">Page {data.page} / {data.pages}</span>
          <button type="button" className="btn btn-secondary btn-sm" disabled={data.page >= data.pages} onClick={() => setPage(data.page + 1)}>Suivant <ChevronRight size={15} /></button>
        </nav>
      )}

      {toggling && <ToggleAccount user={toggling} onClose={() => setToggling(null)} onDone={() => { setToggling(null); reload(); onChanged(); }} />}
    </section>
  );
}

function ToggleAccount({ user, onClose, onDone }: { user: AdminUser; onClose: () => void; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const deactivate = user.is_active;
  return (
    <ConfirmDialog title={deactivate ? 'Désactiver le compte' : 'Réactiver le compte'} busy={busy} onClose={onClose}
      confirmLabel={deactivate ? 'Désactiver' : 'Réactiver'}
      message={<>
        {deactivate
          ? <><strong>{user.full_name}</strong> ne pourra plus se connecter et ses sessions en cours seront fermées. Ses données sont conservées.</>
          : <><strong>{user.full_name}</strong> pourra de nouveau se connecter.</>}
        {error && <span className="error-text"><br />{error}</span>}
      </>}
      onConfirm={async () => {
        setBusy(true);
        try { await api.patch(`/administration/users/${user.id}/`, { is_active: !deactivate }); onDone(); } catch (e) { setError(errorMessage(e)); setBusy(false); }
      }} />
  );
}

/* ------------------------------------------------------------------ Usage de l'IA */
const DAY_OPTIONS = [['7', '7 jours'], ['30', '30 jours'], ['90', '90 jours']] as const;

function DaysPicker({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="segmented" role="group" aria-label="Période">
      {DAY_OPTIONS.map(([v, l]) => <button key={v} type="button" className={value === v ? 'on' : ''} onClick={() => onChange(v)}>{l}</button>)}
    </div>
  );
}

function AIUsageTab() {
  const [days, setDays] = useState('30');
  const { data, error, loading, reload } = useApi<AIUsage>('/administration/ai-usage/', { days });
  if (error && !data) return <div className="card"><ErrorState message={error} onRetry={reload} /></div>;
  if (!data) return <div className="card"><Spinner label="Chargement de l'usage de l'IA…" /></div>;
  const series = data.by_day.map((d) => ({ label: new Date(`${d.date}T00:00:00`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }), ok: d.ok, failed: d.failed }));
  const t = data.tokens;
  return (
    <div className={`stack${loading ? ' is-refreshing' : ''}`}>
      <div className="toolbar" style={{ padding: 0 }}>
        <DaysPicker value={days} onChange={setDays} />
        <span className="muted small">Depuis le {date(data.since)} · aucune question ni réponse n'est affichée ici, seulement des compteurs.</span>
      </div>
      {!data.calls ? (
        <div className="card"><EmptyState icon={<Bot size={24} />} title="Aucun appel à l'IA sur la période">Les compteurs apparaîtront dès les premières questions des exploitants.</EmptyState></div>
      ) : (
        <>
          <div className="tiles tiles-4">
            <StatTile label="Appels" value={num(data.calls)} icon={<Bot size={17} />} foot={<span>{num(data.distinct_users)} utilisateur(s)</span>} />
            <StatTile label="Taux de réussite" value={pct(data.success_pct)} icon={<Check size={17} />} foot={<span>{num(data.failed)} échec(s)</span>} />
            <StatTile label="Temps de réponse moyen" value={data.avg_latency_ms === null ? 'non calculable' : `${num(data.avg_latency_ms / 1000)} s`} icon={<Gauge size={17} />} foot={<span>appels réussis uniquement</span>} />
            <StatTile label="Jetons consommés" value={t.known_for_calls ? num((t.input_tokens || 0) + (t.output_tokens || 0)) : 'non calculable'} icon={<Sigma size={17} />}
              foot={<span>{t.known_for_calls ? `connus pour ${num(t.known_for_calls)} appel(s) sur ${num(data.calls)}` : 'non fournis par les fournisseurs'}</span>} />
          </div>
          <ChartCard title="Appels par jour" subtitle="Réussis et en échec"
            legend={<Legend items={[{ label: 'Réussis', color: 'var(--series-revenue)' }, { label: 'Échecs', color: 'var(--series-loss)', dashed: true }]} />}
            table={<DataTable columns={[{ key: 'd', label: 'Jour' }, { key: 'o', label: 'Réussis', align: 'right' }, { key: 'f', label: 'Échecs', align: 'right' }]}
              rows={data.by_day.map((d) => ({ d: date(d.date), o: num(d.ok), f: num(d.failed) }))} />}>
            <LineChart format={(v) => `${num(v)} appel(s)`} data={series}
              series={[{ key: 'ok', label: 'Réussis', color: 'var(--series-revenue)' }, { key: 'failed', label: 'Échecs', color: 'var(--series-loss)', dashed: true }]} />
          </ChartCard>
          <div className="grid-1-1">
            <section className="card">
              <header className="card-section-head"><div><h2>Par fournisseur et modèle</h2></div></header>
              <DataTable columns={[{ key: 'p', label: 'Fournisseur' }, { key: 'c', label: 'Appels', align: 'right' }, { key: 'f', label: 'Échecs', align: 'right' }, { key: 'l', label: 'Temps moyen', align: 'right' }]}
                rows={data.by_provider.map((p) => ({ p: <><strong>{p.provider}</strong><div className="muted small">{p.model}</div></>, c: num(p.calls), f: `${num(p.failed)} (${pct(p.failure_pct)})`, l: p.avg_latency_ms === null ? 'non calculable' : `${num(p.avg_latency_ms / 1000)} s` }))} />
            </section>
            <section className="card">
              <header className="card-section-head"><div><h2>Comptes les plus actifs</h2><p className="muted small">Nombre d'appels uniquement</p></div></header>
              <RankedBars rows={data.top_users.map((u) => ({ label: u.name || 'Compte supprimé', value: u.calls, note: u.failed ? `${u.failed} échec(s)` : undefined }))} format={(v) => `${num(v)} appel(s)`} />
              <div style={{ height: 16 }} />
            </section>
          </div>
          <div className="grid-1-1">
            <section className="card">
              <header className="card-section-head"><div><h2>Par usage</h2></div></header>
              <div style={{ padding: '0 20px 18px' }}><RankedBars rows={data.by_feature.map((f) => ({ label: f.label, value: f.calls }))} format={(v) => `${num(v)} appel(s)`} /></div>
            </section>
            <section className="card">
              <header className="card-section-head"><div><h2>Causes d'échec</h2></div></header>
              {data.errors.length
                ? <div style={{ padding: '0 20px 18px' }}><RankedBars color="var(--series-loss)" rows={data.errors.map((e) => ({ label: e.kind, value: e.count }))} format={(v) => `${num(v)}`} /></div>
                : <p className="muted small" style={{ padding: '0 20px 20px' }}>Aucun échec sur la période.</p>}
            </section>
          </div>
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ Marchés et prix */
function MarketsTab() {
  const { data, error, reload } = useApi<MarketsOverview>('/administration/markets/');
  if (error && !data) return <div className="card"><ErrorState message={error} onRetry={reload} /></div>;
  if (!data) return <div className="card"><Spinner label="Chargement des marchés…" /></div>;
  if (!data.prices) {
    return <div className="card"><EmptyState icon={<Store size={24} />} title="Aucun prix enregistré">Importez les relevés officiels (PAM / ANSD) pour alimenter les marchés.</EmptyState></div>;
  }
  return (
    <div className="stack">
      <div className="tiles tiles-4">
        <StatTile label="Prix enregistrés" value={num(data.prices)} icon={<Store size={17} />} foot={<span>{num(data.markets_count)} marché(s) · {num(data.products_count)} produit(s)</span>} />
        <StatTile label="Relevés officiels (PAM / ANSD)" value={pct(data.wfp_pct)} icon={<Landmark size={17} />} foot={<span>{num(data.wfp)} prix</span>} />
        <StatTile label="Estimations" value={pct(data.generated_pct)} icon={<ShieldAlert size={17} />} foot={<span>{num(data.generated)} prix générés, affichés « estimation » aux exploitants</span>} />
        <StatTile label="Dernier relevé officiel" value={data.last_wfp_date ? date(data.last_wfp_date) : 'aucun'} icon={<Landmark size={17} />}
          foot={<span>{data.last_price_date ? `dernier prix, toutes sources : ${date(data.last_price_date)}` : '—'}</span>} />
      </div>
      {data.other_sources > 0 && (
        <div className="alert alert-warning"><AlertOctagon size={16} /><span>{num(data.other_sources)} prix ont une source inconnue (ni « wfp » ni « generated »).</span></div>
      )}
      <section className="card">
        <header className="card-section-head"><div><h2>Par marché</h2><p className="muted small">Part des relevés officiels dans les prix de chaque marché</p></div></header>
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Marché</th><th>Région</th><th style={{ textAlign: 'right' }}>Prix</th><th style={{ minWidth: 200 }}>Part officielle</th><th>Dernier relevé officiel</th><th>Dernier prix</th></tr></thead>
            <tbody>
              {data.markets.map((m) => (
                <tr key={m.id}>
                  <td><strong>{m.name}</strong></td>
                  <td>{m.region}</td>
                  <td style={{ textAlign: 'right' }}>{num(m.prices)}</td>
                  <td>
                    {m.wfp_pct === null ? <span className="muted">non calculable</span> : (
                      <div className="share">
                        <div className="ranked-track"><div className="ranked-bar" style={{ width: `${m.wfp_pct}%`, background: 'var(--series-revenue)' }} /></div>
                        <span className="small">{pct(m.wfp_pct)} officiels · {num(m.generated)} estimation(s)</span>
                      </div>
                    )}
                  </td>
                  <td>{m.last_wfp_date ? date(m.last_wfp_date) : <span className="badge badge-warning">aucun</span>}</td>
                  <td>{m.last_price_date ? date(m.last_price_date) : <span className="muted">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

/* ------------------------------------------------------------------ Ravageurs */
function PestsTab() {
  const [days, setDays] = useState('30');
  const { data, error, loading, reload } = useApi<PestsOverview>('/administration/pests/', { days });
  if (error && !data) return <div className="card"><ErrorState message={error} onRetry={reload} /></div>;
  if (!data) return <div className="card"><Spinner label="Chargement des signalements…" /></div>;
  const rule = data.alert_rule;
  return (
    <div className={`stack${loading ? ' is-refreshing' : ''}`}>
      <div className="toolbar" style={{ padding: 0 }}>
        <DaysPicker value={days} onChange={setDays} />
        <span className="muted small">Règle d'alerte : {rule.threshold} signalements du même ravageur au même endroit en {rule.window_days} jours (les exploitants de la zone sont prévenus).</span>
      </div>
      {!data.reports ? (
        <div className="card"><EmptyState icon={<Bug size={24} />} title="Aucun signalement sur la période">Les signalements envoyés depuis l'application mobile apparaîtront ici.</EmptyState></div>
      ) : (
        <>
          <div className="tiles tiles-4">
            <StatTile label="Signalements" value={num(data.reports)} icon={<Bug size={17} />} foot={<span>depuis le {date(data.since)}</span>} />
            <StatTile label="Ravageurs différents" value={num(data.pests)} icon={<Bug size={17} />} />
            <StatTile label="Foyers en alerte" value={num(data.alerts_count)} icon={<AlertOctagon size={17} />} emphasis={data.alerts_count > 0}
              foot={<span>seuil atteint sur les {rule.window_days} derniers jours</span>} />
            <StatTile label="Zones concernées" value={num(new Set(data.groups.map((g) => g.location.toLowerCase())).size)} icon={<MapPin size={17} />} />
          </div>
          <section className="card">
            <header className="card-section-head"><div><h2>Foyers par ravageur et par lieu</h2><p className="muted small">Les foyers en alerte en premier</p></div></header>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Ravageur</th><th>Lieu</th><th style={{ textAlign: 'right' }}>Signalements (période)</th><th style={{ textAlign: 'right' }}>Sur {rule.window_days} jours</th><th>Dernier signalement</th><th>État</th></tr></thead>
                <tbody>
                  {data.groups.map((g) => (
                    <tr key={`${g.pest}|${g.location}`}>
                      <td><strong>{g.pest}</strong></td>
                      <td>{g.location}</td>
                      <td style={{ textAlign: 'right' }}>{num(g.count)}</td>
                      <td style={{ textAlign: 'right' }}>{num(g.count_alert_window)} / {rule.threshold}</td>
                      <td style={{ whiteSpace: 'nowrap' }}>{dateTime(g.last_report)}</td>
                      <td>{g.alert ? <span className="badge badge-danger"><AlertOctagon size={12} /> Alerte</span> : <span className="badge badge-muted">Sous le seuil</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="card">
            <header className="card-section-head"><div><h2>Derniers signalements</h2></div></header>
            <ul className="timeline">
              {data.recent.map((r) => (
                <li key={r.id}>
                  <span className="tl-icon"><Bug size={16} /></span>
                  <span className="tl-text">
                    <strong>{r.pest} · {r.location}</strong>
                    <span className="muted small">{dateTime(r.date)}{r.reporter ? ` · signalé par ${r.reporter}` : ''}{r.description ? ` · ${r.description}` : ''}</span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ Contenus à valider */
const STATUS_TABS = [['pending', 'À valider'], ['approved', 'Approuvées'], ['rejected', 'Rejetées']] as const;

function ProposalsTab({ onChanged }: { onChanged: () => void }) {
  const [status, setStatus] = useState<'pending' | 'approved' | 'rejected'>('pending');
  const { data, error, loading, reload } = useApi<ProposalList>('/administration/proposals/', { status });
  return (
    <div className={`stack${loading ? ' is-refreshing' : ''}`}>
      <div className="toolbar" style={{ padding: 0 }}>
        <div className="segmented" role="group" aria-label="Statut">
          {STATUS_TABS.map(([k, l]) => (
            <button key={k} type="button" className={status === k ? 'on' : ''} onClick={() => setStatus(k)}>
              {l}{data ? ` (${data.counts[k]})` : ''}
            </button>
          ))}
        </div>
        <span className="muted small">Comparez le texte proposé à l'extrait exact de la source avant d'approuver : il sera ajouté à la fiche avec son repère de source.</span>
      </div>
      {error && !data ? <div className="card"><ErrorState message={error} onRetry={reload} /></div>
        : !data ? <div className="card"><Spinner label="Chargement des propositions…" /></div>
          : !data.results.length ? (
            <div className="card"><EmptyState icon={<BookCheck size={24} />} title={status === 'pending' ? 'Rien à valider' : 'Aucune proposition'}>
              {status === 'pending' ? 'Toutes les propositions de contenu ont été traitées.' : 'Aucune proposition dans cet état.'}
            </EmptyState></div>
          ) : data.results.map((p) => <ProposalCard key={p.id} p={p} onDone={() => { reload(); onChanged(); }} />)}
    </div>
  );
}

function ProposalCard({ p, onDone }: { p: Proposal; onDone: () => void }) {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState<'approve' | 'reject' | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function decide(decision: 'approve' | 'reject') {
    setBusy(decision); setError(null);
    try { await api.post(`/administration/proposals/${p.id}/${decision}/`, { note }); onDone(); }
    catch (e) { setError(errorMessage(e)); } finally { setBusy(null); }
  }

  return (
    <article className="card proposal">
      <header>
        <div>
          <h2>{p.guide} · {p.field_label}{p.pest_name ? ` · ${p.pest_name}` : ''}</h2>
          <p className="muted small">Proposée le {dateTime(p.created_at)} ({p.submitted_via})</p>
        </div>
        {p.status === 'pending' ? <span className="badge badge-warning">À valider</span>
          : p.status === 'approved' ? <span className="badge badge-green">Approuvée</span> : <span className="badge badge-muted">Rejetée</span>}
      </header>
      <div className="proposal-compare">
        <div><span className="label">Texte proposé pour la fiche</span><p>{p.proposed_text}</p></div>
        <div><span className="label">Extrait exact de la source</span><blockquote>{p.quote}</blockquote></div>
      </div>
      <p className="small proposal-source">
        {p.source.trusted ? <span className="badge badge-green"><ShieldCheck size={12} /> Source de confiance</span>
          : <span className="badge badge-danger"><ShieldAlert size={12} /> Source non reconnue</span>}
        <span>{p.source.title} — {p.source.publisher}{p.source.year ? ` (${p.source.year})` : ''}</span>
        <a href={p.source.url} target="_blank" rel="noopener noreferrer">Ouvrir la source <ExternalLink size={13} /></a>
      </p>
      {p.status === 'pending' ? (
        <>
          {!p.source.trusted && <div className="alert alert-danger"><ShieldAlert size={16} /><span>Cette source n'est pas dans la liste des sites de confiance : elle ne peut pas être approuvée.</span></div>}
          {error && <div className="alert alert-danger"><AlertOctagon size={16} /><span>{error}</span></div>}
          <div className="proposal-actions">
            <input className="input" value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} placeholder="Note de relecture (facultative)" aria-label="Note de relecture" />
            <button className="btn btn-secondary" onClick={() => decide('reject')} disabled={busy !== null}><X size={16} /> {busy === 'reject' ? 'Rejet…' : 'Rejeter'}</button>
            <button className="btn btn-primary" onClick={() => decide('approve')} disabled={busy !== null || !p.source.trusted}><Check size={16} /> {busy === 'approve' ? 'Ajout…' : 'Approuver et ajouter à la fiche'}</button>
          </div>
        </>
      ) : (
        <p className="muted small">{p.status === 'approved' ? 'Approuvée' : 'Rejetée'} par {p.reviewed_by || 'compte supprimé'} le {dateTime(p.reviewed_at)}{p.review_note ? ` — « ${p.review_note} »` : ''}</p>
      )}
    </article>
  );
}
