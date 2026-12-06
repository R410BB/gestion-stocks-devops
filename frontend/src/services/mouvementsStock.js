async function lireReponse(response, messageParDefaut) {
  const donnees = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(donnees?.message || (
      response.status === 409
        ? 'Opération refusée : le stock disponible a peut-être changé. Réessayez après actualisation.'
        : messageParDefaut
    ))
  }
  if (donnees === null) throw new Error('Réponse du serveur invalide.')
  return donnees
}

export async function enregistrerMouvement(produitId, type, quantite) {
  const action = type === 'ENTREE' ? 'entree-stock' : 'sortie-stock'
  const response = await fetch(`/api/produits/${produitId}/${action}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ quantite })
  })
  return lireReponse(response, 'Impossible d’enregistrer le mouvement de stock.')
}

export async function obtenirMouvements(produitId, signal) {
  const response = await fetch(`/api/produits/${produitId}/mouvements`, { signal })
  const mouvements = await lireReponse(response, 'Impossible de charger l’historique.')
  return [...mouvements].sort((a, b) =>
    b.dateHeure.localeCompare(a.dateHeure) || b.id - a.id
  )
}