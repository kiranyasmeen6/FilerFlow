// Small wrapper around fetch that adds the login token and turns errors into readable messages.
const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

// One login per browser, shared by all tabs (like IRIS): logging in or out in one tab does the same in every tab.
export const TOKEN_KEY = 'filerflow_token'
export const LAST_ACTIVE_KEY = 'filerflow_last_active'
export const IDLE_MINUTES = 15 // logged out after 15 minutes without any activity
export const WARN_MINUTES = 2 // warning shown 2 minutes before that
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t) => {
  sessionStorage.removeItem(TOKEN_KEY) // token from the older per-tab version
  if (t) { localStorage.setItem(TOKEN_KEY, t); markActive(true) } else localStorage.removeItem(TOKEN_KEY)
}
export const lastActive = () => Number(localStorage.getItem(LAST_ACTIVE_KEY) || 0)
let lastWrite = 0
export function markActive(force = false) {
  const now = Date.now()
  if (force || now - lastWrite > 10000) { localStorage.setItem(LAST_ACTIVE_KEY, String(now)); lastWrite = now }
}
export const idleTooLong = () => Date.now() - lastActive() > IDLE_MINUTES * 60000

function readableError(body, status) {
  if (!body) return `Something went wrong (error ${status}). Please try again.`
  if (typeof body.detail === 'string') return body.detail
  if (Array.isArray(body.detail)) {
    return body.detail
      .map((d) => {
        const field = (d.loc || []).filter((x) => x !== 'body').join(' ')
        const msg = (d.msg || '').replace(/^Value error, /, '')
        return field ? `${field.replace(/_/g, ' ')}: ${msg}` : msg
      })
      .join('. ')
  }
  return `Something went wrong (error ${status}).`
}

export async function api(path, { method = 'GET', body, form, raw } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(`${BASE}/api${path}`, { method, headers, body: payload })
  } catch {
    throw new Error('Cannot reach the FilerFlow server. Check that the backend is running.')
  }
  if (res.status === 401 && token) {
    setToken(null)
    window.dispatchEvent(new Event('filerflow-logout'))
  }
  if (!res.ok) {
    let data = null
    try { data = await res.json() } catch { /* not JSON */ }
    throw new Error(readableError(data, res.status))
  }
  if (raw) return res
  if (res.status === 204) return null
  return res.json()
}

export const fmtMoney = (v) =>
  v === null || v === undefined || v === '' ? '' :
  Number(v).toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const fmtDate = (v) => (v ? new Date(v).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : '')
export const fmtDateTime = (v) => (v ? new Date(v).toLocaleString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '')
export const fmtSize = (b) => (b > 1024 * 1024 ? `${(b / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`)
