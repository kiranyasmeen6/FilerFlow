import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { Alert, Panel } from '../components/ui'
import { ConsultantCard, PublicProfile, VerifiedBadge } from '../components/consultant'

function CheckId() {
  const [code, setCode] = useState('')
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  const check = async (e) => {
    e.preventDefault()
    setErr(''); setRes(null)
    try { setRes(await api(`/consultants/check/${encodeURIComponent(code.trim())}`)) } catch (x) { setErr(x.message) }
  }
  return (
    <Panel title="Check a consultant's FilerFlow ID">
      <p className="hint" style={{ marginTop: 0 }}>Someone says they are a FilerFlow consultant? Ask for their FilerFlow ID (it looks like FF-1A2B3C4D) and check it here before you share any document.</p>
      <form className="cv-checkid" onSubmit={check}>
        <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="FF-1A2B3C4D" required />
        <button className="btn btn-primary">Check</button>
      </form>
      <Alert type="error">{err}</Alert>
      {res && (
        <div style={{ marginTop: '.8rem' }}>
          <Alert type={res.verified ? 'success' : 'error'}>{res.message}</Alert>
          {res.verified && <Link to={`/consultants/${res.consultant.consultant_id}`}>Open {res.consultant.full_name}'s verified profile</Link>}
        </div>
      )}
    </Panel>
  )
}

export default function Consultants() {
  const [data, setData] = useState(null)
  const [q, setQ] = useState('')
  const [city, setCity] = useState('')
  const [spec, setSpec] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    const p = new URLSearchParams({ q, city, specialisation: spec })
    const t = setTimeout(() => api(`/consultants?${p}`).then(setData).catch((e) => setError(e.message)), 250)
    return () => clearTimeout(t)
  }, [q, city, spec])

  return (
    <>
      <div className="page-title"><h1>Verified Consultants</h1><span className="crumb">Home › Verified Consultants</span></div>
      <Alert type="error">{error}</Alert>
      <Panel title="How FilerFlow verifies consultants">
        <p style={{ marginTop: 0 }}>Every consultant with the <VerifiedBadge small /> badge has been checked by a FilerFlow administrator:</p>
        <ul className="cv-safety">
          <li>Identity checked against both sides of their CNIC and a photo of them holding it.</li>
          <li>Qualification certificate checked.</li>
          <li>Licence or membership (ICAP, ICMA, PIPFA, ACCA, FBR income tax practitioner or Bar Council) checked with the issuing body.</li>
          <li>Documents checked so they are not copied from another account. The badge expires when their licence does, and must be renewed.</li>
        </ul>
        <p className="hint">Stay safe: FilerFlow never asks you to send documents by WhatsApp or email. Share them only inside FilerFlow, and never share your IRIS password.</p>
      </Panel>
      <CheckId />
      <Panel title="Find a consultant">
        <div className="cv-filters">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, firm or qualification" />
          <select value={city} onChange={(e) => setCity(e.target.value)}>
            <option value="">All cities</option>
            {data?.cities.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select value={spec} onChange={(e) => setSpec(e.target.value)}>
            <option value="">All areas of work</option>
            {data?.specialisations.map((c) => <option key={c}>{c}</option>)}
          </select>
        </div>
        {!data ? <p className="muted">Loading...</p> : data.consultants.length === 0 ? <p className="empty">No verified consultants match yet.</p> : (
          <div className="cv-directory">{data.consultants.map((c) => <ConsultantCard key={c.consultant_id} c={c} />)}</div>
        )}
      </Panel>
    </>
  )
}

export function ConsultantPublicPage() {
  const { consultantId } = useParams()
  const [p, setP] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api(`/consultants/${consultantId}`).then(setP).catch((e) => setError(e.message)) }, [consultantId])
  return (
    <>
      <div className="page-title"><h1>Consultant profile</h1><span className="crumb"><Link to="/consultants">Verified Consultants</Link> › Profile</span></div>
      <Alert type="error">{error}</Alert>
      {p && <Panel><PublicProfile p={p} /></Panel>}
    </>
  )
}
