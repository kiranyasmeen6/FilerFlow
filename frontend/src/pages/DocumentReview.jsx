import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, fmtDate, fmtDateTime, fmtMoney, fmtSize } from '../api'
import { Alert, ConfidenceBadge, Panel, StatusBadge } from '../components/ui'

const FIELD_LABELS = {
  employer: 'Employer', employee_name: 'Employee name', employee_id: 'Employee ID', designation: 'Designation',
  cnic: 'CNIC', ntn: 'NTN', pay_period: 'Pay period', covers: 'Covers', tax_year: 'Tax year',
  bank_name: 'Bank', account_title: 'Account title', account_number: 'Account number', iban: 'IBAN',
  statement_period: 'Statement period', currency: 'Currency', opening_balance: 'Opening balance',
  closing_balance: 'Closing balance', transaction_count: 'Transactions found', total_credits: 'Total money in',
  total_debits: 'Total money out', balance_check: 'Balance check', issued_by: 'Issued by', date: 'Date',
  reference: 'Reference / consumer no.', section: 'Tax section', withholding_agent: 'Deducted by', period: 'Period',
}
const FIELD_ORDER = Object.keys(FIELD_LABELS)
const orderOf = (k) => (FIELD_ORDER.includes(k) ? FIELD_ORDER.indexOf(k) : 999)
const MONEY_FIELDS = new Set(['opening_balance', 'closing_balance', 'total_credits', 'total_debits'])
const TYPE_NAMES = {
  SALARY_SLIP: 'Salary slip / salary certificate', BANK_STATEMENT: 'Bank statement', TAX_CERTIFICATE: 'Withholding tax certificate',
  RECEIPT_BILL: 'Receipt, invoice or bill', OTHER: 'Other document',
}
const METHOD = {
  'pdf-text': 'Read from the PDF text', 'pdf-ocr': 'Scanned PDF read with OCR', 'pdf-mixed': 'PDF text + OCR',
  'image-ocr': 'Photo/scan read with OCR', docx: 'Read from Word file', xlsx: 'Read from Excel file', csv: 'Read from CSV file',
}

function Preview({ doc }) {
  const [url, setUrl] = useState(null)
  const [err, setErr] = useState('')
  const canShow = doc.mime_type.startsWith('image/') || doc.mime_type === 'application/pdf'
  useEffect(() => {
    let obj
    api(`/documents/${doc.document_id}/file`, { raw: true })
      .then((r) => r.blob())
      .then((b) => { obj = URL.createObjectURL(b); setUrl(obj) })
      .catch((e) => setErr(e.message))
    return () => obj && URL.revokeObjectURL(obj)
  }, [doc.document_id])
  if (err) return <Alert type="error">{err}</Alert>
  if (!url) return <p>Loading preview...</p>
  return (
    <div className="preview">
      {doc.mime_type.startsWith('image/') && doc.mime_type !== 'image/tiff' ? <a href={url} target="_blank" rel="noreferrer" title="Open full size"><img src={url} alt={doc.document_name} /></a> :
        doc.mime_type === 'application/pdf' ? <iframe src={url} title={doc.document_name} /> :
          <div className="empty">A preview is not available for this file type.</div>}
      <a className="btn btn-small" href={url} download={doc.document_name}>⬇ Download original{canShow ? '' : ' to view'}</a>
    </div>
  )
}

function RecordRow({ r, isBank, onChange, onError }) {
  const [edit, setEdit] = useState(false)
  const [form, setForm] = useState({})
  const start = () => { setForm({ record_date: r.record_date || '', description: r.description || '', amount: r.amount }); setEdit(true) }
  const save = async (body) => {
    try { await api(`/records/${r.record_id}`, { method: 'PATCH', body }); setEdit(false); onChange() }
    catch (e) { onError(e.message) }
  }
  const dir = r.extracted_data?.direction
  const rejected = r.verification_status === 'REJECTED'
  if (edit) {
    return (
      <tr className="editing">
        <td><input type="date" value={form.record_date} onChange={(e) => setForm({ ...form, record_date: e.target.value })} /></td>
        <td colSpan={isBank ? 2 : 1}><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></td>
        <td><input type="number" step="0.01" min="0" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></td>
        <td colSpan={3} className="actions">
          <button className="btn btn-small btn-primary" onClick={() => save({ ...form, record_date: form.record_date || null })}>Save</button>
          <button className="btn btn-small" onClick={() => setEdit(false)}>Cancel</button>
        </td>
      </tr>
    )
  }
  return (
    <tr className={rejected ? 'rejected' : r.verification_status === 'VERIFIED' ? 'verified' : ''}>
      <td>{fmtDate(r.record_date)}</td>
      <td>
        {r.description}
        {r.extracted_data?.tags?.length > 0 && <div>{r.extracted_data.tags.map((t) => <span key={t} className="tag">{t.replace(/_/g, ' ')}</span>)}</div>}
        {r.extracted_data?.edited_by_user && <span className="tag tag-blue">edited</span>}
        {r.extracted_data?.source === 'manual_entry' && <span className="tag tag-blue">added by you</span>}
      </td>
      {isBank && <td>{dir === 'CREDIT' ? <span className="in">Money in</span> : dir === 'DEBIT' ? <span className="out">Money out</span> : <span className="badge badge-amber">Unclear</span>}</td>}
      <td className="num">{fmtMoney(r.amount)}</td>
      <td><ConfidenceBadge value={r.extraction_confidence} /></td>
      <td>{r.verification_status === 'VERIFIED' ? <span className="badge badge-green">Correct</span> : rejected ? <span className="badge badge-grey">Not needed</span> : <span className="badge badge-amber">To check</span>}</td>
      <td className="actions">
        {r.verification_status !== 'VERIFIED' && !rejected && <button className="btn btn-small btn-ok" title="This value is correct" onClick={() => save({ verification_status: 'VERIFIED' })}>✓ Correct</button>}
        {!rejected && <button className="btn btn-small" onClick={start}>✎ Edit</button>}
        {r.verification_status === 'UNVERIFIED'
          ? <button className="btn btn-small btn-danger-outline" title="Ignore this value" onClick={() => save({ verification_status: 'REJECTED' })}>✗ Not needed</button>
          : <button className="btn btn-small" onClick={() => save({ verification_status: 'UNVERIFIED' })}>Undo</button>}
      </td>
    </tr>
  )
}

