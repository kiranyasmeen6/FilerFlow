import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtDate } from '../api'
import { Alert, Panel } from '../components/ui'
import { StateBadge, VerifiedBadge } from '../components/consultant'

export default function ConsultantHome() {
  const [s, setS] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api('/consultant/verification').then(setS).catch((e) => setError(e.message)) }, [])

  const v = s?.verification
  return (
    <>
      <div className="page-title"><h1>Consultant Home</h1><span className="crumb">Home</span></div>
      <Alert type="error">{error}</Alert>
      {s && (
        <Panel title="Your verification" actions={<Link className="btn btn-small btn-primary" to="/verification">{v.status === 'VERIFIED' ? 'View or renew' : 'Open verification'}</Link>}>
          <p style={{ marginTop: 0 }}>Status: <StateBadge status={v.status} /> {s.badge_active && <VerifiedBadge small />}
            <span className="muted small" style={{ marginLeft: '.6rem' }}>FilerFlow ID: <b>{v.verification_code}</b></span></p>
          {v.status === 'DRAFT' && <Alert type="info">Taxpayers only see <b>verified</b> consultants. Add your CNIC, qualification and licence details and upload your certificates to get the <b>FilerFlow Verified</b> badge.</Alert>}
          {v.status === 'SUBMITTED' && <Alert type="info">Your documents are being checked by an administrator. You will see the result here.</Alert>}
          {v.status === 'CHANGES_REQUIRED' && <Alert type="info"><b>Changes needed:</b> {v.admin_note} <Link to="/verification">Update and submit again</Link>.</Alert>}
          {v.status === 'REJECTED' && <Alert type="error"><b>Not approved:</b> {v.admin_note}</Alert>}
          {v.status === 'REVOKED' && <Alert type="error"><b>Your badge was withdrawn:</b> {v.admin_note}</Alert>}
          {s.badge_active && <Alert type="success">You are verified until <b>{fmtDate(v.verified_until)}</b>. Give taxpayers your FilerFlow ID <b>{v.verification_code}</b> so they can confirm you in the app. <Link to={`/consultants/${s.public_profile.consultant_id}`}>See your public profile</Link>.</Alert>}
          {v.status === 'VERIFIED' && !s.badge_active && <Alert type="error">Your verification has expired. Upload your renewed licence and submit for renewal.</Alert>}
          {!['SUBMITTED', 'VERIFIED'].includes(v.status) && s.missing.length > 0 && (
            <div className="small muted">Still needed: {s.missing.slice(0, 5).join(', ')}{s.missing.length > 5 ? ` and ${s.missing.length - 5} more` : ''}.</div>
          )}
        </Panel>
      )}
      {s?.badge_active && (
        <Panel title="Check tax rules" actions={<Link className="btn btn-small" to="/tax-rules">Open tax rules</Link>}>
          <p style={{ margin: 0 }}>The administrator types each year's tax slabs from the Finance Act. As a verified consultant you can compare them with the official table and approve them, or send them back, before taxpayers use them.</p>
        </Panel>
      )}
      <Panel title="Client cases">
        <p className="empty">When taxpayers share their tax year with you, their cases will appear here. Only verified consultants can receive cases. Case review, comments and decisions are part of the next release.</p>
      </Panel>
    </>
  )
}
