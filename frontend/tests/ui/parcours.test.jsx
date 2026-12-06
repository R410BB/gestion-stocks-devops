import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, test, expect, vi } from 'vitest'
import Login from '../../src/pages/Login'
import GestionStock from '../../src/GestionStock'
import Produits from '../../src/pages/Produits'
import { api, refreshCsrf } from '../../src/services/api'
import { enregistrerMouvement } from '../../src/services/mouvementsStock'
vi.mock('../../src/services/api', () => ({ api: vi.fn(), refreshCsrf: vi.fn(), json: (method, data) => ({ method, body: JSON.stringify(data) }), params: obj => new URLSearchParams(obj).toString(), downloadCsv: vi.fn() }))
vi.mock('../../src/services/mouvementsStock', () => ({ enregistrerMouvement: vi.fn() }))
beforeEach(() => { vi.resetAllMocks(); refreshCsrf.mockResolvedValue({}) })

test('connexion : affiche une erreur sans ouvrir la session', async () => {
  api.mockRejectedValue(new Error('Identifiants invalides'))
  const onLogin = vi.fn()
  render(<Login onLogin={onLogin} />)
  await userEvent.type(screen.getByLabelText('Identifiant'), 'lecteur')
  await userEvent.type(screen.getByLabelText('Mot de passe'), 'incorrect')
  await userEvent.click(screen.getByRole('button', { name: 'Se connecter' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Identifiants invalides')
  expect(onLogin).not.toHaveBeenCalled()
})
test('connexion : charge le profil après authentification et rotation CSRF', async () => {
  api.mockResolvedValueOnce({ message: 'OK' }).mockResolvedValueOnce({ username: 'alice', role: 'ADMIN' })
  const onLogin = vi.fn()
  render(<Login onLogin={onLogin} />)
  await userEvent.type(screen.getByLabelText('Identifiant'), 'alice')
  await userEvent.type(screen.getByLabelText('Mot de passe'), 'une-phrase-secrete')
  await userEvent.click(screen.getByRole('button', { name: 'Se connecter' }))
  await waitFor(() => expect(onLogin).toHaveBeenCalledWith({ username: 'alice', role: 'ADMIN' }))
  expect(refreshCsrf).toHaveBeenCalledTimes(2)
})
const produit = { id: 7, nom: 'Clavier', reference: 'CL-01', quantite: 5 }
test('sortie : interdit une quantité supérieure au stock sans requête HTTP', async () => {
  render(<GestionStock produit={produit} mode="SORTIE" onFermer={vi.fn()} onOccupation={vi.fn()} onProduitActualise={vi.fn()} />)
  await userEvent.type(screen.getByLabelText('Quantité à retirer'), '8')
  await userEvent.click(screen.getByRole('button', { name: 'Valider le mouvement' }))
  expect(await screen.findByText(/Stock insuffisant/)).toBeInTheDocument()
  expect(enregistrerMouvement).not.toHaveBeenCalled()
})
test('entrée : transmet le motif et actualise le produit', async () => {
  enregistrerMouvement.mockResolvedValue({ ...produit, quantite: 8 })
  const update = vi.fn()
  render(<GestionStock produit={produit} mode="ENTREE" onFermer={vi.fn()} onOccupation={vi.fn()} onProduitActualise={update} />)
  await userEvent.type(screen.getByLabelText('Quantité à ajouter'), '3')
  await userEvent.type(screen.getByLabelText('Motif (facultatif)'), 'Réception')
  await userEvent.click(screen.getByRole('button', { name: 'Valider le mouvement' }))
  await waitFor(() => expect(enregistrerMouvement).toHaveBeenCalledWith(7, 'ENTREE', 3, 'Réception'))
  expect(update).toHaveBeenCalled()
})
test('catalogue : un lecteur ne dispose pas des actions de modification', async () => {
  api.mockImplementation(url => Promise.resolve(url.startsWith('/api/categories') ? [] : { content: [{ ...produit, prix: 10, seuilAlerte: 2 }], number: 0, totalElements: 1, totalPages: 1 }))
  render(<Produits user={{ role: 'LECTEUR' }} revision={0} onChange={vi.fn()} />)
  expect(await screen.findByText('Clavier')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Ajouter un produit' })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Modifier' })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Historique' })).toBeInTheDocument()
})
test('catalogue : une erreur de chargement ne se présente pas comme une liste vide', async () => {
  api.mockImplementation(url => url.startsWith('/api/categories') ? Promise.resolve([]) : Promise.reject(new Error('Serveur indisponible')))
  render(<Produits user={{ role: 'ADMIN' }} revision={0} onChange={vi.fn()} />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Serveur indisponible')
  expect(screen.queryByText('Aucun résultat pour ces critères.')).not.toBeInTheDocument()
})
