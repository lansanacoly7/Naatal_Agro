import { useState } from 'react';
import { AlertOctagon, Bell, MinusCircle, Package, Pencil, Plus, ShoppingCart, Trash2, Truck, Wallet } from 'lucide-react';
import { api } from '../core/api';
import { useApi } from '../core/useApi';
import { usePeriod } from '../core/period';
import { date, fcfa, num } from '../core/format';
import FilterBar from '../components/FilterBar';
import { StatTile } from '../components/dashboard';
import { Pager, SearchBox, useList } from '../components/paging';
import { DeleteDialog, QuickForm, decimal, today } from '../components/forms';
import { ErrorState, Spinner } from '../components/ui';

interface Item { id: string; name: string; quantity: number; unit: string; min_quantity: number | null; alert: boolean }
interface Supplier { id: string; name: string; phone: string; products: string; total_purchases: number }
interface Purchase { id: string; supplier_name: string | null; item_name: string; quantity: number; unit: string; amount: string; category_label: string; date: string }

type Dialog =
  | { kind: 'purchase'; item?: Item }
  | { kind: 'use' | 'min'; item: Item }
  | { kind: 'supplier'; supplier?: Supplier }
  | { kind: 'delete'; title: string; url: string; text: string }
  | null;

export default function StockPage() {
  const { period } = usePeriod();
  const stock = useApi<Item[]>('/enterprise/stock/');
  const suppliers = useApi<Supplier[]>('/enterprise/suppliers/');
  const purchases = useApi<Purchase[]>('/enterprise/purchases/', { start: period.start, end: period.end });
  const [dialog, setDialog] = useState<Dialog>(null);

  const items = [...(stock.data || [])].sort((a, b) => Number(b.alert) - Number(a.alert) || a.name.localeCompare(b.name));
  const itemList = useList(items, (i) => i.name, 12);
  const purchaseList = useList(purchases.data || [], (p) => `${p.item_name} ${p.supplier_name || ''} ${p.category_label}`, 10);
  const close = () => setDialog(null);
  const done = () => { close(); stock.reload(); suppliers.reload(); purchases.reload(); };
  const error = stock.error || suppliers.error || purchases.error;
  const loading = !stock.data || !suppliers.data || !purchases.data;
  const alerts = items.filter((i) => i.alert);
  const spent = (purchases.data || []).reduce((s, p) => s + Number(p.amount), 0);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Stocks et achats</h1>
          <p>Ce qu'il vous reste, ce qu'il faut racheter, et chez qui.</p>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button className="btn btn-secondary" onClick={() => setDialog({ kind: 'supplier' })}><Truck size={17} /> Ajouter un fournisseur</button>
          <button className="btn btn-primary" onClick={() => setDialog({ kind: 'purchase' })}><Plus size={17} /> Enregistrer un achat</button>
        </div>
      </div>
      <FilterBar />

      {loading ? (
        <div className="card">{error ? <ErrorState message={error} onRetry={done} /> : <Spinner label="Chargement du stock…" />}</div>
      ) : (
        <div className="dash">
          <div className="tiles tiles-4">
            <StatTile label="Articles en stock" value={num(items.length)} icon={<Package size={17} />} foot={<span>intrants et produits</span>} />
            <StatTile label="À racheter" value={num(alerts.length)} icon={<AlertOctagon size={17} />} emphasis
              foot={<span>{alerts.length ? alerts.slice(0, 3).map((a) => a.name).join(', ') : 'rien ne manque'}</span>} />
            <StatTile label="Achats de la période" value={fcfa(spent)} icon={<Wallet size={17} />} foot={<span>{purchases.data!.length} achat(s)</span>} />
            <StatTile label="Fournisseurs" value={num(suppliers.data!.length)} icon={<Truck size={17} />} foot={<span>enregistrés</span>} />
          </div>

          <section className="card">
            <header className="card-section-head">
              <div><h2>Stock</h2><p className="muted small">La cloche fixe la quantité en dessous de laquelle vous êtes alerté.</p></div>
              <SearchBox list={itemList} label="Chercher un article…" />
            </header>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Article</th><th style={{ textAlign: 'right' }}>Quantité</th><th style={{ textAlign: 'right' }}>Seuil d'alerte</th><th>État</th><th><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>
                  {itemList.rows.map((i) => (
                    <tr key={i.id}>
                      <td><strong>{i.name}</strong></td>
                      <td style={{ textAlign: 'right' }}>{num(i.quantity)} {i.unit}</td>
                      <td style={{ textAlign: 'right' }}>{i.min_quantity === null ? <span className="muted">—</span> : `${num(i.min_quantity)} ${i.unit}`}</td>
                      <td><span className={`badge ${i.alert ? 'badge-danger' : 'badge-green'}`}>{i.alert ? 'À racheter' : 'Suffisant'}</span></td>
                      <td className="actions">
                        <div className="row-actions">
                          <button className="icon-btn" title="Acheter" aria-label={`Acheter ${i.name}`} onClick={() => setDialog({ kind: 'purchase', item: i })}><ShoppingCart size={16} /></button>
                          <button className="icon-btn" title="Sortir du stock" aria-label={`Utiliser ${i.name}`} onClick={() => setDialog({ kind: 'use', item: i })}><MinusCircle size={16} /></button>
                          <button className="icon-btn" title="Seuil d'alerte" aria-label={`Seuil de ${i.name}`} onClick={() => setDialog({ kind: 'min', item: i })}><Bell size={16} /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager list={itemList} />
          </section>

          <section className="card">
            <header className="card-section-head">
              <div><h2>Achats de la période</h2><p className="muted small">Chaque achat entre dans le stock et s'ajoute aux dépenses.</p></div>
              <SearchBox list={purchaseList} label="Chercher un achat, un fournisseur…" />
            </header>
            {purchaseList.rows.length ? (
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Date</th><th>Article</th><th>Fournisseur</th><th style={{ textAlign: 'right' }}>Montant</th><th><span className="sr-only">Actions</span></th></tr></thead>
                  <tbody>
                    {purchaseList.rows.map((p) => (
                      <tr key={p.id}>
                        <td>{date(p.date)}</td>
                        <td><strong>{p.item_name}</strong><div className="muted small">{num(p.quantity)} {p.unit} · {p.category_label}</div></td>
                        <td>{p.supplier_name || <span className="muted">—</span>}</td>
                        <td style={{ textAlign: 'right' }}>{fcfa(Number(p.amount))}</td>
                        <td className="actions">
                          <button className="icon-btn" title="Supprimer" aria-label={`Supprimer l'achat de ${p.item_name}`}
                            onClick={() => setDialog({ kind: 'delete', title: "Supprimer l'achat", url: `/enterprise/purchases/${p.id}/`, text: `L'achat de ${p.item_name} sera supprimé, avec sa dépense, et la quantité sortira du stock.` })}><Trash2 size={16} /></button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p className="muted" style={{ padding: 20 }}>Aucun achat sur la période.</p>}
            <Pager list={purchaseList} />
          </section>

          <section className="card">
            <header className="card-section-head"><div><h2>Fournisseurs</h2></div></header>
            {suppliers.data!.length ? (
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Nom</th><th>Vend</th><th>Téléphone</th><th style={{ textAlign: 'right' }}>Total acheté</th><th><span className="sr-only">Actions</span></th></tr></thead>
                  <tbody>
                    {suppliers.data!.map((s) => (
                      <tr key={s.id}>
                        <td><strong>{s.name}</strong></td>
                        <td>{s.products}</td>
                        <td>{s.phone ? <a href={`tel:${s.phone.replace(/\s/g, '')}`}>{s.phone}</a> : <span className="muted">—</span>}</td>
                        <td style={{ textAlign: 'right' }}>{fcfa(s.total_purchases)}</td>
                        <td className="actions">
                          <div className="row-actions">
                            <button className="icon-btn" title="Modifier" aria-label={`Modifier ${s.name}`} onClick={() => setDialog({ kind: 'supplier', supplier: s })}><Pencil size={16} /></button>
                            <button className="icon-btn" title="Supprimer" aria-label={`Supprimer ${s.name}`}
                              onClick={() => setDialog({ kind: 'delete', title: 'Supprimer le fournisseur', url: `/enterprise/suppliers/${s.id}/`, text: `${s.name} sera retiré. Les achats restent enregistrés.` })}><Trash2 size={16} /></button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p className="muted" style={{ padding: 20 }}>Aucun fournisseur enregistré.</p>}
          </section>
        </div>
      )}

      {dialog?.kind === 'purchase' && (
        <QuickForm title="Enregistrer un achat" onClose={close}
          fields={[
            { name: 'item_name', label: 'Article', value: dialog.item?.name, suggestions: items.map((i) => i.name) },
            { name: 'quantity', label: 'Quantité', type: 'number' },
            { name: 'unit', label: 'Unité', value: dialog.item?.unit, hint: 'kg, sacs, litres… (seulement pour un nouvel article)' },
            { name: 'amount', label: 'Montant payé (FCFA)', type: 'number' },
            { name: 'supplier', label: 'Fournisseur', type: 'select', options: [['', 'Non précisé'], ...(suppliers.data || []).map((s) => [s.id, s.name] as [string, string])] },
            { name: 'date', label: 'Date', type: 'date', value: today() },
          ]}
          onSubmit={async (v) => {
            await api.post('/enterprise/purchases/', { ...v, quantity: decimal(v.quantity), amount: decimal(v.amount), supplier: v.supplier || null });
            done();
          }} />
      )}
      {dialog?.kind === 'use' && (
        <QuickForm title={`Sortir du stock : ${dialog.item.name}`} onClose={close}
          fields={[{ name: 'use', label: `Quantité utilisée (${dialog.item.unit})`, type: 'number', hint: `Il reste ${num(dialog.item.quantity)} ${dialog.item.unit}` }]}
          onSubmit={async (v) => { await api.patch(`/enterprise/stock/${dialog.item.id}/`, { use: decimal(v.use) }); done(); }} />
      )}
      {dialog?.kind === 'min' && (
        <QuickForm title={`Alerte : ${dialog.item.name}`} onClose={close}
          fields={[{ name: 'min', label: `M'alerter sous (${dialog.item.unit})`, type: 'number', value: dialog.item.min_quantity?.toString(), hint: 'Laissez vide pour retirer le seuil' }]}
          onSubmit={async (v) => { await api.patch(`/enterprise/stock/${dialog.item.id}/`, { min_quantity: decimal(v.min) }); done(); }} />
      )}
      {dialog?.kind === 'supplier' && (
        <QuickForm title={dialog.supplier ? 'Modifier le fournisseur' : 'Nouveau fournisseur'} onClose={close}
          fields={[
            { name: 'name', label: 'Nom', value: dialog.supplier?.name },
            { name: 'phone', label: 'Téléphone', value: dialog.supplier?.phone },
            { name: 'products', label: 'Ce qu’il vend', value: dialog.supplier?.products },
          ]}
          onSubmit={async (v) => {
            if (dialog.supplier) await api.patch(`/enterprise/suppliers/${dialog.supplier.id}/`, v);
            else await api.post('/enterprise/suppliers/', v);
            done();
          }} />
      )}
      {dialog?.kind === 'delete' && <DeleteDialog title={dialog.title} url={dialog.url} onClose={close} onDone={done}>{dialog.text}</DeleteDialog>}
    </>
  );
}
