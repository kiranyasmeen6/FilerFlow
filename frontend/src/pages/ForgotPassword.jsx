import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Alert } from '../components/ui'
import AuthShell from './AuthShell'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError(''); setBusy(true)
    try { setResult(await api('/auth/forgot-password', { method: 'POST', body: { email } })) }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <AuthShell>
      <div className="auth-card-head">Forgot your password?</div>
      <form className="auth-form" onSubmit={submit}>
        <Alert type="error">{error}</Alert>
        {result ? (
          <>
            <Alert type="success">{result.message}</Alert>
            {result.demo_reset_link && (
              <div className="demo-link">
                <b>Demo mode:</b> email is not set up on this server, so here is your reset link:
                <a className="btn btn-primary btn-block" href={result.demo_reset_link}>Choose a new password</a>
              </div>
            )}
            {!result.demo_reset_link && <p className="hint big">Check your inbox (and the spam folder) and open the link in the email.</p>}
          </>
        ) : (
          <>
            <p className="hint big">Enter the email you registered with. We will send you a link to choose a new password.</p>
            <label htmlFor="email">Email</label>
            <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus autoComplete="email" />
            <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Please wait...' : 'Send reset link'}</button>
          </>
        )}
        <div className="auth-switch"><Link to="/login">← Back to login</Link></div>
      </form>
    </AuthShell>
  )
}
