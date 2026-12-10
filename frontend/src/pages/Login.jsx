import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { logoutReason, useAuth } from '../auth'
import { Alert } from '../components/ui'
import AuthShell from './AuthShell'
import { useLang } from '../i18n'

export default function Login() {
  const { login } = useAuth()
  const { t } = useLang()
  const navigate = useNavigate()
  const [form, setForm] = useState({ login: '', password: '' })
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(await api('/auth/login', { method: 'POST', body: form }))
      navigate('/')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <div className="auth-card-head">{t('Login', 'لاگ اِن')}</div>
      <form className="auth-form" onSubmit={submit}>
        <Alert type="info">{logoutReason()}</Alert>
        <Alert type="error">{error}</Alert>
        <label htmlFor="login">{t('Email or username', 'ای میل یا یوزر نیم')}</label>
        <input id="login" autoComplete="username" value={form.login} required autoFocus
          onChange={(e) => setForm({ ...form, login: e.target.value })} placeholder="e.g. ali@gmail.com" />
        <div className="label-row">
          <label htmlFor="password">{t('Password', 'پاس ورڈ')}</label>
          <Link to="/forgot-password" className="forgot-link">{t('Forgot password?', 'پاس ورڈ بھول گئے؟')}</Link>
        </div>
        <div className="pw-wrap">
          <input id="password" type={show ? 'text' : 'password'} autoComplete="current-password" value={form.password} required
            onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <button type="button" className="pw-toggle" onClick={() => setShow(!show)}>{show ? t('Hide', 'چھپائیں') : t('Show', 'دکھائیں')}</button>
        </div>
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? t('Please wait...', 'انتظار کریں...') : t('Login', 'لاگ اِن')}</button>
        <div className="auth-switch">{t('New to FilerFlow?', 'فائلر فلو پر نئے ہیں؟')} <Link to="/register">{t('Create an account', 'اکاؤنٹ بنائیں')}</Link></div>
      </form>
    </AuthShell>
  )
}
