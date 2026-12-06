import { useResource } from '../services/useResource'
import { useState } from 'react'
import { api, json } from '../services/api'
import { Loading, Alert, Modal, Field, Icon } from '../components/ui'
const roles = { ADMIN: 'Administrateur', GESTIONNAIRE: 'Gestionnaire', LECTEUR: 'Lecteur' }
function CompteForm({ compte, onClose, onChange }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('')
    const f = new FormData(e.currentTarget)
    const body = { username: f.get('username'), password: f.get('password'), role: f.get('role'), actif: f.get('actif') === 'on' }
    try { await api('/api/admin/utilisateurs' + (compte ? '/' + compte.id : ''), json(compte ? 'PUT' : 'POST', body)); onChange('Compte utilisateur enregistré.'); onClose() }
    catch (err) { setError(err.message + (err.champs ? ' : ' + Object.values(err.champs).join(', ') : '')) } finally { setBusy(false) }
  }
  return <Modal title={compte ? 'Modifier le compte' : 'Ajouter un collaborateur'} busy={busy} onClose={onClose}><form className="modal-body" onSubmit={submit}><fieldset disabled={busy}>
    <Field label="Identifiant" name="username" required pattern="[A-Za-z0-9._-]{3,100}" maxLength={100} defaultValue={compte?.username || ''} readOnly={Boolean(compte)} autoFocus />
    <p className="footnote">3 à 100 caractères : lettres sans accent, chiffres, point, tiret et soulignement.</p>
    <Field label={compte ? 'Nouveau mot de passe (facultatif)' : 'Mot de passe initial'} name="password" type="password" autoComplete="new-password" minLength={12} maxLength={72} required={!compte} />
    <p className="footnote">12 caractères minimum, 72 octets maximum. Utilisez un canal sécurisé pour le transmettre.</p>
    <label className="field"><span>Rôle</span><select name="role" defaultValue={compte?.role || 'LECTEUR'}>{Object.entries(roles).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
    {compte && <label className="checkbox"><input name="actif" type="checkbox" defaultChecked={compte.actif} />Compte actif</label>}
    <Alert>{error}</Alert><div className="modal-actions"><button className="button secondary" type="button" onClick={onClose}>Annuler</button><button className="button primary" type="submit">{busy ? 'Enregistrement…' : 'Enregistrer'}</button></div>
  </fieldset></form></Modal>
}
export default function Administration({ revision, onChange, user }) {
  const { data, loading, error } = useResource('/api/admin/utilisateurs', revision)
  const [modal, setModal] = useState(null)
  return <><div className="page-actions"><p className="muted">Les changements de rôle s’appliquent dès la prochaine requête.</p><button className="button primary" onClick={() => setModal({})}><Icon name="plus" size={18} />Ajouter un utilisateur</button></div>
    <section className="card"><Alert>{error}</Alert>{loading ? <Loading /> : !error && <div className="table-scroll"><table><caption className="sr-only">Comptes utilisateurs</caption><thead><tr><th>Collaborateur</th><th>Rôle</th><th>Statut</th><th>Actions</th></tr></thead><tbody>{data?.map(c => <tr key={c.id}><td><strong>{c.username}</strong>{c.username === user.username && <small>Votre compte</small>}</td><td>{roles[c.role]}</td><td><span className={'badge ' + (c.actif ? 'success' : 'neutral')}>{c.actif ? 'Actif' : 'Désactivé'}</span></td><td><button className="text-button" onClick={() => setModal(c)}>Modifier</button></td></tr>)}</tbody></table></div>}</section>
    <div className="role-cards">{Object.entries(roles).map(([key, label]) => <article className="card" key={key}><Icon name="shield" /><h3>{label}</h3><p>{key === 'ADMIN' ? 'Gestion complète et administration des utilisateurs.' : key === 'GESTIONNAIRE' ? 'Produits, catégories, mouvements et consultation.' : 'Consultation du catalogue, des statistiques et des exports.'}</p></article>)}</div>
    {modal && <CompteForm compte={modal.id ? modal : null} onClose={() => setModal(null)} onChange={onChange} />}</>
}
