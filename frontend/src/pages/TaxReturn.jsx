import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, fmtDateTime } from '../api'
import { Alert, Panel, Steps } from '../components/ui'
import { IrisMenu, IrisPage, PAGE_ORDER, normaliseForm, pageTitle } from '../components/IrisForm'
import { StepNav, useLang } from '../i18n'

const rs = (v) => (v === null || v === undefined || v === '' ? '0' : Number(v).toLocaleString('en-PK', { maximumFractionDigits: 0 }))
const num = (v) => Number(String(v ?? '').replace(/,/g, '')) || 0

const STATUS = { DRAFT: ['Draft: issues to fix', 'amber'], VALIDATED: ['Ready for IRIS', 'green'] }

export function ReturnStatusBadge({ status }) {
  const [t, c] = STATUS[status] || [status, 'grey']
  return <span className={`badge badge-${c}`}>{t}</span>
}

export function MoneyInput({ value, onChange, id }) {
  const [focus, setFocus] = useState(false)
  return (
    <div className="money-input">
      <span>Rs</span>
      <input id={id} inputMode="decimal" value={focus ? (num(value) === 0 ? '' : String(num(value))) : rs(value)}
        onFocus={(e) => { const el = e.target; setFocus(true); setTimeout(() => el.select(), 0) }} onBlur={() => setFocus(false)}
        onChange={(e) => onChange(e.target.value.replace(/[^0-9.]/g, ''))} placeholder="0" />
    </div>
  )
}

