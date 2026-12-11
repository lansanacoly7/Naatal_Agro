import { useState } from 'react';
import { AlertOctagon, CheckCircle2, Plus, Printer, Receipt, Trash2, Wallet } from 'lucide-react';
import { api, errorMessage } from '../core/api';
import { useApi } from '../core/useApi';
import { useAuth } from '../core/auth';
import { date, fcfa, num } from '../core/format';
import { StatTile } from '../components/dashboard';
import { Pager, SearchBox, useList } from '../components/paging';
import { DeleteDialog, QuickForm, decimal, today } from '../components/forms';
import { ErrorState, Spinner } from '../components/ui';

interface Invoice {
  id: string; number: string; client_name: string; client_phone: string; label: string;
  quantity: string; unit_price: string; total: string; date: string; due_date: string; paid_date: string | null;
}

/** Ouvre la facture dans une fenêtre imprimable (« Enregistrer en PDF » depuis l'impression). */
function printInvoice(i: Invoice, farmName: string) {
  const w = window.open('', '_blank', 'width=800,height=900');
  if (!w) return;
  const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c] as string));
  w.document.write(`<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Facture ${esc(i.number)}</title>
<style>body{font-family:Arial,sans-serif;margin:48px;color:#111}h1{margin:0 0 4px}table{width:100%;border-collapse:collapse;margin:32px 0}
td,th{border-bottom:1px solid #ccc;padding:10px;text-align:left}.r{text-align:right}.tot{font-size:20px;font-weight:bold}.muted{color:#555}</style></head><body>
<h1>Facture ${esc(i.number)}</h1><p class="muted">${esc(farmName)}</p>
<p><strong>Client :</strong> ${esc(i.client_name)}${i.client_phone ? ` — ${esc(i.client_phone)}` : ''}<br>
<strong>Date :</strong> ${date(i.date)} &nbsp; <strong>Échéance :</strong> ${date(i.due_date)}</p>
<table><tr><th>Désignation</th><th class="r">Quantité</th><th class="r">Prix unitaire</th><th class="r">Total</th></tr>
<tr><td>${esc(i.label)}</td><td class="r">${num(Number(i.quantity))}</td><td class="r">${fcfa(Number(i.unit_price))}</td><td class="r">${fcfa(Number(i.total))}</td></tr></table>
<p class="r tot">Total à payer : ${fcfa(Number(i.total))}</p>
${i.paid_date ? `<p><strong>Payée le ${date(i.paid_date)}</strong></p>` : ''}
<script>window.onload=()=>window.print()</script></body></html>`);
  w.document.close();
}

