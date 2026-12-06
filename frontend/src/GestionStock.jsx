import { useEffect, useRef, useState } from 'react'
import { enregistrerMouvement, obtenirMouvements } from './services/mouvementsStock'

function HistoriqueStock({ produitId }) {
  const [etat, setEtat] = useState({ chargement: true, mouvements: [], erreur: '' })

  useEffect(() => {
    const controller = new AbortController()
    obtenirMouvements(produitId, controller.signal)
      .then((mouvements) => {
        if (!controller.signal.aborted) {
          setEtat({ chargement: false, mouvements, erreur: '' })
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setEtat({ chargement: false, mouvements: [], erreur: error.message })
        }
      })
    return () => controller.abort()
  }, [produitId])

  if (etat.chargement) return <p role="status">Chargement des mouvements...</p>
  if (etat.erreur) return <p className="message-erreur" role="alert">{etat.erreur}</p>
  if (etat.mouvements.length === 0) {
    return <p role="status">Aucun mouvement de stock pour ce produit.</p>
  }

  return (
    <div className="tableau-conteneur historique-stock">
      <table>
        <caption>Mouvements du plus récent au plus ancien</caption>
        <thead>
          <tr><th scope="col">Type</th><th scope="col">Quantité</th><th scope="col">Date et heure</th></tr>
        </thead>
        <tbody>
          {etat.mouvements.map((mouvement) => (
            <tr key={mouvement.id}>
              <td>
                <span className={mouvement.type === 'ENTREE' ? 'badge-normal' : 'badge-alerte'}>
                  {mouvement.type === 'ENTREE' ? 'Entrée' : 'Sortie'}
                </span>
              </td>
              <td>{mouvement.quantite}</td>
              <td><time dateTime={mouvement.dateHeure}>
                {new Date(mouvement.dateHeure).toLocaleString('fr-FR')}
              </time></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function GestionStock({ produit, mode, onFermer, onProduitActualise, onOccupation, indisponible }) {
  const panneau = useRef(null)
  useEffect(() => {
    panneau.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [])
  const [quantite, setQuantite] = useState('')
  const [erreur, setErreur] = useState('')
  const [enregistrement, setEnregistrement] = useState(false)
  const historique = mode === 'HISTORIQUE'
  const titre = historique ? 'Historique' : mode === 'ENTREE' ? 'Entrée de stock' : 'Sortie de stock'

  const enregistrer = async (event) => {
    event.preventDefault()
    if (enregistrement || indisponible) return
    setErreur('')
    const valeur = Number(quantite)
    if (!Number.isInteger(valeur) || valeur <= 0 || valeur > 2147483647) {
      setErreur('Saisissez une quantité entière strictement positive, au maximum 2 147 483 647.')
      return
    }
    if (mode === 'SORTIE' && valeur > produit.quantite) {
      setErreur(`Stock insuffisant : ${produit.quantite} unité(s) disponible(s), ${valeur} demandée(s).`)
      return
    }
    setEnregistrement(true)
    onOccupation(true)
    try {
      const actualise = await enregistrerMouvement(produit.id, mode, valeur)
      onProduitActualise(actualise, `${titre} enregistrée avec succès !`)
    } catch (error) {
      setErreur(error.message)
    } finally {
      setEnregistrement(false)
      onOccupation(false)
    }
  }

  return (
    <section ref={panneau} className="panneau-stock" aria-labelledby="titre-stock">
      <div className="entete-stock">
        <h2 id="titre-stock">{titre} — {produit.nom}</h2>
        <div className="actions">
          <button type="button" className="bouton-annuler" onClick={onFermer} disabled={enregistrement}>
            Fermer
          </button>
        </div>
      </div>
      <p>Référence : {produit.reference} · Stock disponible : <strong>{produit.quantite}</strong></p>
      {historique ? <HistoriqueStock produitId={produit.id} /> : (
        <form className="formulaire-stock" onSubmit={enregistrer} noValidate>
          <label htmlFor="quantite-mouvement">Quantité à {mode === 'ENTREE' ? 'ajouter' : 'retirer'}</label>
          <input id="quantite-mouvement" type="number" min="1" step="1" max="2147483647"
            required value={quantite} onChange={(event) => setQuantite(event.target.value)}
            disabled={enregistrement || indisponible} aria-describedby={erreur ? 'erreur-mouvement' : undefined}
            aria-invalid={Boolean(erreur)} autoFocus />
          {erreur && <p id="erreur-mouvement" className="message-erreur" role="alert">{erreur}</p>}
          <button type="submit" disabled={enregistrement || indisponible}>
            {enregistrement ? 'Enregistrement...' : 'Valider le mouvement'}
          </button>
        </form>
      )}
    </section>
  )
}