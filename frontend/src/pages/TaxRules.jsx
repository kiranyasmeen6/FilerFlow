// M4 Deterministic Tax Rules: the Admin types each year's slabs and rates from the Finance Act, presses
// "Check my rules", sends them for checking, and a second person (another Admin or a verified consultant)
// compares them with the official table and approves. Approved rules are never edited: a change is a new version.
import { useEffect, useState } from 'react'
import { api, fmtDate, fmtDateTime } from '../api'
import { useAuth } from '../auth'
import { Alert, FormRow, Panel } from '../components/ui'

const STATUS = {
  DRAFT: ['Draft (being typed)', 'grey'],
  SUBMITTED: ['Waiting for check', 'amber'],
  APPROVED: ['Approved (in use)', 'green'],
  RETIRED: ['Replaced by newer version', 'grey'],
}
export const RuleStatus = ({ status }) => {
  const [text, color] = STATUS[status] || [status, 'grey']
  return <span className={`badge badge-${color}`}>{text}</span>
}

const n = (v) => Number(String(v ?? '').replace(/,/g, ''))
const rs = (v) => (v === null || v === undefined || v === '' ? '' : Number(v).toLocaleString('en-PK'))
// rates are stored as fractions ("0.11"); people type percent ("11")
const toPct = (f) => (f === null || f === undefined || f === '' ? '' : String(+(Number(f) * 100).toFixed(4)))
const toFrac = (p) => (p === '' || p === null || p === undefined ? '' : String(+(n(p) / 100).toFixed(6)))

function toForm(r) {
  const rules = r.rules || {}
  return {
    slabs: (rules.slabs || []).map((s) => ({ to: s.to === null ? '' : String(s.to), rate: toPct(s.rate) })),
    surchargeOn: !!rules.surcharge,
    surchargeRate: rules.surcharge ? toPct(rules.surcharge.rate) : '9',
    surchargeAbove: rules.surcharge ? String(rules.surcharge.income_above) : '10000000',
    surchargeSection: rules.surcharge?.section || '4AB',
    medical: toPct(rules.medical_allowance_exempt_pct_of_basic ?? '0.10'),
    bank: toPct(rules.profit_on_debt_final_rate ?? '0.20'),
    share: rules.salaried_rates_min_salary_share ?? '0.75',
    source: r.source_reference || '',
    note: r.change_note || '',
    effective_from: r.effective_from,
    effective_to: r.effective_to,
  }
}

function toBody(f) {
  return {
    rules: {
      slabs: f.slabs.map((s) => ({ to: s.to === '' ? null : n(s.to), rate: toFrac(s.rate) })),
      surcharge: f.surchargeOn ? { rate: toFrac(f.surchargeRate), income_above: n(f.surchargeAbove), section: f.surchargeSection } : null,
      medical_allowance_exempt_pct_of_basic: toFrac(f.medical),
      profit_on_debt_final_rate: toFrac(f.bank),
      salaried_rates_min_salary_share: f.share,
    },
    source_reference: f.source,
    change_note: f.note,
    effective_from: f.effective_from,
    effective_to: f.effective_to,
  }
}

// "from" and "fixed" of each slab are worked out, exactly as the backend does, so only "to" and "rate" are typed
function workedOut(slabs) {
  let from = 0, fixed = 0, prev = null
  return slabs.map((s) => {
    if (prev) { fixed += (n(prev.to) - prev.from) * (n(prev.rate) / 100); from = n(prev.to) }
    const row = { ...s, from, fixed: Math.round(fixed) }
    prev = { ...s, from }
    return row
  })
}

