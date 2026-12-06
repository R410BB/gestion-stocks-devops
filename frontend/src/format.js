export const nombre = value => new Intl.NumberFormat('fr-FR').format(value ?? 0)
export const monnaie = value => new Intl.NumberFormat('fr-FR', { style: 'currency', currency: import.meta.env.VITE_CURRENCY || 'MAD' }).format(value ?? 0)
export const dateHeure = value => value ? new Date(value + (/[Z+]|-\d\d:\d\d$/.test(value) ? '' : 'Z')).toLocaleString('fr-FR') : 'Non renseigné'
export const types = { ENTREE: 'Entrée', SORTIE: 'Sortie', INITIAL: 'Stock initial', AJUSTEMENT: 'Ajustement' }
