import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert } from '../components/ui'
import AuthShell from './AuthShell'

export default function Register() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ role: 'TAXPAYER', full_name: '', email: '', cnic: '', password: '', confirm: '' })
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (form.password !== form.confirm) return setError('The two passwords do not match.')
    setBusy(true)
    try {
      const { confirm, ...body } = form
      if (!body.cnic) delete body.cnic
      await login(await api('/auth/register', { method: 'POST', body }))
      navigate('/')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <div className="auth-card-head">Create your account</div>
      <form className="auth-form" onSubmit={submit}>
        <Alert type="error">{error}</Alert>
        <div className="label">I am a</div>
        <div className="role-cards">
          {[['TAXPAYER', 'Taxpayer', 'I want to prepare my own return'], ['CONSULTANT', 'Tax consultant', 'I review returns for clients']].map(([v, t, d]) => (
            <label key={v} className={`role-card ${form.role === v ? 'selected' : ''}`}>
              <input type="radio" name="role" value={v} checked={form.role === v} onChange={set('role')} />
              <b>{t}</b><span>{d}</span>
            </label>
          ))}
        </div>
        <label htmlFor="full_name">Full name (as on CNIC)</label>
        <input id="full_name" value={form.full_name} onChange={set('full_name')} required minLength={2} autoComplete="name" />
        <label htmlFor="email">Email</label>
        <input id="email" type="email" value={form.email} onChange={set('email')} required autoComplete="email" />
        {form.role === 'TAXPAYER' && (<>
          <label htmlFor="cnic">CNIC number <span className="optional">(optional, you can add it later)</span></label>
          <input id="cnic" value={form.cnic} onChange={set('cnic')} placeholder="35202-1234567-1" inputMode="numeric" />
        </>)}
        <label htmlFor="password">Password</label>
        <div className="pw-wrap">
          <input id="password" type={show ? 'text' : 'password'} value={form.password} onChange={set('password')} required minLength={8} autoComplete="new-password" />
          <button type="button" className="pw-toggle" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button>
        </div>
        <div className="hint">At least 8 characters, with letters and numbers.</div>
        <label htmlFor="confirm">Type the password again</label>
        <input id="confirm" type={show ? 'text' : 'password'} value={form.confirm} onChange={set('confirm')} required autoComplete="new-password" />
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Creating account...' : 'Create account'}</button>
        <div className="auth-switch">Already registered? <Link to="/login">Login</Link></div>
      </form>
    </AuthShell>
  )
}
