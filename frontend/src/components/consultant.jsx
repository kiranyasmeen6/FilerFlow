import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtDate } from '../api'
import { Alert } from './ui'
import '../consultant.css'

export const STATE_TEXT = {
  DRAFT: ['Not submitted yet', 'grey'],
  SUBMITTED: ['Under review', 'blue'],
  CHANGES_REQUIRED: ['Changes needed', 'amber'],
  VERIFIED: ['Verified', 'green'],
  REJECTED: ['Not approved', 'red'],
  REVOKED: ['Badge withdrawn', 'red'],
}
export const DOC_TEXT = { PENDING: ['Waiting for check', 'grey'], ACCEPTED: ['Accepted ✓', 'green'], REJECTED: ['Rejected', 'red'] }

export function StateBadge({ status, map = STATE_TEXT }) {
  const [t, c] = map[status] || [status, 'grey']
  return <span className={`badge badge-${c}`}>{t}</span>
}

// The trust mark taxpayers look for. Shown only for consultants whose badge is active.
export function VerifiedBadge({ small }) {
  return (
    <span className={`verified-badge ${small ? 'small' : ''}`} title="Identity, qualification and licence checked by FilerFlow">
      <svg viewBox="0 0 24 24" width="1em" height="1em" aria-hidden="true">
        <path d="M12 1.5l2.6 2 3.2-.3 1 3.1 2.8 1.6-.9 3.1 1.2 3-2.6 1.9-.4 3.2-3.2.4L12 22.5l-2.6-2-3.2.3-1-3.1-2.8-1.6.9-3.1L2.1 10l2.6-1.9.4-3.2 3.2-.4z" fill="currentColor" />
        <path d="M7.5 12.3l3 3 6-6.3" stroke="#fff" strokeWidth="2.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      FilerFlow Verified
    </span>
  )
}

export const initials = (name = '') => name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('')

export function CheckResult({ result }) {
  const [t, c] = { pass: ['Passed', 'green'], warn: ['Check by hand', 'amber'], fail: ['Failed', 'red'] }[result] || [result, 'grey']
  return <span className={`badge badge-${c}`}>{t}</span>
}

// Opens an encrypted file through the API (with the login token) and shows it.
export function FilePreview({ path, mime, name, height = 420 }) {
  const [url, setUrl] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    let obj
    setUrl(null); setErr('')
    api(path, { raw: true }).then((r) => r.blob()).then((b) => { obj = URL.createObjectURL(b); setUrl(obj) }).catch((e) => setErr(e.message))
    return () => obj && URL.revokeObjectURL(obj)
  }, [path])
  if (err) return <Alert type="error">{err}</Alert>
  if (!url) return <p className="muted">Opening file...</p>
  return (
    <div className="cv-preview">
      {mime === 'application/pdf'
        ? <iframe src={url} title={name} style={{ height }} />
        : <a href={url} target="_blank" rel="noreferrer" title="Open full size"><img src={url} alt={name} style={{ maxHeight: height }} /></a>}
      <a className="btn btn-small" href={url} download={name}>⬇ Download</a>
    </div>
  )
}

export function ConsultantCard({ c }) {
  return (
    <Link to={`/consultants/${c.consultant_id}`} className="cv-card">
      <div className="cv-avatar">{initials(c.full_name)}</div>
      <div className="cv-card-body">
        <div className="cv-card-name">{c.full_name} {c.verified && <VerifiedBadge small />}</div>
        <div className="muted">{[c.highest_qualification, c.firm_name, c.city].filter(Boolean).join(' · ')}</div>
        <div className="small">{c.professional_body_label}{c.membership_number ? ` · No. ${c.membership_number}` : ''}{c.fbr_itp_number ? ` · FBR ITP ${c.fbr_itp_number}` : ''}</div>
        <div className="cv-tags">
          {c.years_experience != null && <span className="tag tag-blue">{c.years_experience} years experience</span>}
          {c.specialisations.slice(0, 4).map((s) => <span key={s} className="tag">{s}</span>)}
        </div>
      </div>
    </Link>
  )
}

// Full public profile, used by taxpayers and as the consultant's own preview.
export function PublicProfile({ p }) {
  return (
    <div className="cv-public">
      <div className="cv-public-head">
        <div className="cv-avatar big">{initials(p.full_name)}</div>
        <div>
          <h2>{p.full_name}</h2>
          <div className="muted">{[p.highest_qualification, p.firm_name, p.city].filter(Boolean).join(' · ')}</div>
          <div style={{ marginTop: '.4rem' }}>
            {p.verified ? <VerifiedBadge /> : <span className="badge badge-grey">{p.preview ? 'Preview: not verified yet' : 'Not verified'}</span>}
            <span className="cv-id">FilerFlow ID: <b>{p.verification_code}</b></span>
          </div>
        </div>
      </div>
      {p.verified && (
        <div className="cv-trust">
          <h3>What FilerFlow checked</h3>
          <ul>{p.checks_done.map((x) => <li key={x}>{x}</li>)}</ul>
          <div className="small">Verified on {fmtDate(p.verified_on)}{p.verified_until ? `, valid until ${fmtDate(p.verified_until)}` : ''}. Member since {fmtDate(p.member_since)}.</div>
        </div>
      )}
      <table className="cv-facts">
        <tbody>
          <tr><th>Professional body / licence</th><td>{p.professional_body_label || '-'}</td></tr>
          {p.membership_number && <tr><th>Membership / licence number</th><td>{p.membership_number}</td></tr>}
          {p.fbr_itp_number && <tr><th>FBR income tax practitioner no.</th><td>{p.fbr_itp_number}</td></tr>}
          <tr><th>Experience</th><td>{p.years_experience != null ? `${p.years_experience} years` : '-'}</td></tr>
          <tr><th>Areas of work</th><td>{p.specialisations.join(', ') || '-'}</td></tr>
          <tr><th>Languages</th><td>{p.languages.join(', ') || '-'}</td></tr>
          {p.office_address && <tr><th>Office</th><td>{p.office_address}</td></tr>}
        </tbody>
      </table>
      {p.bio && <p className="cv-bio">{p.bio}</p>}
      {p.verified_credentials.length > 0 && (<>
        <h3>Checked certificates and licences</h3>
        <table className="grid">
          <thead><tr><th>Document</th><th>Issued by</th><th>Number</th><th>Valid until</th></tr></thead>
          <tbody>{p.verified_credentials.map((c, i) => (
            <tr key={i}><td>{c.title || c.type_label}</td><td>{c.issued_by || '-'}</td><td>{c.reference_number || '-'}</td><td>{c.valid_until ? fmtDate(c.valid_until) : 'No expiry'}</td></tr>
          ))}</tbody>
        </table>
      </>)}
      {p.professional_body_website && (
        <p className="hint">Want to check yourself? Search the number above on the official website of the issuing body: <a href={p.professional_body_website} target="_blank" rel="noreferrer">{p.professional_body_website.replace('https://', '')}</a>.</p>
      )}
    </div>
  )
}
