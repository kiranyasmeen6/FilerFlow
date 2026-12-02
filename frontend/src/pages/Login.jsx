import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert } from '../components/ui'
import AuthShell from './AuthShell'

export default function Login() {
  const { login } = useAuth()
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
      <div className="auth-card-head">Login</div>
      <form className="auth-form" onSubmit={submit}>
        <Alert type="error">{error}</Alert>
        <label htmlFor="login">Email or username</label>
        <input id="login" autoComplete="username" value={form.login} required autoFocus
          onChange={(e) => setForm({ ...form, login: e.target.value })} placeholder="e.g. ali@gmail.com" />
        <label htmlFor="password">Password</label>
        <div className="pw-wrap">
          <input id="password" type={show ? 'text' : 'password'} autoComplete="current-password" value={form.password} required
            onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <button type="button" className="pw-toggle" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button>
        </div>
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Please wait...' : 'Login'}</button>
        <div className="auth-switch">New to FilerFlow? <Link to="/register">Create an account</Link></div>
      </form>
    </AuthShell>
  )
}
