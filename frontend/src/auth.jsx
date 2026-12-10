import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { tr, useLang } from './i18n'
import { IDLE_MINUTES, TOKEN_KEY, WARN_MINUTES, api, getToken, idleTooLong, lastActive, markActive, setToken } from './api'

const AuthContext = createContext(null)
const REASON_KEY = 'filerflow_logout_reason'

export const logoutReason = () => {
  const r = sessionStorage.getItem(REASON_KEY) // kept until the next login, so a reload still shows it
  return r === 'idle' ? tr('You were logged out because you were away for more than ' + IDLE_MINUTES + ' minutes. Please log in again.', 'آپ ' + IDLE_MINUTES + ' منٹ سے زیادہ غیر فعال تھے، اس لیے آپ کو لاگ آؤٹ کر دیا گیا۔ دوبارہ لاگ اِن کریں۔')
    : r === 'other_tab' ? tr('You logged out in another tab.', 'آپ دوسرے ٹیب میں لاگ آؤٹ ہو چکے ہیں۔') : ''
}

export function AuthProvider({ children }) {
  // a session left open for too long is ended before anything is shown (like IRIS)
  if (getToken() && idleTooLong()) { setToken(null); sessionStorage.setItem(REASON_KEY, 'idle') }
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(!!getToken())
  const [warnSecs, setWarnSecs] = useState(0)
  const { t } = useLang()
  const meRef = useRef(null)
  meRef.current = me

  const refresh = useCallback(async () => {
    if (!getToken()) { setMe(null); setLoading(false); return }
    try { setMe(await api('/me')) } catch { setMe(null) } finally { setLoading(false) }
  }, [])

  useEffect(() => { refresh() }, [refresh])
  useEffect(() => {
    const onLogout = () => setMe(null)
    window.addEventListener('filerflow-logout', onLogout)
    return () => window.removeEventListener('filerflow-logout', onLogout)
  }, [])

  const logout = useCallback(async (reason) => {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* already logged out */ }
    if (reason) sessionStorage.setItem(REASON_KEY, reason)
    setToken(null)
    setMe(null)
    setWarnSecs(0)
  }, [])

  // another tab logged in or out: follow it, so every tab always shows the same person
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key !== TOKEN_KEY) return
      if (!e.newValue) {
        setMe(null); setWarnSecs(0)
        sessionStorage.setItem(REASON_KEY, idleTooLong() ? 'idle' : 'other_tab')
        window.location.assign('/login')
      }
      else window.location.assign('/') // someone logged in (maybe a different person): reload as them
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  // log out after IDLE_MINUTES without activity in any tab; warn WARN_MINUTES before
  useEffect(() => {
    const activity = () => { if (meRef.current) markActive() }
    const events = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart']
    events.forEach((ev) => window.addEventListener(ev, activity, { passive: true }))
    const check = () => {
      if (!meRef.current || !getToken()) return
      const left = IDLE_MINUTES * 60 - Math.floor((Date.now() - lastActive()) / 1000)
      if (left <= 0) { logout('idle').then(() => window.location.assign('/login')) }
      else setWarnSecs(left <= WARN_MINUTES * 60 ? left : 0)
    }
    const t = setInterval(check, 1000)
    document.addEventListener('visibilitychange', check)
    return () => { events.forEach((ev) => window.removeEventListener(ev, activity)); clearInterval(t); document.removeEventListener('visibilitychange', check) }
  }, [logout])

  const login = async (tokenResponse) => {
    sessionStorage.removeItem(REASON_KEY)
    setToken(tokenResponse.access_token)
    setMe(await api('/me'))
  }
  const stay = () => { markActive(true); setWarnSecs(0) }

  return (
    <AuthContext.Provider value={{ me, setMe, loading, login, logout, refresh }}>
      {children}
      {me && warnSecs > 0 && (
        <div className="idle-warning" role="alertdialog" aria-live="assertive">
          <div className="idle-box">
            <h2>{t('Are you still there?', 'کیا آپ موجود ہیں؟')}</h2>
            <p>{t('For your safety you will be logged out in', 'آپ کی حفاظت کے لیے، کوئی سرگرمی نہ ہونے کی وجہ سے آپ کو')}{' '}
              <b dir="ltr">{Math.floor(warnSecs / 60)}:{String(warnSecs % 60).padStart(2, '0')}</b>{' '}
              {t('because there was no activity.', 'منٹ میں لاگ آؤٹ کر دیا جائے گا۔')}</p>
            <div className="idle-actions">
              <button className="btn" onClick={() => logout('').then(() => window.location.assign('/login'))}>{t('Log out', 'لاگ آؤٹ')}</button>
              <button className="btn btn-primary" onClick={stay}>{t('Stay logged in', 'لاگ اِن رہیں')}</button>
            </div>
          </div>
        </div>
      )}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
