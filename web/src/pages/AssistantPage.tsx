import { FormEvent, Fragment, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, FileUp, Plus, Send, Trash2, X } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import { usePeriod } from '../core/period';
import { ChartCard, Legend, LineChart, RankedBars } from '../components/charts';
import './assistant.css';

interface Action { id: string; title: string; details: { label: string; value: string }[]; status: 'pending' | 'done' | 'cancelled'; result: string }
interface Source { number: number; title: string; publisher: string; url: string }
interface Chart {
  id: string; type: 'bars' | 'lines'; title: string; unit: string;
  rows?: { label: string; value: number }[];
  data?: ({ label: string } & Record<string, number | string>)[];
  series?: { key: string; name: string }[];
}
interface Message {
  id: string; role: 'user' | 'assistant'; content: string; sources: Source[]; charts: Chart[];
  links: { to: string; label: string }[]; actions: Action[];
}
interface Conversation { id: string; title: string }
interface Doc { id: string; title: string; kind_label: string }

const SUGGESTIONS = [
  'Quelles sont mes 5 parcelles les plus rentables ?',
  'Compare mes dépenses avec l’année dernière',
  'Qu’est-ce qui demande mon attention cette semaine ?',
  'J’ai dépensé 450 000 FCFA de gasoil hier',
  'Quel engrais mettre sur l’oignon ?',
];
const KINDS = [['facture', 'Facture'], ['contrat', 'Contrat'], ['analyse_sol', 'Analyse de sol'], ['rapport', 'Rapport'], ['autre', 'Autre']];

/** Texte de l'assistant : paragraphes, listes « - » et **gras**, sans interpréter de HTML. */
function RichText({ text }: { text: string }) {
  return (
    <>
      {text.split('\n').map((line, i) => {
        const item = /^\s*[-•]\s+/.test(line);
        const parts = line.replace(/^\s*[-•]\s+/, '').split(/\*\*(.+?)\*\*/g);
        const content = parts.map((p, j) => (j % 2 ? <strong key={j}>{p}</strong> : <Fragment key={j}>{p}</Fragment>));
        if (!line.trim()) return null;
        return <p key={i} className={item ? 'chat-item' : undefined}>{content}</p>;
      })}
    </>
  );
}

function ChatChart({ chart }: { chart: Chart }) {
  const format = (v: number) => `${Math.round(v).toLocaleString('fr-FR')} ${chart.unit}`;
  if (chart.type === 'bars') {
    return <ChartCard title={chart.title}><RankedBars rows={chart.rows || []} format={format} /></ChartCard>;
  }
  const colors = ['var(--series-revenue)', 'var(--series-loss)'];
  const series = (chart.series || []).map((s, i) => ({ key: s.key, label: s.name, name: s.name, color: colors[i % 2] }));
  return (
    <ChartCard title={chart.title} legend={<Legend items={series} />}>
      <LineChart data={chart.data || []} series={series} format={(v) => Math.round(v).toLocaleString('fr-FR')} />
    </ChartCard>
  );
}

