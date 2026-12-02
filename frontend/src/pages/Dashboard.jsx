import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, fmtDate } from '../api'
import { useAuth } from '../auth'
import { Alert, Panel, Steps } from '../components/ui'

export default function Dashboard() {
  const { me } = useAuth()
  const navigate = useNavigate()
  const [workspaces, setWorkspaces] = useState(null)
  const [years, setYears] = useState([])
  const [year, setYear] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try {
      const [ws, ys] = await Promise.all([api('/workspaces'), api('/workspaces/tax-years')])
      setWorkspaces(ws)
      setYears(ys)
      const free = ys.filter((y) => !y.has_workspace)
      setYear(String((free.find((y) => y.is_current) || free[0] || {}).tax_year || ''))
    } catch (e) { setError(e.message) }
  }
  useEffect(() => { load() }, [])

  const create = async () => {
    setBusy(true); setError('')
    try {
      const ws = await api('/workspaces', { method: 'POST', body: { tax_year: Number(year) } })
      navigate(`/tax-year/${ws.workspace_id}`)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const p = me.taxpayer_profile
  const profileMissing = !p?.taxpayer_identification_number || !p?.taxpayer_category
  const freeYears = years.filter((y) => !y.has_workspace)

  return (
    <>
      <div className="page-title"><h1>My Tax Years</h1><span className="crumb">Home</span></div>
      <Steps current={workspaces && workspaces.length ? 1 : 0} />
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      {profileMissing && (
        <Alert type="info">Your profile is not complete. <Link to="/profile">Add your CNIC/NTN and taxpayer category</Link> so
          your return can be prepared correctly.</Alert>
      )}

      <Panel title="Start a new tax year">
        {freeYears.length === 0 ? (
          <p>You have opened all available tax years.</p>
        ) : (
          <div className="inline-form">
            <label htmlFor="year">Tax year</label>
            <select id="year" value={year} onChange={(e) => setYear(e.target.value)}>
              {freeYears.map((y) => (
                <option key={y.tax_year} value={y.tax_year}>{y.label}{y.is_current ? '  (current)' : ''}</option>
              ))}
            </select>
            <button className="btn btn-primary" onClick={create} disabled={!year || busy}>{busy ? 'Opening...' : 'Open tax year'}</button>
          </div>
        )}
        <p className="hint">In Pakistan, a tax year runs from 1 July to 30 June. Tax Year 2026 = 1 July 2025 to 30 June 2026.</p>
      </Panel>

      <Panel title="Your tax year workspaces">
        {workspaces === null ? <p>Loading...</p> : workspaces.length === 0 ? (
          <p className="empty">You have not opened a tax year yet. Choose a year above and press <b>Open tax year</b>.</p>
        ) : (
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>Tax year</th><th>Period</th><th>Documents</th><th>Need checking</th><th>Checked</th><th>Opened on</th><th></th></tr></thead>
              <tbody>
                {workspaces.map((w) => (
                  <tr key={w.workspace_id}>
                    <td><b>{w.tax_year}</b></td>
                    <td>{fmtDate(w.period_start)} – {fmtDate(w.period_end)}</td>
                    <td>{w.document_count}</td>
                    <td>{w.awaiting_review_count ? <span className="badge badge-amber">{w.awaiting_review_count}</span> : 0}</td>
                    <td>{w.reviewed_count}</td>
                    <td>{fmtDate(w.created_at)}</td>
                    <td><Link className="btn btn-small btn-primary" to={`/tax-year/${w.workspace_id}`}>Open</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  )
}
