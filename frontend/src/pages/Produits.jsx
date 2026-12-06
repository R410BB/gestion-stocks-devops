import { useResource } from '../services/useResource'
import { useState } from 'react'
import { api, json, params, downloadCsv } from '../services/api'
import { Loading, Alert, Empty, Modal, Pagination, Badge, Field, Icon } from '../components/ui'
import { monnaie, nombre } from '../format'
import GestionStock from '../GestionStock'
import Categories from '../components/Categories'

function ProduitForm({ product, categories, onClose, onChange }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [errors, setErrors] = useState({})
  const [quantity, setQuantity] = useState(String(product?.quantite ?? 0))
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError(''); setErrors({})
    const f = Object.fromEntries(new FormData(e.currentTarget))
    const body = { ...f, prix: Number(f.prix), quantite: Number(f.quantite), seuilAlerte: Number(f.seuilAlerte), categorieId: f.categorieId ? Number(f.categorieId) : null, version: product?.version ?? null }
    try {
      await api('/api/produits' + (product ? '/' + product.id : ''), json(product ? 'PUT' : 'POST', body))
      onChange(product ? 'Produit modifié et stock synchronisé.' : 'Produit ajouté au catalogue.'); onClose()
    } catch (err) { setError(err.message); setErrors(err.champs || {}) } finally { setBusy(false) }
  }
  return <Modal title={product ? 'Modifier le produit' : 'Ajouter un produit'} onClose={onClose} busy={busy}>
    <form className="modal-body" onSubmit={submit}><fieldset disabled={busy}><div className="form-grid">
      <Field label="Nom du produit" name="nom" required maxLength={255} defaultValue={product?.nom || ''} error={errors.nom} autoFocus />
      <Field label="Référence unique" name="reference" required maxLength={255} defaultValue={product?.reference || ''} error={errors.reference} />
      <label className="field span-2"><span>Description</span><textarea name="description" rows={3} maxLength={1000} defaultValue={product?.description || ''} /></label>
      <label className="field"><span>Catégorie</span><select name="categorieId" defaultValue={product?.categorieId || ''}><option value="">Sans catégorie</option>{categories.map(c => <option key={c.id} value={c.id}>{c.nom}</option>)}</select></label>
      <Field label="Prix unitaire (MAD)" name="prix" type="number" min="0" max="9999999999.99" step="0.01" required defaultValue={product?.prix ?? ''} error={errors.prix} />
      <Field label={product ? 'Quantité après ajustement' : 'Quantité initiale'} name="quantite" type="number" min="0" max="2147483647" step="1" required value={quantity} onChange={e => setQuantity(e.target.value)} error={errors.quantite} />
      <Field label="Seuil d’alerte" name="seuilAlerte" type="number" min="0" max="2147483647" step="1" required defaultValue={product?.seuilAlerte ?? 0} error={errors.seuilAlerte} />
      {product && Number(quantity) !== product.quantite && <div className="span-2"><Field label="Motif de l’ajustement" name="motif" required maxLength={500} placeholder="Ex. inventaire physique" /><p className="footnote">Cette correction sera enregistrée dans l’historique.</p></div>}
    </div><Alert>{error}</Alert><div className="modal-actions"><button className="button secondary" type="button" onClick={onClose}>Annuler</button><button className="button primary" type="submit">{busy ? 'Enregistrement…' : 'Enregistrer le produit'}</button></div></fieldset></form>
  </Modal>
}
export default function Produits({ user, revision, onChange }) {
  const [filters, setFilters] = useState({ q: '', categorie: '', statut: '', sort: 'nom', direction: 'asc', archives: false, page: 0 })
  const [modal, setModal] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { data, loading, error: loadError } = useResource('/api/produits/page?' + params(filters), revision)
  const { data: categories, error: categoryError } = useResource('/api/categories', revision)
  const write = user.role !== 'LECTEUR'
  function changed(message) { setFilters(s => ({ ...s, page: 0 })); onChange(message) }
  function filter(name, value) { setFilters(s => ({ ...s, [name]: value, page: 0 })) }
  async function archive() {
    setBusy(true); setError('')
    try { await api('/api/produits/' + modal.product.id, { method: 'DELETE' }); setModal(null); changed('Produit archivé. Son historique est conservé.') }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <>
    <div className="page-actions"><div className="action-group">{write && <button className="button secondary" onClick={() => setModal({ type: 'categories' })}>Catégories</button>}<label className="checkbox"><input type="checkbox" checked={filters.archives} onChange={e => filter('archives', e.target.checked)} />Voir les archives</label></div>
      <div className="action-group"><button className="button secondary" onClick={async () => { try { setError(''); await downloadCsv('/api/produits/export?' + params(filters), 'produits.csv') } catch (e) { setError(e.message) } }}><Icon name="download" size={17} />Exporter CSV</button>
        {write && <button className="button primary" onClick={() => setModal({ type: 'form' })}><Icon name="plus" size={18} />Ajouter un produit</button>}</div></div>
    <Alert>{error || categoryError}</Alert>
    <section className="card"><div className="filters">
      <label className="search-field"><Icon name="search" size={19} /><input aria-label="Rechercher un produit" type="search" placeholder="Rechercher un nom ou une référence…" value={filters.q} onChange={e => filter('q', e.target.value)} maxLength={255} /></label>
      <select aria-label="Filtrer par catégorie" value={filters.categorie} onChange={e => filter('categorie', e.target.value)}><option value="">Toutes les catégories</option>{(categories || []).map(c => <option key={c.id} value={c.id}>{c.nom}</option>)}</select>
      <select aria-label="Filtrer par statut" value={filters.statut} onChange={e => filter('statut', e.target.value)}><option value="">Tous les statuts</option><option value="DISPONIBLE">Disponible</option><option value="FAIBLE">Stock faible</option><option value="RUPTURE">Rupture</option></select>
      <select aria-label="Trier les produits" value={filters.sort + ':' + filters.direction} onChange={e => { const [sort, direction] = e.target.value.split(':'); setFilters(s => ({ ...s, sort, direction, page: 0 })) }}><option value="nom:asc">Nom A → Z</option><option value="nom:desc">Nom Z → A</option><option value="reference:asc">Référence A → Z</option><option value="quantite:asc">Stock croissant</option><option value="quantite:desc">Stock décroissant</option><option value="prix:asc">Prix croissant</option><option value="prix:desc">Prix décroissant</option></select>
    </div><Alert>{loadError}</Alert>
      {loading ? <Loading /> : !loadError && (!data?.content.length ? <Empty /> : <><div className="table-scroll"><table><caption className="sr-only">Catalogue des produits</caption><thead><tr><th>Produit</th><th>Catégorie</th><th>Prix unitaire</th><th>Stock / seuil</th><th>Disponibilité</th><th>Actions</th></tr></thead>
        <tbody>{data.content.map(p => <tr key={p.id}><td><div className="product-cell"><span className="product-icon"><Icon name="stock" /></span><div><strong>{p.nom}</strong><small>{p.reference} · #{p.id}</small></div></div></td><td>{p.categorieNom || 'Sans catégorie'}</td><td className="numeric">{monnaie(p.prix)}</td><td><strong>{nombre(p.quantite)}</strong><small>Seuil : {nombre(p.seuilAlerte)}</small></td><td>{p.archive ? <span className="badge neutral">Archivé</span> : <Badge product={p} />}</td>
          <td><div className="row-actions">{write && !p.archive && <><button className="mini-button" onClick={() => setModal({ type: 'stock', product: p, mode: 'ENTREE' })}>+ Entrée</button><button className="mini-button" onClick={() => setModal({ type: 'stock', product: p, mode: 'SORTIE' })}>− Sortie</button><button className="text-button" onClick={() => setModal({ type: 'form', product: p })}>Modifier</button></>}
            <button className="text-button" onClick={() => setModal({ type: 'stock', product: p, mode: 'HISTORIQUE' })}>Historique</button>{write && !p.archive && <button className="text-button danger-text" onClick={() => { setError(''); setModal({ type: 'archive', product: p }) }}>Archiver</button>}</div></td></tr>)}</tbody></table></div><Pagination page={data} onChange={page => setFilters(s => ({ ...s, page }))} /></>)}
    </section>
    {modal?.type === 'form' && <ProduitForm product={modal.product} categories={categories || []} onClose={() => setModal(null)} onChange={changed} />}
    {modal?.type === 'categories' && <Categories categories={categories || []} onClose={() => setModal(null)} onChange={changed} />}
    {modal?.type === 'stock' && <StockDialog product={modal.product} mode={modal.mode} onClose={() => setModal(null)} onChange={changed} />}
    {modal?.type === 'archive' && <Modal title="Archiver le produit" onClose={() => setModal(null)} busy={busy}><div className="modal-body"><p>Archiver <strong>{modal.product.nom}</strong> ? Le produit quittera le catalogue actif. Ses données et ses mouvements resteront consultables.</p><Alert>{error}</Alert><div className="modal-actions"><button className="button secondary" disabled={busy} onClick={() => setModal(null)}>Annuler</button><button className="button danger" disabled={busy} onClick={archive}>{busy ? 'Archivage…' : 'Confirmer l’archivage'}</button></div></div></Modal>}
  </>
}
function StockDialog({ product, mode, onClose, onChange }) {
  const [busy, setBusy] = useState(false)
  return <Modal title={mode === 'HISTORIQUE' ? 'Historique du produit' : mode === 'ENTREE' ? 'Entrée de stock' : 'Sortie de stock'} busy={busy} onClose={onClose} wide={mode === 'HISTORIQUE'}>
    <GestionStock produit={product} mode={mode} onFermer={onClose} onOccupation={setBusy} onProduitActualise={() => { onChange('Mouvement de stock enregistré.'); onClose() }} />
  </Modal>
}
