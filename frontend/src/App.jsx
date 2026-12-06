import { useEffect, useState } from 'react'
import './App.css'
import { api, refreshCsrf } from './services/api'
import { Icon, Loading, Alert } from './components/ui'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Produits from './pages/Produits'
import Mouvements from './pages/Mouvements'
import Administration from './pages/Administration'

const pages = { dashboard: 'Tableau de bord', produits: 'Produits', mouvements: 'Mouvements', administration: 'Administration' }
export default function App() {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')
  const [page, setPage] = useState(() => window.location.hash.slice(1) || 'dashboard')
  const [revision, setRevision] = useState(0)
  const [notice, setNotice] = useState('')
  useEffect(() => {
    let active = true
    refreshCsrf().then(() => api('/api/auth/me')).then(u => { if (active) setUser(u) })
      .catch(e => { if (active && e.status !== 401) setError(e.message) }).finally(() => { if (active) setReady(true) })
    const navigate = () => setPage(window.location.hash.slice(1) || 'dashboard')
    const expire = () => { setUser(null); setNotice(''); setError('Votre session a expiré. Reconnectez-vous.') }
    window.addEventListener('hashchange', navigate)
    window.addEventListener('session-expired', expire)
    return () => { active = false; window.removeEventListener('hashchange', navigate); window.removeEventListener('session-expired', expire) }
  }, [])
  const changed = message => { setRevision(n => n + 1); setNotice(message) }
  async function logout() {
    try { await api('/api/auth/logout', { method: 'POST' }); setUser(null); await refreshCsrf() } catch (e) { setError(e.message) }
  }
  if (!ready) return <main className="session-loading"><Loading /></main>
  if (!user) return <><Alert>{error}</Alert><Login onLogin={u => { setUser(u); setError('') }} /></>
  const activePage = pages[page] ? page : 'dashboard'
  return <div className="app-shell"><a className="skip-link" href="#contenu" onClick={e => { e.preventDefault(); document.getElementById('contenu')?.focus() }}>Aller au contenu</a>
    <aside className="sidebar"><a className="brand" href="#dashboard"><span className="brand-mark"><Icon name="stock" size={25} /></span>Stock<span className="brand-light">Pilot</span></a>
      <span className="nav-label">ESPACE DE TRAVAIL</span><nav aria-label="Navigation principale">{Object.entries(pages).filter(([key]) => key !== 'administration' || user.role === 'ADMIN').map(([key, label]) =>
        <a key={key} href={'#' + key} className={activePage === key ? 'nav-link active' : 'nav-link'} aria-current={activePage === key ? 'page' : undefined}><Icon name={key === 'produits' ? 'stock' : key === 'administration' ? 'users' : key} />{label}</a>)}</nav>
      <div className="sidebar-bottom"><div className="user-card"><span className="avatar">{user.username.slice(0, 2).toUpperCase()}</span><div><strong>{user.username}</strong><small>{user.role === 'ADMIN' ? 'Administrateur' : user.role === 'LECTEUR' ? 'Lecture seule' : 'Gestionnaire'}</small></div></div>
        <button className="logout-button" onClick={logout}><Icon name="logout" size={18} />Se déconnecter</button></div>
    </aside>
    <div className="main-shell"><header className="topbar"><span>Votre espace de gestion</span><span className="workspace-tag"><i className="dot teal" />Session sécurisée</span></header>
      <main id="contenu" tabIndex="-1"><div className="page-heading"><div><span className="eyebrow">VUE D’ENSEMBLE / {pages[activePage].toUpperCase()}</span><h1>{pages[activePage]}</h1><p>{activePage === 'dashboard' ? 'Gardez une longueur d’avance sur vos stocks.' : activePage === 'produits' ? 'Un catalogue organisé, un stock maîtrisé.' : activePage === 'administration' ? 'Les bonnes permissions pour chaque collaborateur.' : 'Chaque opération, en toute transparence.'}</p></div>
        <button className="button secondary compact" onClick={() => setRevision(n => n + 1)}>Actualiser</button></div>
        {notice && <div className="alert success notice" role="status">{notice}<button className="icon-button" aria-label="Masquer la notification" onClick={() => setNotice('')}><Icon name="close" size={16} /></button></div>}
        <Alert>{error}</Alert>
        {activePage === 'dashboard' && <Dashboard revision={revision} />}
        {activePage === 'produits' && <Produits user={user} revision={revision} onChange={changed} />}
        {activePage === 'mouvements' && <Mouvements revision={revision} />}
        {activePage === 'administration' && (user.role === 'ADMIN' ? <Administration revision={revision} onChange={changed} user={user} /> : <Alert>Accès réservé aux administrateurs.</Alert>)}
        <footer className="app-footer"><span>StockPilot · Gestion des stocks</span><span>Des données fiables, des opérations tracées.</span></footer>
      </main></div>
  </div>
}