function SlabTable({ slabs, editable, onChange }) {
  const rows = workedOut(slabs)
  const set = (i, k, v) => onChange(slabs.map((s, j) => (j === i ? { ...s, [k]: v } : s)))
  return (
    <div className="table-wrap">
      <table className="grid rules-table">
        <thead><tr><th>#</th><th className="num">Taxable income from (Rs)</th><th className="num">To (Rs)</th><th className="num">Rate on amount above "from"</th><th className="num">Fixed tax (Rs)</th>{editable && <th></th>}</tr></thead>
        <tbody>
          {rows.map((s, i) => {
            const last = i === rows.length - 1
            return (
              <tr key={i}>
                <td>{i + 1}</td>
                <td className="num">{rs(s.from)}</td>
                <td className="num">{editable
                  ? (last ? <span className="muted">and above</span>
                    : <input className="money-input" inputMode="numeric" value={s.to} onChange={(e) => set(i, 'to', e.target.value.replace(/[^0-9]/g, ''))} aria-label={`Slab ${i + 1} upper limit`} />)
                  : (s.to === '' ? 'and above' : rs(s.to))}</td>
                <td className="num">{editable
                  ? <><input className="rate-input" inputMode="decimal" value={s.rate} onChange={(e) => set(i, 'rate', e.target.value.replace(/[^0-9.]/g, ''))} aria-label={`Slab ${i + 1} rate`} /> %</>
                  : `${s.rate}%`}</td>
                <td className="num">{rs(s.fixed)}</td>
                {editable && <td className="actions">
                  {rows.length > 1 && <button type="button" className="btn btn-small btn-danger-outline" onClick={() => onChange(slabs.filter((_, j) => j !== i).map((x, j, arr) => (j === arr.length - 1 ? { ...x, to: '' } : x)))}>Remove</button>}
                </td>}
              </tr>
            )
          })}
        </tbody>
      </table>
      {editable && (
        <div className="rules-slab-actions">
          <button type="button" className="btn btn-small" onClick={() => {
            const lastFrom = rows[rows.length - 1].from
            const copy = slabs.slice(0, -1)
            copy.push({ ...slabs[slabs.length - 1], to: String(lastFrom + 1000000) })
            copy.push({ to: '', rate: slabs[slabs.length - 1].rate })
            onChange(copy)
          }}>+ Add a slab</button>
          <span className="hint">Type only the <b>To</b> amount and the <b>rate</b> of each slab. "From" and "Fixed tax" are worked out for you: compare the fixed tax with the Finance Act table to catch typing mistakes.</span>
        </div>
      )}
    </div>
  )
}

