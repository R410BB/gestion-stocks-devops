import { dateHeure, nombre, types } from '../format'
import { Empty } from './ui'

export default function MouvementsTable({ mouvements = [] }) {
  if (!mouvements.length) return <Empty>Aucun mouvement enregistré.</Empty>
  return <div className="table-scroll"><table><caption className="sr-only">Historique des mouvements, du plus récent au plus ancien</caption>
    <thead><tr><th scope="col">Produit</th><th scope="col">Type</th><th scope="col">Quantité</th><th scope="col">Avant → après</th><th scope="col">Date</th><th scope="col">Auteur / motif</th></tr></thead>
    <tbody>{mouvements.map(m => <tr key={m.id}>
      <td><strong>{m.produitNom || 'Produit historique'}</strong><small>{m.produitReference || 'Référence non disponible'}</small></td>
      <td><span className={'badge ' + (m.type === 'SORTIE' ? 'warning' : m.type === 'AJUSTEMENT' ? 'info' : 'success')}>{types[m.type] || m.type}</span></td>
      <td>{nombre(m.quantite)}</td><td>{m.quantiteAvant === null || m.quantiteAvant === undefined ? 'Non renseigné' : nombre(m.quantiteAvant) + ' → ' + nombre(m.quantiteApres)}</td>
      <td><time dateTime={m.dateHeure}>{dateHeure(m.dateHeure)}</time></td><td>{m.auteur || 'Non renseigné'}<small>{m.motif || '—'}</small></td>
    </tr>)}</tbody></table></div>
}