export default function DocumentReview() {
  const { documentId } = useParams()
  const [doc, setDoc] = useState(null)
  const [ws, setWs] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [adding, setAdding] = useState(false)
  const [newRec, setNewRec] = useState({ record_date: '', description: '', amount: '' })
  const [retype, setRetype] = useState('')
  const [checking, setChecking] = useState(false)

  const load = useCallback(async () => {
    try {
      const d = await api(`/documents/${documentId}`)
      setDoc(d)
      if (!ws || ws.workspace_id !== d.workspace_id) setWs(await api(`/workspaces/${d.workspace_id}`))
    } catch (e) { setError(e.message) }
  }, [documentId, ws])

  useEffect(() => { load() }, [documentId]) // eslint-disable-line react-hooks/exhaustive-deps
  const processing = doc && ['UPLOADED', 'PROCESSING'].includes(doc.processing_status)
  useEffect(() => {
    if (!processing) return
    const t = setInterval(load, 2000)
    return () => clearInterval(t)
  }, [processing, load])

  if (!doc) return error ? <Alert type="error">{error}</Alert> : <p>Loading...</p>

  const s = doc.extraction_summary || {}
  const isBank = doc.document_type === 'BANK_STATEMENT'
  const pending = doc.records.filter((r) => r.verification_status === 'UNVERIFIED').length
  const ledger = doc.ledger_entries[0]
  const lastCheck = doc.integrity_checks[0]

  const confirmAll = async () => {
    try { await api(`/documents/${documentId}/confirm-all`, { method: 'POST' }); setNotice('All values confirmed. This document is checked.'); load() }
    catch (e) { setError(e.message) }
  }
  const reprocess = async () => {
    if (!window.confirm('Read this document again? Values you added yourself are kept; other edits are replaced.')) return
    try {
      await api(`/documents/${documentId}/reprocess${retype ? `?document_type=${retype}` : ''}`, { method: 'POST' })
      setNotice(''); load()
    } catch (e) { setError(e.message) }
  }
  const addRecord = async (e) => {
    e.preventDefault()
    try {
      await api(`/documents/${documentId}/records`, { method: 'POST', body: { ...newRec, record_date: newRec.record_date || null } })
      setNewRec({ record_date: '', description: '', amount: '' }); setAdding(false); load()
    } catch (err) { setError(err.message) }
  }
  const verifyIntegrity = async () => {
    setChecking(true)
    try { await api(`/documents/${documentId}/verify-integrity`, { method: 'POST' }); load() }
    catch (e) { setError(e.message) } finally { setChecking(false) }
  }

  return (
    <>
      <div className="page-title">
        <h1>Check document values</h1>
        <span className="crumb"><Link to="/">My Tax Years</Link> › {ws && <Link to={`/tax-year/${ws.workspace_id}`}>Tax Year {ws.tax_year}</Link>} › {doc.document_name}</span>
      </div>
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      <Alert type="success" onClose={() => setNotice('')}>{notice}</Alert>

      <div className="doc-head">
        <div>
          <div className="doc-title">{doc.document_name}</div>
          <div className="muted">{TYPE_NAMES[doc.document_type] || 'Detecting type...'} · {fmtSize(doc.file_size)} · uploaded {fmtDateTime(doc.uploaded_at)}</div>
        </div>
        <StatusBadge status={doc.processing_status} />
      </div>

      <div className="review-grid">
        <Panel title="Your document" className="preview-panel"><Preview doc={doc} /></Panel>

        <div>
          {processing && <Panel title="Reading your document"><p><span className="spinner dark" /> FilerFlow is reading the document. This usually takes a few seconds; this page updates by itself.</p></Panel>}

          {doc.processing_status === 'FAILED' && (
            <Alert type="error"><b>We could not read this document.</b> {s.error} You can press <b>Read again</b> below, or add the values yourself.</Alert>
          )}

          {!processing && doc.processing_status !== 'FAILED' && (
            <Panel title="What FilerFlow found">
              <table className="kv">
                <tbody>
                  <tr><th>Document type</th><td>{TYPE_NAMES[s.used_type] || '-'}{s.auto_detected ? ' (detected automatically)' : ''}</td></tr>
                  <tr><th>How it was read</th><td>{METHOD[s.method] || s.method}{s.pages > 1 ? `, ${s.pages} pages` : ''} · reading quality <ConfidenceBadge value={s.ocr_confidence} /></td></tr>
                  {Object.entries(s.fields || {}).sort(([a], [b]) => orderOf(a) - orderOf(b)).map(([k, v]) => (
                    <tr key={k}><th>{FIELD_LABELS[k] || k.replace(/_/g, ' ')}</th><td>{MONEY_FIELDS.has(k) ? `Rs ${fmtMoney(v)}` : String(v)}</td></tr>
                  ))}
                </tbody>
              </table>
              {(s.warnings || []).map((w, i) => <Alert key={i} type="warn">{w}</Alert>)}
            </Panel>
          )}

          {!processing && (
            <Panel title={`Values (${doc.records.length})`} actions={
              <>
                <button className="btn btn-small" onClick={() => setAdding(!adding)}>+ Add a value</button>
                {pending > 0 && <button className="btn btn-small btn-primary" onClick={confirmAll}>✓ All correct ({pending})</button>}
              </>
            }>
              {pending > 0 && <p className="hint big">Compare each value with your document on the left. Press <b>✓ Correct</b>, <b>✎ Edit</b> to fix it, or <b>✗ Not needed</b> to ignore it.</p>}
              {pending === 0 && doc.records.length > 0 && <Alert type="success">All values are checked. You can go back and upload more documents.</Alert>}
              {adding && (
                <form className="add-form" onSubmit={addRecord}>
                  <input type="date" value={newRec.record_date} onChange={(e) => setNewRec({ ...newRec, record_date: e.target.value })} aria-label="Date" />
                  <input placeholder="Description, e.g. Income tax deducted" required value={newRec.description} onChange={(e) => setNewRec({ ...newRec, description: e.target.value })} />
                  <input type="number" step="0.01" min="0" placeholder="Amount (Rs)" required value={newRec.amount} onChange={(e) => setNewRec({ ...newRec, amount: e.target.value })} />
                  <button className="btn btn-primary btn-small">Add</button>
                </form>
              )}
              {doc.records.length === 0 ? <p className="empty">No values yet. Use <b>+ Add a value</b> to type them in.</p> : (
                <div className="table-wrap">
                  <table className="grid records">
                    <thead><tr><th>Date</th><th>Description</th>{isBank && <th>In / Out</th>}<th className="num">Amount (Rs)</th><th>Confidence</th><th>Status</th><th></th></tr></thead>
                    <tbody>
                      {doc.records.map((r) => <RecordRow key={r.record_id} r={r} isBank={isBank} onChange={load} onError={setError} />)}
                    </tbody>
                  </table>
                </div>
              )}
              <div className="reread">
                <span>Wrong document type or poor result? Read again as</span>
                <select value={retype} onChange={(e) => setRetype(e.target.value)}>
                  <option value="">same type</option>
                  {Object.entries(TYPE_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
                <button className="btn btn-small" onClick={reprocess}>↻ Read again</button>
              </div>
            </Panel>
          )}

          <Panel title="Document security">
            <table className="kv">
              <tbody>
                <tr><th>Encryption</th><td>AES-256-GCM, encrypted before storage</td></tr>
                <tr><th>SHA-256 fingerprint</th><td><code className="hash">{doc.original_file_hash}</code></td></tr>
                <tr><th>Blockchain record</th><td>{ledger?.ledger_status === 'RECORDED' ? `Recorded (${ledger.transaction_hash})` : 'Fingerprint saved; blockchain recording arrives in the next release'}</td></tr>
                <tr><th>Last integrity check</th><td>{lastCheck ? (
                  <>{lastCheck.verification_status === 'MATCH' ? <span className="badge badge-green">✓ Unchanged</span> : <span className="badge badge-red">✗ {lastCheck.verification_status}</span>} {fmtDateTime(lastCheck.checked_at)}
                    {lastCheck.failure_reason && <div className="muted">{lastCheck.failure_reason}</div>}</>
                ) : 'Not checked yet'}</td></tr>
              </tbody>
            </table>
            <button className="btn btn-small" onClick={verifyIntegrity} disabled={checking}>{checking ? 'Checking...' : '🔍 Check file is unchanged'}</button>
          </Panel>

          {s.text_excerpt && (
            <details className="raw-text">
              <summary>Show the text FilerFlow read from this document</summary>
              <pre>{s.text_excerpt}</pre>
            </details>
          )}
        </div>
      </div>
    </>
  )
}
