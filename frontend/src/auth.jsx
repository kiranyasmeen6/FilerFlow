import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(!!getToken())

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

  const login = async (tokenResponse) => {
    setToken(tokenResponse.access_token)
    setMe(await api('/me'))
  }
  const logout = async () => {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* already logged out */ }
    setToken(null)
    setMe(null)
  }

  return <AuthContext.Provider value={{ me, setMe, loading, login, logout, refresh }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