export default function InvoicesPage() {
  const { farm } = useAuth();
  const invoices = useApi<Invoice[]>('/enterprise/invoices/');
  const [creating, setCreating] = useState(false);
  const [deleting, setDeleting] = useState<Invoice | null>(null);
  const [error, setError] = useState('');
  const now = today();
  const all = invoices.data || [];
  const list = useList(all, (i) => `${i.number} ${i.client_name} ${i.label}`, 15);
  const unpaid = all.filter((i) => !i.paid_date);
  const late = unpaid.filter((i) => i.due_date < now);
  const done = () => { setCreating(false); setDeleting(null); invoices.reload(); };

  async function pay(i: Invoice) {
    setError('');
    try { await api.post(`/enterprise/invoices/${i.id}/pay/`); invoices.reload(); } catch (e) { setError(errorMessage(e)); }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Factures clients</h1><p>Facturez vos clients et suivez ce qui reste à encaisser. Une facture payée devient un revenu.</p></div>
        <button className="btn btn-primary" onClick={() => setCreating(true)}><Plus size={17} /> Nouvelle facture</button>
      </div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      {!invoices.data ? (
        <div className="card">{invoices.error ? <ErrorState message={invoices.error} onRetry={invoices.reload} /> : <Spinner />}</div>
      ) : (
        <div className="dash">
          <div className="tiles tiles-4">
            <StatTile label="Factures" value={num(all.length)} icon={<Receipt size={17} />} foot={<span>au total</span>} />
            <StatTile label="À encaisser" value={fcfa(unpaid.reduce((s, i) => s + Number(i.total), 0))} icon={<Wallet size={17} />} emphasis foot={<span>{unpaid.length} facture(s) impayée(s)</span>} />
            <StatTile label="En retard" value={num(late.length)} icon={<AlertOctagon size={17} />} foot={<span>{fcfa(late.reduce((s, i) => s + Number(i.total), 0))}</span>} />
            <StatTile label="Encaissé" value={fcfa(all.filter((i) => i.paid_date).reduce((s, i) => s + Number(i.total), 0))} icon={<CheckCircle2 size={17} />} foot={<span>factures payées</span>} />
          </div>
          <section className="card">
            <header className="card-section-head"><div><h2>Factures</h2></div><SearchBox list={list} label="Chercher un client, un numéro…" /></header>
            {list.rows.length ? (
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>N°</th><th>Client</th><th>Date</th><th style={{ textAlign: 'right' }}>Montant</th><th>État</th><th><span className="sr-only">Actions</span></th></tr></thead>
                  <tbody>
                    {list.rows.map((i) => (
                      <tr key={i.id}>
                        <td><strong>{i.number}</strong></td>
                        <td><strong>{i.client_name}</strong><div className="muted small">{i.label}</div></td>
                        <td>{date(i.date)}</td>
                        <td style={{ textAlign: 'right' }}>{fcfa(Number(i.total))}</td>
                        <td>
                          {i.paid_date ? <span className="badge badge-green">Payée le {date(i.paid_date)}</span>
                            : i.due_date < now ? <span className="badge badge-danger">En retard ({date(i.due_date)})</span>
                              : <span className="badge badge-warning">À payer avant le {date(i.due_date)}</span>}
                        </td>
                        <td className="actions">
                          <div className="row-actions">
                            {!i.paid_date && <button className="icon-btn" title="Marquer payée" aria-label={`Facture ${i.number} payée`} onClick={() => pay(i)}><CheckCircle2 size={16} /></button>}
                            <button className="icon-btn" title="Imprimer / PDF" aria-label={`Imprimer ${i.number}`} onClick={() => printInvoice(i, farm?.name || '')}><Printer size={16} /></button>
                            <button className="icon-btn" title="Supprimer" aria-label={`Supprimer ${i.number}`} onClick={() => setDeleting(i)}><Trash2 size={16} /></button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p className="muted" style={{ padding: 20 }}>Aucune facture.</p>}
            <Pager list={list} />
          </section>
        </div>
      )}
      {creating && (
        <QuickForm title="Nouvelle facture" onClose={() => setCreating(false)}
          fields={[
            { name: 'client_name', label: 'Client' },
            { name: 'client_phone', label: 'Téléphone du client', hint: 'Facultatif' },
            { name: 'label', label: 'Désignation', hint: 'Ex. : Oignons violet de Galmi (kg)' },
            { name: 'quantity', label: 'Quantité', type: 'number' },
            { name: 'unit_price', label: 'Prix unitaire (FCFA)', type: 'number' },
            { name: 'date', label: 'Date', type: 'date', value: now },
            { name: 'due_date', label: 'À payer avant le', type: 'date', hint: 'Vide : 30 jours après la date' },
          ]}
          onSubmit={async (v) => {
            await api.post('/enterprise/invoices/', { ...v, quantity: decimal(v.quantity), unit_price: decimal(v.unit_price), due_date: v.due_date || undefined });
            done();
          }} />
      )}
      {deleting && <DeleteDialog title="Supprimer la facture" url={`/enterprise/invoices/${deleting.id}/`} onClose={() => setDeleting(null)} onDone={done}>
        La facture {deleting.number} sera supprimée{deleting.paid_date ? ', ainsi que le revenu enregistré à son paiement' : ''}.
      </DeleteDialog>}
    </>
  );
}
