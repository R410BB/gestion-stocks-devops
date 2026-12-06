import { useState } from 'react'
import { api, refreshCsrf } from '../services/api'
import { Field, Alert, Icon } from '../components/ui'
export default function Login({ onLogin }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('')
    const form = new FormData(e.currentTarget)
    try {
      await refreshCsrf()
      await api('/api/auth/login', { method: 'POST', body: new URLSearchParams(form) })
      await refreshCsrf()
      onLogin(await api('/api/auth/me'))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <main className="login-page">
    <section className="login-story"><a href="#" className="brand"><span className="brand-mark"><Icon name="stock" size={26} /></span>Stock<span className="brand-light">Pilot</span></a>
      <div><span className="eyebrow">VOTRE STOCK, SOUS CONTRÔLE</span><h1>Une vision claire.<br />Des décisions sereines.</h1><p>Produits, mouvements et indicateurs réunis dans un espace de travail simple et sécurisé.</p>
        <div className="login-features"><span><Icon name="shield" />Accès selon votre rôle</span><span><Icon name="mouvements" />Chaque mouvement tracé</span><span><Icon name="dashboard" />Vos indicateurs en temps réel</span></div></div>
      <small>Gestion des stocks · Espace professionnel</small></section>
    <section className="login-panel"><div className="login-form"><span className="eyebrow">BIENVENUE SUR STOCKPILOT</span><h2>Connectez-vous à votre espace</h2><p className="muted">Utilisez le compte fourni par votre administrateur.</p>
      <form onSubmit={submit}><fieldset disabled={busy}><Field label="Identifiant" name="username" autoComplete="username" required autoFocus maxLength={100} placeholder="Votre identifiant" />
        <Field label="Mot de passe" name="password" type="password" autoComplete="current-password" required placeholder="Votre mot de passe" />
        <Alert>{error}</Alert><button className="button primary full-width" type="submit">{busy ? 'Connexion…' : 'Se connecter'}<Icon name="arrow" size={18} /></button></fieldset></form>
      <p className="login-note"><Icon name="shield" size={16} /> Votre session est protégée et expire après inactivité.</p></div></section>
  </main>
}
