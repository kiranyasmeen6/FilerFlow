import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, fmtDate } from '../api'
import { useAuth } from '../auth'
import { Alert, Panel } from '../components/ui'
import { useLang } from '../i18n'

export default function Dashboard() {
  const { me } = useAuth()
  const { t } = useLang()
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
      <div className="page-title"><h1>{t('My Tax Years', 'میرے ٹیکس سال')}</h1><span className="crumb">{t('Home', 'ہوم')}</span></div>
      {workspaces && workspaces.length > 0 ? (
        <div className="next-action">
          <div className="next-action-label">{t('What to do now', 'اب کیا کرنا ہے')}</div>
          <div className="next-action-row">
            <span className="next-action-num">›</span>
            <span className="next-action-text">{t(`Continue with Tax Year ${workspaces[0].tax_year}.`, `ٹیکس سال ${workspaces[0].tax_year} پر کام جاری رکھیں۔`)}</span>
            <Link className="btn btn-primary btn-big" to={`/tax-year/${workspaces[0].workspace_id}`}>{t('Continue', 'جاری رکھیں')} ›</Link>
          </div>
        </div>
      ) : workspaces && (
        <div className="next-action">
          <div className="next-action-label">{t('What to do now', 'اب کیا کرنا ہے')}</div>
          <div className="next-action-row">
            <span className="next-action-num">1</span>
            <span className="next-action-text">{t('Choose the tax year below and press "Open tax year".', 'نیچے ٹیکس سال منتخب کریں اور "ٹیکس سال کھولیں" دبائیں۔')}</span>
          </div>
        </div>
      )}
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      {profileMissing && (
        <Alert type="info">{t('Your profile is not complete.', 'آپ کی پروفائل مکمل نہیں۔')} <Link to="/profile">{t('Add your CNIC/NTN and taxpayer category', 'اپنا شناختی کارڈ / NTN اور ٹیکس دہندہ کی قسم درج کریں')}</Link>{' '}
          {t('so your return can be prepared correctly.', 'تاکہ آپ کی ریٹرن درست تیار ہو سکے۔')}</Alert>
      )}

      <Panel title={t('Start a new tax year', 'نیا ٹیکس سال شروع کریں')}>
        {freeYears.length === 0 ? (
          <p>{t('You have opened all available tax years.', 'آپ تمام دستیاب ٹیکس سال کھول چکے ہیں۔')}</p>
        ) : (
          <div className="inline-form">
            <label htmlFor="year">{t('Tax year', 'ٹیکس سال')}</label>
            <select id="year" value={year} onChange={(e) => setYear(e.target.value)}>
              {freeYears.map((y) => (
                <option key={y.tax_year} value={y.tax_year}>{y.label}{y.is_current ? t('  (current)', '  (موجودہ)') : ''}</option>
              ))}
            </select>
            <button className="btn btn-primary" onClick={create} disabled={!year || busy}>{busy ? t('Opening...', 'کھل رہا ہے...') : t('Open tax year', 'ٹیکس سال کھولیں')}</button>
          </div>
        )}
        <p className="hint">{t('In Pakistan, a tax year runs from 1 July to 30 June. Tax Year 2026 = 1 July 2025 to 30 June 2026.', 'پاکستان میں ٹیکس سال یکم جولائی سے 30 جون تک ہوتا ہے۔ ٹیکس سال 2026 = یکم جولائی 2025 سے 30 جون 2026۔')}</p>
      </Panel>

      <Panel title={t('Your tax year workspaces', 'آپ کے ٹیکس سال')}>
        {workspaces === null ? <p>{t('Loading...', 'لوڈ ہو رہا ہے...')}</p> : workspaces.length === 0 ? (
          <p className="empty">{t('You have not opened a tax year yet. Choose a year above and press "Open tax year".', 'آپ نے ابھی کوئی ٹیکس سال نہیں کھولا۔ اوپر سال منتخب کریں اور "ٹیکس سال کھولیں" دبائیں۔')}</p>
        ) : (
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>{t('Tax year', 'ٹیکس سال')}</th><th>{t('Period', 'مدت')}</th><th>{t('Documents', 'دستاویزات')}</th><th>{t('Need checking', 'دیکھنے والی')}</th><th>{t('Checked', 'چیک شدہ')}</th><th>{t('Tax return', 'ٹیکس ریٹرن')}</th><th>{t('Opened on', 'کب کھولا')}</th><th></th></tr></thead>
              <tbody>
                {workspaces.map((w) => (
                  <tr key={w.workspace_id}>
                    <td><b>{w.tax_year}</b></td>
                    <td>{fmtDate(w.period_start)} – {fmtDate(w.period_end)}</td>
                    <td>{w.document_count}</td>
                    <td>{w.awaiting_review_count ? <span className="badge badge-amber">{w.awaiting_review_count}</span> : 0}</td>
                    <td>{w.reviewed_count}</td>
                    <td>{w.latest_return ? <Link to={`/return/${w.latest_return.return_id}`}>v{w.latest_return.version_number} {w.latest_return.return_status === 'VALIDATED' ? t('✓ Ready', '✓ تیار') : t('(draft)', '(مسودہ)')}</Link> : <span className="muted">{t('Not prepared', 'تیار نہیں')}</span>}</td>
                    <td>{fmtDate(w.created_at)}</td>
                    <td><Link className="btn btn-small btn-primary" to={`/tax-year/${w.workspace_id}`}>{t('Open', 'کھولیں')}</Link></td>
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
