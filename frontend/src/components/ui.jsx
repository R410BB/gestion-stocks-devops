import { useEffect, useRef } from 'react'

export function Icon({ name, size = 20 }) {
  const paths = {
    stock: 'M3 7 12 2l9 5v10l-9 5-9-5V7Zm0 0 9 5 9-5M12 12v10',
    dashboard: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    mouvements: 'M4 7h16m-4-4 4 4-4 4M20 17H4m4-4-4 4 4 4',
    users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M16 3a4 4 0 0 1 0 8M22 21v-2a4 4 0 0 0-3-3.87M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
    logout: 'M9 21H4V3h5M9 12h12m-4-4 4 4-4 4',
    plus: 'M12 5v14M5 12h14',
    search: 'm21 21-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
    download: 'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
    arrow: 'M7 17 17 7M7 7h10v10',
    close: 'm6 6 12 12M6 18 18 6',
    shield: 'm12 2 9 4v6c0 5-9 10-9 10S3 17 3 12V6l9-4Zm-4 10 3 3 5-6',
  }
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name] || paths.stock} /></svg>
}

export function Alert({ children }) {
  return children ? <div className="alert error" role="alert">{children}</div> : null
}
export function Loading() { return <div className="loading" role="status"><span className="spinner" />Chargement des données…</div> }
export function Empty({ children = 'Aucun résultat pour ces critères.' }) { return <div className="empty"><Icon name="stock" size={32} /><p>{children}</p></div> }

export function Modal({ title, children, onClose, busy = false, wide = false }) {
  const ref = useRef(null)
  useEffect(() => { const dialog = ref.current; dialog.showModal(); return () => dialog.close() }, [])
  return <dialog ref={ref} className={wide ? 'modal wide' : 'modal'} aria-labelledby="modal-title"
    onCancel={e => { e.preventDefault(); if (!busy) onClose() }}>
    <header className="modal-header"><h2 id="modal-title">{title}</h2>
      <button className="icon-button" aria-label="Fermer la fenêtre" onClick={onClose} disabled={busy}><Icon name="close" /></button></header>
    {children}
  </dialog>
}
export function Pagination({ page, onChange }) {
  if (!page) return null
  return <div className="pagination"><span>{page.totalElements} résultat(s) · page {page.number + 1} sur {Math.max(1, page.totalPages)}</span>
    <div><button className="button secondary" disabled={page.number === 0} onClick={() => onChange(page.number - 1)}>Précédent</button>
      <button className="button secondary" disabled={page.number + 1 >= page.totalPages} onClick={() => onChange(page.number + 1)}>Suivant</button></div></div>
}
export function Badge({ product }) {
  const status = product.quantite === 0 ? ['danger', 'Rupture'] : product.quantite <= product.seuilAlerte ? ['warning', 'Stock faible'] : ['success', 'Disponible']
  return <span className={'badge ' + status[0]}>{status[1]}</span>
}
export function Field({ label, error, ...props }) {
  const id = props.id || props.name
  return <label className="field" htmlFor={id}><span>{label}</span><input id={id} aria-invalid={Boolean(error)} aria-describedby={error ? id + '-error' : undefined} {...props} />
    {error && <small className="field-error" id={id + '-error'}>{error}</small>}</label>
}
