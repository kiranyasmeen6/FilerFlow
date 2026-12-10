import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, fmtDate, fmtDateTime, fmtSize } from '../api'
import { Alert, Panel } from '../components/ui'
import { CheckResult, DOC_TEXT, FilePreview, STATE_TEXT, StateBadge, VerifiedBadge } from '../components/consultant'

// Tab inside the Admin Dashboard: the verification queue.
export function ConsultantQueue() {
  const [data, setData] = useState(null)
  const [filter, setFilter] = useState('SUBMITTED')
  const [error, setError] = useState('')
  useEffect(() => {
    api(`/admin/consultant-verifications${filter ? `?status=${filter}` : ''}`).then(setData).catch((e) => setError(e.message))
  }, [filter])
  return (
    <Panel title="Consultant verification">
      <Alert type="error">{error}</Alert>
      <p className="hint">Open each application, look at every document, confirm the licence number on the issuing body's own website, then decide. Only verified consultants are shown to taxpayers.</p>
      <div className="tabs" style={{ marginBottom: '.6rem' }}>
        {[['SUBMITTED', 'Waiting for review'], ['CHANGES_REQUIRED', 'Changes requested'], ['DRAFT', 'Not submitted'], ['VERIFIED', 'Verified'], ['REJECTED', 'Rejected'], ['REVOKED', 'Withdrawn'], ['', 'All']].map(([k, l]) => (
          <button key={k} className={filter === k ? 'active' : ''} onClick={() => setFilter(k)}>{l}{data && k ? ` (${data.counts[k] ?? 0})` : ''}</button>
        ))}
      </div>
      {data && (data.items.length === 0 ? <p className="empty">Nothing here.</p> : (
        <div className="table-wrap">
          <table className="grid">
            <thead><tr><th>Consultant</th><th>Body</th><th>City</th><th>Status</th><th>Documents</th><th>Submitted</th><th></th></tr></thead>
            <tbody>{data.items.map((x) => (
              <tr key={x.user_id}>
                <td><b>{x.full_name}</b> {x.badge_active && <VerifiedBadge small />}<div className="muted small">{x.email}</div></td>
                <td>{x.professional_body || '-'}</td>
                <td>{x.city || '-'}</td>
                <td><StateBadge status={x.status} />{x.failed_checks > 0 && <div><span className="badge badge-red">{x.failed_checks} failed check(s)</span></div>}</td>
                <td>{x.documents}{x.documents_pending > 0 && <span className="muted small"> ({x.documents_pending} to check)</span>}</td>
                <td>{x.submitted_at ? fmtDateTime(x.submitted_at) : '-'}{x.submission_count > 1 && <div className="muted small">submission {x.submission_count}</div>}</td>
                <td><Link className="btn btn-small btn-primary" to={`/admin/consultants/${x.user_id}`}>Review</Link></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      ))}
    </Panel>
  )
}

const BODY_FIELDS = [
  ['cnic', 'CNIC'], ['name_on_cnic', 'Name on CNIC'], ['date_of_birth', 'Date of birth'], ['mobile', 'Mobile'], ['city', 'City'],
  ['office_address', 'Office address'], ['firm_name', 'Firm'], ['highest_qualification', 'Highest qualification'],
  ['professional_body', 'Professional body'], ['membership_number', 'Membership / licence no.'], ['fbr_itp_number', 'FBR ITP no.'],
  ['ntn', 'NTN'], ['years_experience', 'Years of experience'], ['specialisations', 'Areas of work'], ['languages', 'Languages'], ['bio', 'About'],
]

export default function AdminConsultantReview() {
  const { userId } = useParams()
  const [d, setD] = useState(null)
  const [sel, setSel] = useState(null)
  const [docNote, setDocNote] = useState('')
  const [note, setNote] = useState('')
  const [checklist, setChecklist] = useState({})
  const [msg, setMsg] = useState(['', ''])

  const load = (x) => {
    setD(x)
    setChecklist(x.admin_checklist || {})
    if (!sel && x.verification.credentials.length) setSel(x.verification.credentials[0].credential_id)
  }
  useEffect(() => { api(`/admin/consultant-verifications/${userId}`).then(load).catch((e) => setMsg(['error', e.message])) }, [userId])
  if (!d) return msg[1] ? <Alert type="error">{msg[1]}</Alert> : <div className="page-loading">Loading...</div>

  const v = d.verification
  const cur = v.credentials.find((c) => c.credential_id === sel)
  const bodyLabel = d.options.professional_bodies[v.professional_body]
  const site = d.options.body_websites[v.professional_body]

  const reviewDoc = async (status) => {
    try {
      load(await api(`/admin/consultant-verifications/${userId}/credentials/${sel}`, { method: 'PUT', body: { review_status: status, review_note: docNote } }))
      setDocNote(''); setMsg(['success', `Document marked ${status.toLowerCase()}.`])
      const next = v.credentials.find((c) => c.review_status === 'PENDING' && c.credential_id !== sel)
      if (next) setSel(next.credential_id)
    } catch (err) { setMsg(['error', err.message]) }
  }
  const decide = async (decision) => {
    try {
      load(await api(`/admin/consultant-verifications/${userId}/decision`, { method: 'POST', body: { decision, note, checklist } }))
      setNote(''); setMsg(['success', `Decision saved: ${STATE_TEXT[decision][0]}. The consultant can see it now.`])
      window.scrollTo(0, 0)
    } catch (err) { setMsg(['error', err.message]) }
  }
  const show = (k, val) => (k === 'professional_body' ? bodyLabel : k === 'date_of_birth' ? fmtDate(val) : Array.isArray(val) ? val.join(', ') : val) || '-'

  return (
    <>
      <div className="page-title"><h1>Review consultant: {d.user.full_name}</h1><span className="crumb"><Link to="/">Admin Dashboard</Link> › Consultant verification</span></div>
      <Alert type={msg[0]} onClose={() => setMsg(['', ''])}>{msg[1]}</Alert>
      <div className="cv-status">
        <div className="grow">
          <b>Status:</b> <StateBadge status={v.status} /> {d.badge_active && <VerifiedBadge small />}
          <span className="muted small" style={{ marginLeft: '.6rem' }}>ID {v.verification_code} · {d.user.email} · joined {fmtDate(d.user.created_at)} · submission {v.submission_count || 0}</span>
          {v.verified_until && <div className="small muted">Badge valid until {fmtDate(v.verified_until)}</div>}
        </div>
      </div>

      <div className="cv-review">
        <div>
          <Panel title="Automatic checks">
            <table className="grid"><tbody>{d.checks.map((c) => (
              <tr key={c.key}><td>{c.label}{c.detail && <div className="muted small">{c.detail}</div>}</td><td><CheckResult result={c.result} /></td></tr>
            ))}</tbody></table>
          </Panel>
          <Panel title="Details given by the consultant">
            <table className="cv-facts"><tbody>{BODY_FIELDS.map(([k, l]) => <tr key={k}><th>{l}</th><td>{show(k, v[k])}</td></tr>)}</tbody></table>
            {site && <p className="hint">Check the number on the official register: <a href={site} target="_blank" rel="noreferrer">{site.replace('https://', '')}</a></p>}
          </Panel>
          <Panel title="History">
            {d.history.length === 0 ? <p className="empty">No events yet.</p> : (
              <table className="grid"><tbody>{d.history.map((e, i) => <tr key={i}><td className="small">{fmtDateTime(e.occurred_at)}</td><td className="small">{e.event_description}</td></tr>)}</tbody></table>
            )}
          </Panel>
        </div>

        <div>
          <Panel title={`Documents (${v.credentials.length})`}>
            {v.credentials.length === 0 && <p className="empty">The consultant has not uploaded any documents.</p>}
            {v.credentials.map((c) => (
              <div key={c.credential_id} className={`cv-doc ${sel === c.credential_id ? 'sel' : ''}`} onClick={() => setSel(c.credential_id)}>
                <div className="cv-doc-head"><b>{c.title || c.type_label}</b><StateBadge status={c.review_status} map={DOC_TEXT} /></div>
                <div className="small muted">{c.type_label}{c.issued_by ? ` · ${c.issued_by}` : ''}{c.reference_number ? ` · No. ${c.reference_number}` : ''}
                  {c.valid_until ? ` · valid until ${fmtDate(c.valid_until)}` : ''} {c.expired && <span className="badge badge-red">Expired</span>}</div>
                <div className="small muted">{c.document_name} · {fmtSize(c.file_size)} · SHA-256 {c.file_hash.slice(0, 12)}...</div>
                {c.review_note && <div className="small" style={{ color: 'var(--red)' }}>{c.review_note}</div>}
              </div>
            ))}
            {cur && (<>
              <FilePreview path={`/admin/consultant-verifications/${userId}/credentials/${cur.credential_id}/file`} mime={cur.mime_type} name={cur.document_name} />
              <div style={{ marginTop: '.6rem' }}>
                <input value={docNote} onChange={(e) => setDocNote(e.target.value)} placeholder="Note (required to reject), e.g. 'Image is blurred, number not readable'" />
                <div className="cv-decision">
                  <button className="btn btn-ok" onClick={() => reviewDoc('ACCEPTED')}>✓ Accept this document</button>
                  <button className="btn btn-danger-outline" onClick={() => reviewDoc('REJECTED')}>Reject this document</button>
                  {cur.review_status !== 'PENDING' && <button className="btn btn-small" onClick={() => reviewDoc('PENDING')}>Undo</button>}
                </div>
              </div>
            </>)}
          </Panel>

          <Panel title="Decision">
            <div className="cv-checklist">
              <p className="hint" style={{ marginTop: 0 }}>Tick what you have checked yourself. Items marked * are needed to verify.</p>
              {d.options.admin_checklist.map((c) => (
                <label key={c.key}><input type="checkbox" checked={!!checklist[c.key]} onChange={(e) => setChecklist({ ...checklist, [c.key]: e.target.checked })} />
                  <span>{c.label}{c.required && <span className="req"> *</span>}</span></label>
              ))}
            </div>
            <label className="form-label" htmlFor="note">Message to the consultant</label>
            <textarea id="note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Required for 'Ask for changes', 'Reject' and 'Withdraw badge'." />
            <div className="cv-decision">
              {v.status === 'SUBMITTED' && (<>
                <button className="btn btn-primary" onClick={() => decide('VERIFIED')}>✓ Verify consultant</button>
                <button className="btn" onClick={() => decide('CHANGES_REQUIRED')}>Ask for changes</button>
                <button className="btn btn-danger-outline" onClick={() => decide('REJECTED')}>Reject</button>
              </>)}
              {d.profile_status === 'VERIFIED' && <button className="btn btn-danger-outline" onClick={() => decide('REVOKED')}>Withdraw badge</button>}
              {v.status !== 'SUBMITTED' && d.profile_status !== 'VERIFIED' && <p className="muted">The consultant has not submitted an application to decide on.</p>}
            </div>
          </Panel>
        </div>
      </div>
    </>
  )
}