function Field({ f, value, onChange, sources, changed }) {
  const id = `f_${f.key}`
  const src = sources?.[f.key]
  const suggested = src ? src.reduce((a, s) => a + num(s.amount), 0) : null
  return (
    <div className="form-row ret-row">
      <label className="form-label" htmlFor={id}>
        {f.code && <span className="code-chip">{f.code}</span>}{f.label}
        {changed && <span className="badge badge-blue changed-tag">changed by you</span>}
      </label>
      <div className="form-field">
        {f.type === 'money' && <MoneyInput id={id} value={value} onChange={onChange} />}
        {f.type === 'text' && <input id={id} value={value} onChange={(e) => onChange(e.target.value)} />}
        {f.type === 'int' && (
          <select id={id} value={value} onChange={(e) => onChange(Number(e.target.value))} style={{ maxWidth: 120 }}>
            {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        )}
        {f.type === 'choice' && (
          <select id={id} value={value || 'expenses'} onChange={(e) => onChange(e.target.value)} style={{ maxWidth: 360 }}>
            <option value="expenses">Household expenses (7087)</option>
            <option value="cash">Cash in hand on 30 June (7012)</option>
          </select>
        )}
        {f.type === 'bool' && (
          <label className="check"><input id={id} type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} /> Yes</label>
        )}
        {f.help && f.type !== 'choice' && <div className="hint">{f.help}</div>}
        {src && (
          <div className="from-docs">
            From your documents: {src.map((s, i) => (
              <span key={i}>{i > 0 && ', '}
                {s.document_id ? <Link to={`/document/${s.document_id}`}>{s.document_name}</Link> : s.document_name} (Rs {rs(s.amount)})
              </span>))}
            {f.type === 'money' && Math.round(suggested) !== Math.round(num(value)) && (
              <button type="button" className="link-btn" onClick={() => onChange(String(suggested))}>Use Rs {rs(suggested)}</button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

function Issues({ issues }) {
  if (!issues?.length) return <Alert type="success">All checks passed. The unreconciled amount is zero and the return can be entered in IRIS.</Alert>
  return (
    <ul className="issues">
      {issues.map((x, i) => (
        <li key={i} className={`issue issue-${x.level}`}>
          <b>{x.level === 'error' ? 'Must fix' : x.level === 'warning' ? 'Please check' : 'Note'}:</b> {x.message}
        </li>
      ))}
    </ul>
  )
}

// What FilerFlow changed to make the unreconciled amount 0, like a tax consultant would, and why.
export function AutoBalance({ adjustments, onSurplusTo, surplusTo, onTurnOff }) {
  const { t } = useLang()
  if (!adjustments?.length) return null
  return (
    <div className="auto-balance">
      <div className="auto-balance-head">⚖ {t('FilerFlow balanced your wealth statement', 'فائلر فلو نے آپ کا ویلتھ اسٹیٹمنٹ برابر کر دیا')}</div>
      <ul>
        {adjustments.map((a) => (
          <li key={a.code}>
            <b>Rs {rs(a.amount)}</b> {t('added to', 'شامل کیے گئے:')} <b>{a.label}</b> <span className="code-chip">{a.code}</span>
            <div className="hint">{a.reason}</div>
          </li>
        ))}
      </ul>
      {(onSurplusTo || onTurnOff) && (
        <div className="auto-balance-actions">
          {onSurplusTo && adjustments.some((a) => ['7087', '7012'].includes(a.code)) && (
            surplusTo === 'cash'
              ? <button type="button" className="btn btn-small" onClick={() => onSurplusTo('expenses')}>{t('Put it in household expenses instead', 'اس کے بجائے گھریلو اخراجات میں ڈالیں')}</button>
              : <button type="button" className="btn btn-small" onClick={() => onSurplusTo('cash')}>{t('I saved this money: put it in cash in hand', 'یہ رقم میں نے بچائی: نقد رقم میں ڈالیں')}</button>
          )}
          {onTurnOff && <button type="button" className="btn btn-small" onClick={onTurnOff}>{t('Turn off automatic balancing', 'خودکار برابری بند کریں')}</button>}
        </div>
      )}
    </div>
  )
}

export function Reconciliation({ r }) {
  if (!r) return null
  const un = num(r.unreconciled)
  return (
    <table className="grid recon">
      <tbody>
        <tr><td>Net assets at end of last year <span className="code-chip">703002</span></td><td className="num">{rs(r.previous_net_assets)}</td></tr>
        <tr className="sub-head"><td>Add: inflows <span className="code-chip">7049</span></td><td className="num">{rs(r.inflows)}</td></tr>
        {r.inflow_lines.filter((l) => num(l.amount)).map((l) => <tr key={l.label} className="sub"><td>{l.code && <span className="code-chip">{l.code}</span>}{l.label}</td><td className="num">{rs(l.amount)}</td></tr>)}
        <tr className="sub-head"><td>Less: outflows <span className="code-chip">7099</span></td><td className="num">({rs(r.outflows)})</td></tr>
        {r.outflow_lines.filter((l) => num(l.amount)).map((l) => <tr key={l.label} className="sub"><td>{l.code && <span className="code-chip">{l.code}</span>}{l.label}</td><td className="num">({rs(l.amount)})</td></tr>)}
        <tr className="total"><td>Net assets you should have now</td><td className="num">{rs(r.expected_net_assets)}</td></tr>
        <tr><td>Net assets in your wealth statement <span className="code-chip">703001</span></td><td className="num">{rs(r.net_assets)}</td></tr>
        <tr className={`total ${un === 0 ? 'ok' : 'bad'}`}><td>Unreconciled amount <span className="code-chip">703000</span></td><td className="num">{rs(un)}</td></tr>
      </tbody>
    </table>
  )
}

export default function TaxReturn() {
  const { workspaceId } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [inputs, setInputs] = useState(null)
  const [result, setResult] = useState(null)
  const [tab, setTab] = useState('salary')
  const [showBreakdown, setShowBreakdown] = useState(false)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [manual, setManual] = useState([])
  const timer = useRef(null)
  const topRef = useRef(null)
  const { t } = useLang()

  const load = useCallback(async () => {
    try {
      const d = await api(`/workspaces/${workspaceId}/return`)
      setData(d); setInputs(d.inputs); setManual(d.manual || []); setDirty(false)
    } catch (e) { setError(e.message) }
  }, [workspaceId])
  useEffect(() => { load() }, [load])

  // live calculation while typing (nothing is saved)
  useEffect(() => {
    if (!inputs || !data?.rules) return
    clearTimeout(timer.current)
    timer.current = setTimeout(async () => {
      try { setResult(await api(`/workspaces/${workspaceId}/return/preview`, { method: 'POST', body: inputs })) }
      catch (e) { setError(e.message) }
    }, 350)
    return () => clearTimeout(timer.current)
  }, [inputs, data, workspaceId])

  const set = (k) => (v) => {
    setInputs((p) => ({ ...p, [k]: v })); setDirty(true)
    setManual((m) => (m.includes(k) ? m : [...m, k]))
  }
  const body = () => ({ ...inputs, _manual: manual })

  const save = async () => {
    setBusy(true); setError('')
    try { await api(`/workspaces/${workspaceId}/return/draft`, { method: 'PUT', body: body() }); setDirty(false); setMsg('Your values are saved.') }
    catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const refill = async () => {
    if (manual.length && !window.confirm(`Replace the ${manual.length} value(s) you changed with the values from your documents?`)) return
    setBusy(true)
    try {
      await api(`/workspaces/${workspaceId}/return/draft`, { method: 'PUT', body: { ...inputs, _manual: [] } })
      await load(); setMsg('All values now come from your documents again.')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const calculate = async () => {
    setBusy(true); setError('')
    try {
      const r = await api(`/workspaces/${workspaceId}/return/calculate`, { method: 'POST', body: body() })
      navigate(`/return/${r.return_id}`)
    } catch (e) { setError(e.message); setBusy(false) }
  }

  if (!data || !inputs) return <>{error ? <Alert type="error">{error}</Alert> : <p>Loading...</p>}</>
  const ws = data.workspace
  const s = result?.summary
  const section = data.sections.find((x) => x.id === tab)
  const marks = result ? {
    reconciliation: num(s.unreconciled) !== 0 || (result.reconciliation.adjustments || []).some((a) => a.code === '7037'),
    salary: result.issues.some((x) => ['NO_SALARY', 'NO_EMPLOYER'].includes(x.code)),
  } : {}
  const pages = normaliseForm(result?.form)
  const irisPage = pages.find((p) => p.id === tab)
  const [group, title] = pageTitle(tab)
  const fields = section ? section.fields : []
  const mainFields = fields.filter((f) => !f.label.startsWith('of which'))
  const breakdown = fields.filter((f) => f.label.startsWith('of which'))
  const pi = PAGE_ORDER.indexOf(tab)
  const goPage = (id) => { setTab(id); setTimeout(() => topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 0) }
  const nextTitle = pi >= 0 && pi < PAGE_ORDER.length - 1 ? pageTitle(PAGE_ORDER[pi + 1])[1] : ''

  return (
    <>
      <div className="page-title">
        <h1>{t('Return of Income u/s 114(1): Tax Year', 'گوشوارہ آمدن دفعہ 114(1): ٹیکس سال')} {ws.tax_year}</h1>
        <span className="crumb"><Link to="/">{t('My Tax Years', 'میرے ٹیکس سال')}</Link> › <Link to={`/tax-year/${ws.workspace_id}`}>{t('Tax Year', 'ٹیکس سال')} {ws.tax_year}</Link> › {t('Tax return', 'ٹیکس ریٹرن')}</span>
      </div>
      <Steps current={2} />
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      <Alert type="success" onClose={() => setMsg('')}>{msg}</Alert>
      {!data.rules && <Alert type="error">{data.prefill.notes[0]}</Alert>}
      {data.prefill.notes.filter((n) => data.rules || n !== data.prefill.notes[0]).map((n) => <Alert key={n} type="info">{n}</Alert>)}

      <Alert type="info">{t('This page follows the same menu as IRIS. Values are filled in from your documents and your answers. Change something only if it is wrong. Anything you change is marked "changed by you". Use Next at the bottom to go page by page.',
        'یہ صفحہ IRIS کے مینو جیسا ہے۔ رقوم آپ کی دستاویزات اور جوابات سے بھری گئی ہیں۔ صرف غلط رقم تبدیل کریں۔ آپ کی تبدیل کی ہوئی رقم پر "changed by you" لکھا ہوگا۔ صفحہ بہ صفحہ آگے جانے کے لیے نیچے "اگلا" دبائیں۔')}</Alert>
      {data.prefill.unsure_documents?.length > 0 && (
        <Alert type="info">FilerFlow used every value it read, but was unsure about some values in:{' '}
          {data.prefill.unsure_documents.map((d, i) => (
            <span key={d.document_id}>{i > 0 && ', '}<Link to={`/document/${d.document_id}`}>{d.document_name}</Link>{d.problems?.length ? ` (${d.problems[0]})` : ''}</span>
          ))}. You can look at them if you want.</Alert>
      )}
      {s && (
        <div className="ret-summary">
          <div><span>{t('Taxable income', 'قابلِ ٹیکس آمدن')} (9100)</span><b>Rs {rs(s.taxable_income)}</b></div>
          <div><span>{t('Tax chargeable', 'قابلِ ادا ٹیکس')} (9200)</span><b>Rs {rs(s.tax_chargeable)}</b></div>
          <div><span>{t('Tax already paid', 'پہلے سے ادا شدہ ٹیکس')} (9201)</span><b>Rs {rs(s.tax_paid)}</b></div>
          <div className={num(s.balance) > 0 ? 'pay' : 'refund'}><span>{s.balance_text}</span><b>Rs {rs(Math.abs(num(s.balance)))}</b></div>
          <div className={num(s.unreconciled) === 0 ? 'ok' : 'bad'}><span>{t('Unreconciled', 'غیر مطابقت')} (703000)</span><b>Rs {rs(s.unreconciled)}</b></div>
        </div>
      )}

      <div className="iris2-layout" ref={topRef}>
        <IrisMenu current={tab} onSelect={setTab} marks={marks} />
        <div className="iris2-main">
          <div className="iris2-crumb">{group} › <b>{title}</b></div>
          {section && (
            <Panel title={`${t('Fill in', 'پُر کریں')}: ${section.title}`}>
              <p className="hint" style={{ marginTop: 0 }}>{section.intro}</p>
              {mainFields.map((f) => (
                <Field key={f.key} f={f} value={inputs[f.key]} onChange={set(f.key)} sources={data.prefill.sources} changed={manual.includes(f.key)} />
              ))}
              {breakdown.length > 0 && (
                <>
                  <button type="button" className="link-btn" onClick={() => setShowBreakdown((x) => !x)}>
                    {showBreakdown ? '▾' : '▸'} {t('Break down household expenses (optional, all go into 7087)', 'گھریلو اخراجات کی تفصیل (اختیاری، سب 7087 میں جاتے ہیں)')}
                  </button>
                  {showBreakdown && breakdown.map((f) => (
                    <Field key={f.key} f={f} value={inputs[f.key]} onChange={set(f.key)} sources={data.prefill.sources} changed={manual.includes(f.key)} />
                  ))}
                </>
              )}
            </Panel>
          )}
          {irisPage && (
            <Panel title={`${t('As it will look in IRIS', 'IRIS میں یہ ایسا نظر آئے گا')}: ${title}`}>
              <IrisPage page={irisPage} />
            </Panel>
          )}
          {tab === 'computations' && result && (
            <Panel title={t('How your tax is calculated', 'آپ کے ٹیکس کا حساب')}>
              <div className="table-wrap">
                <table className="grid">
                  <thead><tr><th>Code</th><th>Step</th><th>Working</th><th className="num">Amount (Rs)</th></tr></thead>
                  <tbody>
                    {result.steps.map((st, i) => (
                      <tr key={i} className={st.code && ['9100', '9200', '1000'].includes(st.code) ? 'strong' : ''}>
                        <td>{st.code && <span className="code-chip">{st.code}</span>}</td><td>{st.label}</td>
                        <td className="muted">{st.detail}</td><td className="num">{rs(st.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="hint">Rules used: Tax Year {ws.tax_year}, version {result.rule_set.version}. {result.rule_set.source_reference}</p>
            </Panel>
          )}
          {tab === 'reconciliation' && result && (
            <Panel title={t('Working: does it balance?', 'کیا حساب برابر ہے؟')}>
              <p className="hint" style={{ marginTop: 0 }}>{result.reconciliation.formula}. The unreconciled amount must be 0.</p>
              <AutoBalance adjustments={result.reconciliation.adjustments} surplusTo={inputs.surplus_to}
                onSurplusTo={(v) => set('surplus_to')(v)} onTurnOff={() => set('auto_reconcile')(false)} />
              <Reconciliation r={result.reconciliation} />
              {num(s.unreconciled) !== 0 && !inputs.auto_reconcile && (
                <p className="hint">{t('Tick "Let FilerFlow balance the wealth statement for me" above and FilerFlow will balance this like a tax consultant would.', 'اوپر "Let FilerFlow balance the wealth statement for me" پر نشان لگائیں، فائلر فلو کسی ٹیکس کنسلٹنٹ کی طرح اسے خود برابر کر دے گا۔')}</p>
              )}
            </Panel>
          )}
          <StepNav
            onBack={pi > 0 ? () => goPage(PAGE_ORDER[pi - 1]) : null}
            onNext={pi < PAGE_ORDER.length - 1 ? () => goPage(PAGE_ORDER[pi + 1]) : calculate}
            nextLabel={pi < PAGE_ORDER.length - 1 ? `${t('Next', 'اگلا')}: ${nextTitle}` : (busy ? t('Working...', 'کام جاری ہے...') : t('Calculate and prepare Form 114(1)', 'حساب لگائیں اور فارم 114(1) تیار کریں'))}
            nextDisabled={pi === PAGE_ORDER.length - 1 && !data.rules} busy={busy}
            info={t(`Page ${pi + 1} of ${PAGE_ORDER.length}`, `صفحہ ${pi + 1} از ${PAGE_ORDER.length}`)} />
        </div>
      </div>

      {result && <Panel title={t('Checks before filing', 'فائل کرنے سے پہلے جانچ')}><Issues issues={result.issues} /></Panel>}

      <div className="ret-actions">
        <button className="btn" onClick={save} disabled={busy}>{dirty ? t('Save my values', 'میری رقوم محفوظ کریں') : t('Saved', 'محفوظ ہے')}</button>
        <button className="btn" onClick={refill} disabled={busy}>{t('Use document values again', 'دستاویزات والی رقوم دوبارہ استعمال کریں')}</button>
        <button className="btn btn-primary" onClick={calculate} disabled={busy || !data.rules}>
          {busy ? t('Working...', 'کام جاری ہے...') : t('Calculate and prepare Form 114(1) ›', 'حساب لگائیں اور فارم 114(1) تیار کریں ›')}
        </button>
      </div>

      {data.versions.length > 0 && (
        <Panel title={t('Prepared versions', 'تیار شدہ ورژن')}>
          <p className="hint">Each calculation is saved as a new version. Older versions are never changed.</p>
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>Version</th><th>Status</th><th className="num">Tax chargeable</th><th className="num">Payable / (refund)</th><th className="num">Unreconciled</th><th>Prepared</th><th></th></tr></thead>
              <tbody>
                {data.versions.map((v) => (
                  <tr key={v.return_id}>
                    <td>v{v.version_number}</td><td><ReturnStatusBadge status={v.return_status} /></td>
                    <td className="num">{rs(v.tax_chargeable)}</td><td className="num">{rs(v.balance_payable)}</td>
                    <td className="num">{rs(v.unreconciled_amount)}</td><td>{fmtDateTime(v.created_at)}</td>
                    <td className="actions"><Link className="btn btn-small" to={`/return/${v.return_id}`}>View Form 114(1)</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </>
  )
}
