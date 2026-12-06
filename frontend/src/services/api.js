let csrf = null

export async function refreshCsrf() {
  const response = await fetch('/api/auth/csrf', { credentials: 'same-origin' })
  if (!response.ok) throw new Error('Impossible de sécuriser la session.')
  csrf = await response.json()
  return csrf
}

export async function authenticatedFetch(url, options = {}) {
  const headers = new Headers(options.headers)
  if (!['GET', 'HEAD', 'OPTIONS'].includes(options.method || 'GET')) {
    const token = csrf || await refreshCsrf()
    headers.set(token.headerName, token.token)
  }
  const response = await fetch(url, { ...options, headers: Object.fromEntries(headers), credentials: 'same-origin' })
  if (response.status === 401 && url !== '/api/auth/login' && url !== '/api/auth/me' && typeof window !== 'undefined') {
    window.dispatchEvent(new Event('session-expired'))
  }
  return response
}

export async function api(url, options = {}) {
  const response = await authenticatedFetch(url, options)
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const error = new Error(data?.message || (response.status === 429 ? 'Trop de tentatives. Patientez une minute puis réessayez.' : 'Le serveur est indisponible. Réessayez.'))
    error.champs = data?.champs
    error.status = response.status
    throw error
  }
  if (data === null) throw new Error('Réponse du serveur invalide.')
  return data
}

export const json = (method, data) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
export const params = (values) => new URLSearchParams(Object.entries(values).filter(([, v]) => v !== '' && v !== null && v !== undefined)).toString()

export async function downloadCsv(url, name) {
  const response = await authenticatedFetch(url)
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(data?.message || 'Export indisponible.')
  }
  const href = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = href
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}
