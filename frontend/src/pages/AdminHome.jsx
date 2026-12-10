import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtDate, fmtDateTime } from '../api'
import { useAuth } from '../auth'
import { Alert, Panel } from '../components/ui'
import { ConsultantQueue } from './AdminConsultants'

export default function AdminHome() {
  const { me } = useAuth()
  const [stats, setStats] = useState(null)
  const [users, setUsers] = useState([])
  const [events, setEvents] = useState([])
  const [rules, setRules] = useState([])
  const [tab, setTab] = useState('users')
  const [error, setError] = useState('')

  const load = async () => {
    try {
      const [s, u, e, r] = await Promise.all([api('/admin/stats'), api('/admin/users'), api('/admin/audit-events'), api('/tax-rules')])
      setStats(s); setUsers(u); setEvents(e); setRules(r)
    } catch (err) { setError(err.message) }
  }
  useEffect(() => { load() }, [])

  const act = async (path, body) => {
    try { await api(path, { method: 'PUT', body }); load() } catch (err) { setError(err.message) }
  }

  return (
    <>
      <div className="page-title"><h1>Admin Dashboard</h1><span className="crumb">Home</span></div>
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      {stats && (
        <div className="tiles">
          {[['Taxpayers', stats.taxpayers], ['Consultants', stats.consultants], ['Verified consultants', stats.verified_consultants], ['Waiting verification', stats.pending_consultants], ['Tax year workspaces', stats.workspaces], ['Documents', stats.documents]].map(([l, v]) => (
            <div className="tile" key={l}><div className="tile-num">{v}</div><div className="tile-label">{l}</div></div>
          ))}
        </div>
      )}
      <div className="tabs">
        <button className={tab === 'users' ? 'active' : ''} onClick={() => setTab('users')}>Users</button>
        <button className={tab === 'consultants' ? 'active' : ''} onClick={() => setTab('consultants')}>Consultant verification{stats?.pending_consultants ? ` (${stats.pending_consultants})` : ''}</button>
        <button className={tab === 'audit' ? 'active' : ''} onClick={() => setTab('audit')}>Audit log</button>
        <button className={tab === 'rules' ? 'active' : ''} onClick={() => setTab('rules')}>Tax rules</button>
      </div>
      {tab === 'consultants' ? <ConsultantQueue /> : tab === 'users' ? (
        <Panel title="Users">
          <p className="hint">Administrators manage accounts but cannot open taxpayers' documents.</p>
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Consultant check</th><th>Joined</th><th></th></tr></thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.user_id}>
                    <td>{u.full_name}{u.professional_information && <div className="muted small">{u.professional_information}</div>}</td>
                    <td>{u.email}</td>
                    <td>{u.role}</td>
                    <td><span className={`badge badge-${u.account_status === 'ACTIVE' ? 'green' : 'red'}`}>{u.account_status}</span></td>
                    <td>{u.consultant_verification && <span className={`badge badge-${{ VERIFIED: 'green', PENDING: 'amber', REJECTED: 'red' }[u.consultant_verification]}`}>{u.consultant_verification}</span>}</td>
                    <td>{fmtDate(u.created_at)}</td>
                    <td className="actions">
                      {u.role === 'CONSULTANT' && <Link className="btn btn-small btn-ok" to={`/admin/consultants/${u.user_id}`}>Review documents</Link>}
                      {u.user_id !== me.user.user_id && (u.account_status === 'ACTIVE'
                        ? <button className="btn btn-small btn-danger-outline" onClick={() => act(`/admin/users/${u.user_id}/status`, { account_status: 'SUSPENDED' })}>Suspend</button>
                        : <button className="btn btn-small" onClick={() => act(`/admin/users/${u.user_id}/status`, { account_status: 'ACTIVE' })}>Activate</button>)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      ) : tab === 'rules' ? (
        <Panel title="Tax rules (salaried individuals)">
          <p className="hint">Rules are stored as versioned data for each tax year. The calculation always uses the latest approved version and records which version it used.</p>
          {rules.map((r) => (
            <div key={r.rule_set_id} className="rule-card">
              <h3>Tax Year {r.tax_year} · version {r.version} <span className={`badge badge-${r.status === 'APPROVED' ? 'green' : 'grey'}`}>{r.status}</span></h3>
              <div className="muted">Effective {fmtDate(r.effective_from)} to {fmtDate(r.effective_to)}. {r.source_reference}</div>
              <table className="grid" style={{ marginTop: '.5rem' }}>
                <thead><tr><th className="num">Taxable income from</th><th className="num">To</th><th className="num">Fixed tax</th><th className="num">Rate on amount above "from"</th></tr></thead>
                <tbody>{r.rules.slabs.map((s, i) => (
                  <tr key={i}><td className="num">{Number(s.from).toLocaleString()}</td><td className="num">{s.to === null ? 'and above' : Number(s.to).toLocaleString()}</td>
                    <td className="num">{Number(s.fixed).toLocaleString()}</td><td className="num">{(Number(s.rate) * 100).toFixed(0)}%</td></tr>))}</tbody>
              </table>
              <div className="hint">Surcharge: {r.rules.surcharge ? `${Number(r.rules.surcharge.rate) * 100}% of tax when taxable income is above ${Number(r.rules.surcharge.income_above).toLocaleString()}` : 'none for salaried persons'} ·
                Medical allowance exempt up to {Number(r.rules.medical_allowance_exempt_pct_of_basic) * 100}% of basic · Bank profit final tax {Number(r.rules.profit_on_debt_final_rate) * 100}%</div>
            </div>
          ))}
        </Panel>
      ) : (
        <Panel title="Latest 200 audit events">
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>When</th><th>Event</th><th>Entity</th><th>Details</th></tr></thead>
              <tbody>{events.map((e, i) => <tr key={i}><td>{fmtDateTime(e.occurred_at)}</td><td>{e.event_type}</td><td>{e.entity_type}</td><td>{e.event_description}</td></tr>)}</tbody>
            </table>
          </div>
        </Panel>
      )}
    </>
  )
}
