import { refreshCsrf } from '../src/services/api.js'
import { beforeEach, afterEach, test, mock } from 'node:test'
import assert from 'node:assert/strict'
import { enregistrerMouvement, obtenirMouvements } from '../src/services/mouvementsStock.js'

beforeEach(async () => {
  mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify({ token: 'test', headerName: 'X-CSRF-TOKEN' })))
  await refreshCsrf()
  mock.restoreAll()
})
afterEach(() => mock.restoreAll())

for (const [type, chemin] of [['ENTREE', 'entree-stock'], ['SORTIE', 'sortie-stock']]) {
  test(`${type} : envoie le PATCH et retourne le produit actualisé`, async () => {
    const produit = { id: 7, quantite: 12 }
    const requete = mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify(produit)))
    assert.deepEqual(await enregistrerMouvement(7, type, 4), produit)
    const [url, options] = requete.mock.calls[0].arguments
    assert.equal(url, `/api/produits/7/${chemin}`)
    assert.equal(options.method, 'PATCH')
    assert.equal(new Headers(options.headers).get('Content-Type'), 'application/json')
    assert.deepEqual(JSON.parse(options.body), { quantite: 4 })
  })
}

test('409 : conserve le message métier de l’API', async () => {
  mock.method(globalThis, 'fetch', async () => new Response(
    JSON.stringify({ message: 'Stock insuffisant pour effectuer cette sortie' }), { status: 409 }
  ))
  await assert.rejects(enregistrerMouvement(1, 'SORTIE', 50), /Stock insuffisant/)
})

test('409 sans JSON : affiche un message de conflit compréhensible', async () => {
  mock.method(globalThis, 'fetch', async () => new Response('', { status: 409 }))
  await assert.rejects(enregistrerMouvement(1, 'SORTIE', 50), /Opération refusée/)
})

test('historique : transmet le signal et trie par date puis identifiant décroissants', async () => {
  const donnees = [
    { id: 1, dateHeure: '2026-11-15T12:00:00' },
    { id: 2, dateHeure: '2026-11-16T12:00:00' },
    { id: 3, dateHeure: '2026-11-16T12:00:00' }
  ]
  const requete = mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify(donnees)))
  const controller = new AbortController()
  const resultat = await obtenirMouvements(7, controller.signal)
  assert.deepEqual(resultat.map((mouvement) => mouvement.id), [3, 2, 1])
  assert.equal(requete.mock.calls[0].arguments[0], '/api/produits/7/mouvements')
  assert.equal(requete.mock.calls[0].arguments[1].signal, controller.signal)
})

test('historique vide : retourne une liste vide', async () => {
  mock.method(globalThis, 'fetch', async () => new Response('[]'))
  assert.deepEqual(await obtenirMouvements(7), [])
})

test('historique en erreur : conserve le message 404', async () => {
  mock.method(globalThis, 'fetch', async () => new Response(
    JSON.stringify({ message: 'Produit introuvable' }), { status: 404 }
  ))
  await assert.rejects(obtenirMouvements(7), /Produit introuvable/)
})