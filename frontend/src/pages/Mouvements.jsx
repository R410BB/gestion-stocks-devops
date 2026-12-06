import { useResource } from '../services/useResource'
import { useState } from 'react'
import { Loading, Alert, Pagination, Icon } from '../components/ui'
import { downloadCsv, params } from '../services/api'
import MouvementsTable from '../components/MouvementsTable'
import { types } from '../format'
export default function Mouvements({ revision }) {
  const [filters, setFilters] = useState({ produit: '', type: '', debut: '', fin: '', page: 0 })
  const [erreur, setErreur] = useState('')
  const { data, error, loading } = useResource('/api/mouvements?' + params(filters), revision)
  const update = (name, value) => setFilters(s => ({ ...s, [name]: value, page: 0 }))
  return <>
    <div className="page-actions"><p className="muted">La traçabilité de toutes vos opérations de stock.</p><button className="button secondary" onClick={async () => {
      try { setErreur(''); await downloadCsv('/api/mouvements/export?' + params(filters), 'mouvements.csv') } catch (e) { setErreur(e.message) }
    }}><Icon name="download" size={17} />Exporter CSV</button></div>
    <section className="card"><div className="filters movement-filters">
      <label className="field"><span>Identifiant produit</span><input type="number" min="1" placeholder="Tous les produits" value={filters.produit} onChange={e => update('produit', e.target.value)} /></label>
      <label className="field"><span>Type</span><select value={filters.type} onChange={e => update('type', e.target.value)}><option value="">Tous les mouvements</option>{Object.entries(types).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="field"><span>Du (UTC)</span><input type="date" value={filters.debut} onChange={e => update('debut', e.target.value)} /></label>
      <label className="field"><span>Au (UTC)</span><input type="date" value={filters.fin} onChange={e => update('fin', e.target.value)} /></label>
    </div><Alert>{erreur || error}</Alert>
      {loading ? <Loading /> : !error && <><MouvementsTable mouvements={data?.content} /><Pagination page={data} onChange={page => setFilters(s => ({ ...s, page }))} /></>}
    </section>
    <p className="footnote">Les quantités avant et après des anciens mouvements peuvent être inconnues. Aucun historique n’a été reconstitué artificiellement.</p>
  </>
}