export default function AssistantPage() {
  const { period } = usePeriod();
  const conversations = useApi<Conversation[]>('/enterprise/assistant/conversations/', {});
  const documents = useApi<Doc[]>('/enterprise/assistant/documents/', {});
  const [current, setCurrent] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState('');
  const [pending, setPending] = useState('');
  const [error, setError] = useState('');
  const [kind, setKind] = useState('facture');
  const [uploading, setUploading] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [messages, pending]);

  async function open(id: string) {
    setError('');
    try {
      const { data } = await api.get(`/enterprise/assistant/conversations/${id}/`);
      setCurrent(id);
      setMessages(data.messages);
    } catch (e) { setError(errorMessage(e)); }
  }

  async function ask(text: string) {
    const q = text.trim();
    if (!q || pending) return;
    setPending(q); setQuestion(''); setError('');
    try {
      const { data } = await api.post('/enterprise/assistant/ask/', {
        question: q, conversation: current, start: period.start, end: period.end,
      });
      setCurrent(data.conversation.id);
      setMessages((m) => [...m, ...data.messages]);
      conversations.reload();
    } catch (e) {
      setError(errorMessage(e)); setQuestion(q);
    } finally { setPending(''); }
  }

  async function decide(action: Action, decision: 'confirm' | 'cancel') {
    setError('');
    try {
      const { data } = await api.post(`/enterprise/assistant/actions/${action.id}/${decision}/`);
      setMessages((all) => all.map((m) => ({ ...m, actions: m.actions.map((a) => (a.id === action.id ? data : a)) })));
    } catch (e) { setError(errorMessage(e)); }
  }

  async function remove(id: string) {
    if (!window.confirm('Supprimer cette conversation ?')) return;
    try {
      await api.delete(`/enterprise/assistant/conversations/${id}/`);
      if (id === current) { setCurrent(null); setMessages([]); }
      conversations.reload();
    } catch (e) { setError(errorMessage(e)); }
  }

  async function upload(file: File) {
    const form = new FormData();
    form.append('file', file);
    form.append('kind', kind);
    setUploading(true); setError('');
    try {
      await api.post('/enterprise/assistant/documents/', form, { headers: { 'Content-Type': 'multipart/form-data' } });
      documents.reload();
    } catch (e) { setError(errorMessage(e)); } finally { setUploading(false); }
  }

  async function removeDoc(doc: Doc) {
    if (!window.confirm(`Supprimer le document « ${doc.title} » ?`)) return;
    try { await api.delete(`/enterprise/assistant/documents/${doc.id}/`); documents.reload(); } catch (e) { setError(errorMessage(e)); }
  }

  function submit(e: FormEvent) { e.preventDefault(); ask(question); }

  return (
    <div className="chat-layout">
      <section className="card chat-main">
        <div className="chat-thread" aria-live="polite">
          {!messages.length && !pending && (
            <div className="chat-empty">
              <h2>Que voulez-vous savoir ou faire ?</h2>
              <p className="muted">Je réponds sur vos chiffres, je cherche dans vos documents et je prépare vos saisies. Rien n’est enregistré sans votre accord.</p>
              <div className="chat-suggestions">
                {SUGGESTIONS.map((s) => <button key={s} className="btn btn-ghost" onClick={() => ask(s)}>{s}</button>)}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <div key={m.id} className={`chat-msg chat-${m.role}`}>
              <div className="chat-bubble"><RichText text={m.content} /></div>
              {m.charts.map((c) => <ChatChart key={c.id} chart={c} />)}
              {m.actions.map((a) => (
                <div key={a.id} className={`chat-action chat-action-${a.status}`}>
                  <strong>{a.title}</strong>
                  <dl>{a.details.map((d) => <Fragment key={d.label}><dt>{d.label}</dt><dd>{d.value}</dd></Fragment>)}</dl>
                  {a.status === 'pending' ? (
                    <div className="chat-buttons">
                      <button className="btn btn-primary" onClick={() => decide(a, 'confirm')}><Check size={16} /> Confirmer</button>
                      <button className="btn btn-ghost" onClick={() => decide(a, 'cancel')}><X size={16} /> Annuler</button>
                    </div>
                  ) : <p className="muted">{a.status === 'done' ? `✅ ${a.result}` : 'Annulée'}</p>}
                </div>
              ))}
              {!!m.sources.length && (
                <ul className="chat-sources small muted">
                  {m.sources.map((s) => (
                    <li key={s.number}>[{s.number}] {s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a> : s.title}{s.publisher && ` · ${s.publisher}`}</li>
                  ))}
                </ul>
              )}
              {!!m.links.length && <div className="chat-buttons">{m.links.map((l) => <Link key={l.to} className="btn btn-ghost btn-sm" to={l.to}>Voir : {l.label}</Link>)}</div>}
            </div>
          ))}
          {pending && (
            <>
              <div className="chat-msg chat-user"><div className="chat-bubble">{pending}</div></div>
              <p className="muted">Je cherche…</p>
            </>
          )}
          <div ref={end} />
        </div>
        {error && <p className="chat-error" role="alert">{error}</p>}
        <form className="chat-form" onSubmit={submit}>
          <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Écrivez votre question ou votre demande…" maxLength={2000} aria-label="Votre question" />
          <button className="btn btn-primary" disabled={!question.trim() || !!pending}><Send size={16} /> Envoyer</button>
        </form>
      </section>

      <aside className="chat-side">
        <section className="card chat-panel">
          <button className="btn btn-primary" onClick={() => { setCurrent(null); setMessages([]); setError(''); }}><Plus size={16} /> Nouvelle conversation</button>
          <ul className="chat-list">
            {(conversations.data || []).map((c) => (
              <li key={c.id} className={c.id === current ? 'active' : undefined}>
                <button onClick={() => open(c.id)}>{c.title}</button>
                <button onClick={() => remove(c.id)} aria-label="Supprimer la conversation"><Trash2 size={14} /></button>
              </li>
            ))}
          </ul>
        </section>
        <section className="card chat-panel">
          <h2>Mes documents</h2>
          <p className="muted small">Factures, contrats, analyses : PDF, Word, texte ou photo. L’assistant les lira pour vous répondre.</p>
          <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Type de document">
            {KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <label className="btn btn-ghost">
            <FileUp size={16} /> {uploading ? 'Lecture…' : 'Importer un document'}
            <input type="file" hidden disabled={uploading} accept=".pdf,.docx,.txt,.md,.csv,.jpg,.jpeg,.png,.webp"
              onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) upload(f); }} />
          </label>
          <ul className="chat-list">
            {(documents.data || []).map((d) => (
              <li key={d.id}>
                <span>{d.title} <em className="muted small">{d.kind_label}</em></span>
                <button onClick={() => removeDoc(d)} aria-label="Supprimer le document"><Trash2 size={14} /></button>
              </li>
            ))}
          </ul>
        </section>
      </aside>
    </div>
  );
}