function CheckReport({ check }) {
  if (!check) return null
  return (
    <div className="rules-check">
      {check.errors.map((e) => <Alert key={e} type="error">{e}</Alert>)}
      {check.warnings.map((w) => <Alert key={w} type="warn">{w}</Alert>)}
      {check.ok && check.warnings.length === 0 && <Alert type="success">All checks passed.</Alert>}
      {check.samples.length > 0 && (
        <>
          <h3 className="sub-title">Sample results (tax on salary only, worked out by the real tax engine)</h3>
          <p className="hint">Compare a few of these with the Finance Act or FBR's tax calculator.{check.compared_with ? ` "Now" is ${check.compared_with}.` : ''}</p>
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th className="num">Taxable income</th><th className="num">Tax with these rules</th>{check.compared_with && <><th className="num">Tax now</th><th className="num">Change</th></>}</tr></thead>
              <tbody>{check.samples.map((s) => {
                const d = s.difference === null ? null : Number(s.difference)
                return (
                  <tr key={s.income}>
                    <td className="num">{rs(s.income)}</td><td className="num"><b>{rs(s.tax)}</b></td>
                    {check.compared_with && <><td className="num">{rs(s.current_tax)}</td>
                      <td className={`num ${d > 0 ? 'rules-up' : d < 0 ? 'rules-down' : ''}`}>{d === 0 ? 'same' : `${d > 0 ? '+' : ''}${rs(d)}`}</td></>}
                  </tr>
                )
              })}</tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

function RuleSetPage({ id, options, onBack, onChanged }) {
  const { me } = useAuth()
  const [r, setR] = useState(null)
  const [form, setForm] = useState(null)
  const [check, setCheck] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [note, setNote] = useState('')
  const [confirm, setConfirm] = useState(false)

  const show = (x) => { setR(x); setForm(toForm(x)); setCheck(x.check || null) }
  useEffect(() => { api(`/tax-rules/${id}`).then(show).catch((e) => setError(e.message)) }, [id])
  if (error && !r) return <Alert type="error">{error}</Alert>
  if (!r || !form) return <div className="page-loading">Loading...</div>

  const editable = r.status === 'DRAFT' && options.can_edit
  const enteredByMe = r.entered_by_ids.includes(me.user.user_id)
  const blockedSelf = options.needs_second_person && enteredByMe
  const f = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const run = async (fn, okMsg) => {
    setBusy(true); setError(''); setMsg('')
    try { await fn(); if (okMsg) setMsg(okMsg); onChanged() } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const save = () => api(`/tax-rules/${id}`, { method: 'PUT', body: toBody(form) }).then(show)

  return (
    <>
      <div className="form-toolbar">
        <button className="btn btn-small" onClick={onBack}>← All tax rules</button>
        <h2 style={{ margin: 0 }}>Tax Year {r.tax_year} · {r.category_label} · version {r.version}</h2>
        <RuleStatus status={r.status} />
      </div>
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      <Alert type="success" onClose={() => setMsg('')}>{msg}</Alert>
      {r.status === 'DRAFT' && r.checker_note && <Alert type="warn"><b>Sent back by the checker:</b> {r.checker_note}</Alert>}

      <Panel title="1. Where these rules come from">
        <div className="muted small" style={{ marginBottom: '.5rem' }}>
          Applies to income earned from <b>{fmtDate(r.effective_from)}</b> to <b>{fmtDate(r.effective_to)}</b> (Tax Year {r.tax_year}).
          Entered by {r.created_by || '—'} on {fmtDateTime(r.created_at)}
          {r.submitted_by && <> · sent for checking by {r.submitted_by} on {fmtDateTime(r.submitted_at)}</>}
          {r.approved_by && <> · approved by <b>{r.approved_by}</b> on {fmtDateTime(r.approved_at)}</>}
          {r.returns_using > 0 && <> · used by {r.returns_using} calculated return(s)</>}
        </div>
        {editable ? (
          <>
            <FormRow label="Official source" required hint="For example: Finance Act 2026, First Schedule, Part I, Division I (salaried individuals). Use only the official Finance Act or FBR documents.">
              <input value={form.source} onChange={f('source')} maxLength={500} />
            </FormRow>
            <FormRow label="What changed and why" hint="For example: new salaried slabs from the budget 2026-27.">
              <textarea rows={2} value={form.note} onChange={f('note')} maxLength={1000} />
            </FormRow>
          </>
        ) : (
          <>
            <p style={{ margin: '.2rem 0' }}><b>Source:</b> {r.source_reference || '—'}</p>
            {r.change_note && <p style={{ margin: '.2rem 0' }}><b>What changed:</b> {r.change_note}</p>}
            {r.status !== 'DRAFT' && r.checker_note && <p style={{ margin: '.2rem 0' }}><b>Checker's note:</b> {r.checker_note}</p>}
          </>
        )}
      </Panel>

      <Panel title="2. Tax slabs for salaried individuals">
        <SlabTable slabs={form.slabs} editable={editable} onChange={(slabs) => setForm({ ...form, slabs })} />
      </Panel>

      <Panel title="3. Other rates">
        {editable ? (
          <>
            <FormRow label="Surcharge on high incomes">
              <label className="check"><input type="checkbox" checked={form.surchargeOn} onChange={f('surchargeOn')} /> Salaried persons pay a surcharge this year</label>
            </FormRow>
            {form.surchargeOn && <>
              <FormRow label="Surcharge rate (% of tax)" required><span><input className="rate-input" value={form.surchargeRate} onChange={f('surchargeRate')} inputMode="decimal" /> %</span></FormRow>
              <FormRow label="When taxable income is above (Rs)" required><input className="money-input" value={form.surchargeAbove} onChange={f('surchargeAbove')} inputMode="numeric" /></FormRow>
              <FormRow label="Section"><input className="rate-input" value={form.surchargeSection} onChange={f('surchargeSection')} maxLength={10} /></FormRow>
            </>}
            <FormRow label="Medical allowance exempt up to (% of basic pay)" required hint="Second Schedule, Part I, clause (139)."><span><input className="rate-input" value={form.medical} onChange={f('medical')} inputMode="decimal" /> %</span></FormRow>
            <FormRow label="Final tax on bank profit (%)" required hint="Section 7B / 151, for persons on the Active Taxpayers List."><span><input className="rate-input" value={form.bank} onChange={f('bank')} inputMode="decimal" /> %</span></FormRow>
          </>
        ) : (
          <ul className="did-list">
            <li>Surcharge: {r.rules.surcharge ? `${toPct(r.rules.surcharge.rate)}% of tax when taxable income is above Rs ${rs(r.rules.surcharge.income_above)} (section ${r.rules.surcharge.section})` : 'none for salaried persons'}</li>
            <li>Medical allowance exempt up to {toPct(r.rules.medical_allowance_exempt_pct_of_basic)}% of basic pay</li>
            <li>Final tax on bank profit: {toPct(r.rules.profit_on_debt_final_rate)}%</li>
          </ul>
        )}
      </Panel>

      <Panel title="4. Check" actions={options.can_check && <button className="btn btn-small btn-primary" disabled={busy}
        onClick={() => run(async () => setCheck(await api(`/tax-rules/${id}/check`, { method: 'POST', body: editable ? toBody(form) : undefined })))}>Check my rules</button>}>
        {check ? <CheckReport check={check} /> : <p className="hint">Press "Check my rules" to test the values on this page and see sample results.</p>}
      </Panel>

      {editable && (
        <div className="form-actions rules-actions">
          <button className="btn" disabled={busy} onClick={() => run(save, 'Draft saved.')}>Save draft</button>
          <button className="btn btn-primary" disabled={busy} onClick={() => run(async () => { await save(); show(await api(`/tax-rules/${id}/submit`, { method: 'POST' })) },
            'Sent for checking. A different administrator or a verified tax consultant must now approve these rules.')}>Send for checking</button>
          <button className="btn btn-danger-outline" disabled={busy} onClick={() => run(async () => { await api(`/tax-rules/${id}`, { method: 'DELETE' }); onBack() })}>Delete this draft</button>
        </div>
      )}

      {r.status === 'SUBMITTED' && options.can_check && (
        <Panel title="5. Approve or send back">
          {blockedSelf ? (
            <Alert type="info">You entered these rules, so a different person must check them: another administrator or a verified tax consultant. A typing mistake here would change the tax of every taxpayer.</Alert>
          ) : (
            <>
              <p className="hint" style={{ marginTop: 0 }}>Open the official source, compare every slab, rate and fixed amount above with it, and check two or three sample results.</p>
              <FormRow label="Your note" hint="Required when sending back: say what is wrong.">
                <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
              </FormRow>
              <label className="check"><input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} /> I compared every slab and rate with the official source and they match.</label>
              <div className="form-actions rules-actions">
                <button className="btn btn-ok" disabled={busy || !confirm} onClick={() => run(async () => show(await api(`/tax-rules/${id}/approve`, { method: 'POST', body: { note, confirm } })),
                  'Approved. New tax calculations for this year use these rules from now on.')}>Approve</button>
                <button className="btn btn-danger-outline" disabled={busy} onClick={() => run(async () => show(await api(`/tax-rules/${id}/send-back`, { method: 'POST', body: { note } })), 'Sent back to the administrator.')}>Send back</button>
              </div>
            </>
          )}
        </Panel>
      )}
      {r.status === 'APPROVED' && <Alert type="info">Approved rules are never changed, so returns already calculated stay the same. To correct or update them, go back and press "Start new version" for Tax Year {r.tax_year}.</Alert>}
    </>
  )
}

export default function TaxRulesManager() {
  const [list, setList] = useState([])
  const [options, setOptions] = useState(null)
  const [open, setOpen] = useState(null)
  const [year, setYear] = useState('')
  const [error, setError] = useState('')

  const load = async () => {
    try {
      const [l, o] = await Promise.all([api('/tax-rules'), api('/tax-rules/options')])
      setList(l); setOptions(o)
      setYear((y) => y || String(Math.max(...o.years)))
    } catch (e) { setError(e.message) }
  }
  useEffect(() => { load() }, [])
  if (!options) return <><Alert type="error">{error}</Alert><div className="page-loading">Loading...</div></>
  if (open) return <RuleSetPage id={open} options={options} onBack={() => { setOpen(null); load() }} onChanged={load} />

  const start = async () => {
    setError('')
    try { const r = await api('/tax-rules', { method: 'POST', body: { tax_year: Number(year), category: 'SALARIED' } }); await load(); setOpen(r.rule_set_id) } catch (e) { setError(e.message) }
  }
  const years = [...new Set(list.map((r) => r.tax_year))].sort((a, b) => b - a)

  return (
    <Panel title="Tax rules (M4)">
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      <p className="hint" style={{ marginTop: 0 }}>
        Tax rules are data, not code. Each tax year has numbered versions. The tax engine always uses the newest <b>approved</b> version
        and saves which version it used with every return. {options.can_edit ? 'You type the slabs from the Finance Act; ' : 'The administrator types the slabs from the Finance Act; '}
        a different person {options.needs_second_person ? '(another administrator or a verified tax consultant) ' : ''}checks and approves them.
      </p>
      {options.waiting > 0 && options.can_check && <Alert type="warn">{options.waiting} rule set(s) waiting for a check.</Alert>}
      {options.can_edit && (
        <div className="inline-form rules-start">
          <label>Tax Year <select value={year} onChange={(e) => setYear(e.target.value)}>
            {options.years.slice().reverse().map((y) => <option key={y} value={y}>{y} (1 Jul {y - 1} to 30 Jun {y})</option>)}
          </select></label>
          <button className="btn btn-primary" onClick={start}>{list.some((r) => String(r.tax_year) === year) ? 'Start new version' : 'Enter rules for this year'}</button>
          <span className="hint">The new version starts as a copy of the newest rules, so you only type what changed.</span>
        </div>
      )}
      {years.length === 0 && <p className="empty">No tax rules yet.</p>}
      {years.map((y) => (
        <div key={y} className="rule-card">
          <h3>Tax Year {y}</h3>
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>Version</th><th>Status</th><th>Source</th><th>Entered by</th><th>Approved</th><th></th></tr></thead>
              <tbody>{list.filter((r) => r.tax_year === y).map((r) => (
                <tr key={r.rule_set_id}>
                  <td>v{r.version}</td><td><RuleStatus status={r.status} /></td>
                  <td className="small">{r.source_reference || <span className="muted">not written yet</span>}</td>
                  <td className="small">{r.created_by}</td>
                  <td className="small">{r.approved_by ? <>{r.approved_by}<div className="muted">{fmtDate(r.approved_at)}</div></> : '—'}</td>
                  <td className="actions"><button className="btn btn-small" onClick={() => setOpen(r.rule_set_id)}>
                    {r.status === 'DRAFT' && options.can_edit ? 'Continue' : r.status === 'SUBMITTED' && options.can_check ? 'Check' : 'View'}</button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </div>
      ))}
    </Panel>
  )
}
