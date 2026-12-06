import { useResource } from './services/useResource'
import { useState } from 'react'
import { enregistrerMouvement } from './services/mouvementsStock'
import { Alert, Field, Loading } from './components/ui'
import MouvementsTable from './components/MouvementsTable'
function Historique({ id }) {
  const { data, loading, error } = useResource('/api/produits/' + id + '/mouvements')
  return <><Alert>{error}</Alert>{loading ? <Loading /> : !error && <MouvementsTable mouvements={data} />}</>
}
export default function GestionStock({ produit, mode, onFermer, onProduitActualise, onOccupation, indisponible = false }) {
  const [quantite, setQuantite] = useState('')
  const [motif, setMotif] = useState('')
  const [erreur, setErreur] = useState('')
  const [busy, setBusy] = useState(false)
  async function enregistrer(e) {
    e.preventDefault()
    if (busy || indisponible) return
    const q = Number(quantite)
    if (!Number.isInteger(q) || q <= 0 || q > 2147483647) { setErreur('Saisissez une quantité entière strictement positive, au maximum 2 147 483 647.'); return }
    if (mode === 'SORTIE' && q > produit.quantite) { setErreur('Stock insuffisant : ' + produit.quantite + ' unité(s) disponible(s).'); return }
    setBusy(true); onOccupation(true); setErreur('')
    try { const actualise = await enregistrerMouvement(produit.id, mode, q, motif); onProduitActualise(actualise, 'Mouvement enregistré.') }
    catch (err) { setErreur(err.message) } finally { setBusy(false); onOccupation(false) }
  }
  return <div className="modal-body"><p><strong>{produit.nom}</strong> · {produit.reference}</p><div className="stock-available">Stock disponible <strong>{produit.quantite}</strong></div>
    {mode === 'HISTORIQUE' ? <Historique id={produit.id} /> : <form onSubmit={enregistrer} noValidate><fieldset disabled={busy || indisponible}>
      <Field label={mode === 'ENTREE' ? 'Quantité à ajouter' : 'Quantité à retirer'} name="quantite-mouvement" type="number" min="1" max="2147483647" step="1" required value={quantite} onChange={e => setQuantite(e.target.value)} autoFocus error={erreur} />
      <Field label="Motif (facultatif)" name="motif" maxLength={500} value={motif} onChange={e => setMotif(e.target.value)} placeholder="Ex. réception fournisseur" />
      <div className="modal-actions"><button className="button secondary" type="button" onClick={onFermer}>Annuler</button><button className="button primary" type="submit">{busy ? 'Enregistrement…' : 'Valider le mouvement'}</button></div>
    </fieldset></form>}
  </div>
}
