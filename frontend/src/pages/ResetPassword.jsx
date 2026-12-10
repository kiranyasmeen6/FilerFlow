import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { Alert } from '../components/ui'
import AuthShell from './AuthShell'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [form, setForm] = useState({ password: '', confirm: '' })
  const [show, setShow] = useState(false)
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (form.password !== form.confirm) return setError('The two passwords do not match.')
    setBusy(true)
    try { await api('/auth/reset-password', { method: 'POST', body: { token, new_password: form.password } }); setDone(true) }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <AuthShell>
      <div className="auth-card-head">Choose a new password</div>
      <div className="auth-form">
        {!token ? (
          <Alert type="error">This reset link is incomplete. Please <Link to="/forgot-password">ask for a new link</Link>.</Alert>
        ) : done ? (
          <>
            <Alert type="success">Your password has been changed. You can now log in with your new password.</Alert>
            <Link className="btn btn-primary btn-block" to="/login">Go to login</Link>
          </>
        ) : (
          <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column' }}>
            <Alert type="error">{error}{error.includes('expired') && <> <Link to="/forgot-password">Get a new link</Link></>}</Alert>
            <label htmlFor="password">New password</label>
            <div className="pw-wrap">
              <input id="password" type={show ? 'text' : 'password'} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={8} autoFocus autoComplete="new-password" />
              <button type="button" className="pw-toggle" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button>
            </div>
            <div className="hint">At least 8 characters, with letters and numbers.</div>
            <label htmlFor="confirm">Type the new password again</label>
            <input id="confirm" type={show ? 'text' : 'password'} value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} required autoComplete="new-password" />
            <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Saving...' : 'Save new password'}</button>
          </form>
        )}
      </div>
    </AuthShell>
  )
}
