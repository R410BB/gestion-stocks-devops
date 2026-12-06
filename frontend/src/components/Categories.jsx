import { useState } from 'react'
import { api, json } from '../services/api'
import { Modal, Field, Alert } from './ui'
export default function Categories({ categories, onClose, onChange }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [edit, setEdit] = useState(null)
  async function save(e) {
    e.preventDefault(); setBusy(true); setError('')
    const form = e.currentTarget
    const nom = new FormData(form).get('nom')
    try { await api('/api/categories' + (edit ? '/' + edit.id : ''), json(edit ? 'PUT' : 'POST', { nom })); setEdit(null); form.reset(); onChange('Catégorie enregistrée.') }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  async function remove(c) {
    setBusy(true); setError('')
    try { await api('/api/categories/' + c.id, { method: 'DELETE' }); onChange('Catégorie supprimée.') }
    catch { setError('Cette catégorie est utilisée ou indisponible. Réaffectez les produits avant de la supprimer.') }
    finally { setBusy(false) }
  }
  return <Modal title="Gérer les catégories" onClose={onClose} busy={busy}><div className="modal-body"><p className="muted">Une catégorie utilisée ne peut pas être supprimée.</p>
    <form onSubmit={save} key={edit?.id || 'new'}><fieldset disabled={busy}><Field label={edit ? 'Renommer la catégorie' : 'Nouvelle catégorie'} name="nom" required maxLength={100} defaultValue={edit?.nom || ''} autoFocus /><div className="modal-actions">{edit && <button type="button" className="button secondary" onClick={() => setEdit(null)}>Annuler</button>}<button className="button primary" type="submit">Enregistrer</button></div></fieldset></form>
    <Alert>{error}</Alert><ul className="category-list">{categories.map(c => <li key={c.id}><span>{c.nom}</span><div><button className="text-button" disabled={busy} onClick={() => setEdit(c)}>Renommer</button><button className="text-button danger-text" disabled={busy} onClick={() => remove(c)}>Supprimer</button></div></li>)}</ul>
  </div></Modal>
}
