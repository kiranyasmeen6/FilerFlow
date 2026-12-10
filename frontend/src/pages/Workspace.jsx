import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { Alert, Panel, StatusBadge } from '../components/ui'
import { ReturnStatusBadge } from './TaxReturn'
import Questions from '../components/Questions'
import { useLang } from '../i18n'

const rs = (v) => Number(v || 0).toLocaleString('en-PK', { maximumFractionDigits: 0 })

const TYPE_SHORT = {
  AUTO: 'Detecting...', SALARY_SLIP: 'Salary slip / certificate', BANK_STATEMENT: 'Bank statement',
  TAX_CERTIFICATE: 'Tax certificate', RECEIPT_BILL: 'Receipt / bill', OTHER: 'Other',
}

export default function Workspace() {
  const { workspaceId } = useParams()
  const [ws, setWs] = useState(null)
  const [docs, setDocs] = useState([])
  const [types, setTypes] = useState({ types: {}, accept: '', max_upload_mb: 10 })
  const docType = 'AUTO' // FilerFlow detects the type itself
  const [queue, setQueue] = useState([]) // {name, state, message}
  const [error, setError] = useState('')
  const [drag, setDrag] = useState(false)
  const fileInput = useRef(null)
  const navigate = useNavigate()
  const [preparing, setPreparing] = useState(false)
  const [answered, setAnswered] = useState(null)
  const qRef = useRef(null)
  const { t } = useLang()
  useEffect(() => { api(`/workspaces/${workspaceId}/return/questions`).then((d) => setAnswered(d.answered)).catch(() => {}) }, [workspaceId])
  const prepare = async () => {
    if (answered === false) {
      setError(t('Please answer the few questions below first (loans, gifts, household expenses ...), then press the button again.', 'براہِ کرم پہلے نیچے دیے گئے چند سوالات کے جواب دیں، پھر دوبارہ بٹن دبائیں۔'))
      qRef.current?.scrollIntoView({ behavior: 'smooth' })
      return
    }
    setPreparing(true); setError('')
    try {
      const r = await api(`/workspaces/${workspaceId}/return/auto`, { method: 'POST' })
      navigate(`/return/${r.return_id}`)
    } catch (e) { setError(e.message); setPreparing(false) }
  }

  const load = useCallback(async () => {
    try {
      const [w, d] = await Promise.all([api(`/workspaces/${workspaceId}`), api(`/workspaces/${workspaceId}/documents`)])
      setWs(w); setDocs(d)
    } catch (e) { setError(e.message) }
  }, [workspaceId])

  useEffect(() => { load(); api('/document-types').then(setTypes).catch(() => {}) }, [load])

  // refresh every 2.5 seconds while any document is still being read
  const busy = docs.some((d) => ['UPLOADED', 'PROCESSING'].includes(d.processing_status))
  useEffect(() => {
    if (!busy) return
    const t = setInterval(load, 2500)
    return () => clearInterval(t)
  }, [busy, load])

  const upload = async (files) => {
    const list = Array.from(files)
    if (!list.length) return
    setError('')
    setQueue(list.map((f) => ({ name: f.name, state: 'uploading' })))
    for (let i = 0; i < list.length; i++) {
      const f = list[i]
      let state = 'done', message = ''
      if (f.size > types.max_upload_mb * 1024 * 1024) {
        state = 'error'; message = `Larger than ${types.max_upload_mb} MB`
      } else {
        const form = new FormData()
        form.append('file', f)
        form.append('document_type', docType)
        try { await api(`/workspaces/${workspaceId}/documents`, { method: 'POST', form }) }
        catch (e) { state = 'error'; message = e.message }
      }
      setQueue((q) => q.map((x, j) => (j === i ? { ...x, state, message } : x)))
    }
    if (fileInput.current) fileInput.current.value = ''
    load()
  }

  const remove = async (d) => {
    if (!window.confirm(`Delete "${d.document_name}" and the values read from it?`)) return
    try { await api(`/documents/${d.document_id}`, { method: 'DELETE' }); load() } catch (e) { setError(e.message) }
  }

  if (!ws) return <>{error ? <Alert type="error">{error}</Alert> : <p>{t('Loading...', 'لوڈ ہو رہا ہے...')}</p>}</>
  const needCheck = docs.filter((d) => d.processing_status === 'AWAITING_REVIEW').length
  const latest = ws.latest_return
  const bal = latest ? Number(latest.balance_payable) : 0

  // The one thing to do now, like a consultant telling you the next step.
  const next = docs.length === 0
    ? { n: 1, text: t('Upload your salary slip (or salary certificate) and your bank statement.', 'اپنی تنخواہ کی سلپ (یا سرٹیفکیٹ) اور بینک اسٹیٹمنٹ اپ لوڈ کریں۔'),
        btn: t('Choose files', 'فائلیں منتخب کریں'), go: () => fileInput.current?.click() }
    : busy
      ? { n: 1, text: t('FilerFlow is reading your documents. This takes a few seconds...', 'فائلر فلو آپ کی دستاویزات پڑھ رہا ہے۔ چند سیکنڈ لگیں گے...') }
      : answered === false
        ? { n: 2, text: t('Answer a few short questions (loans, gifts, household expenses).', 'چند مختصر سوالات کے جواب دیں (قرض، تحائف، گھریلو اخراجات)۔'),
            btn: t('Start the questions', 'سوالات شروع کریں'), go: () => qRef.current?.scrollIntoView({ behavior: 'smooth' }) }
        : latest
          ? { n: 4, text: t('Your Form 114(1) is ready. Open it and copy the values into IRIS.', 'آپ کا فارم 114(1) تیار ہے۔ اسے کھولیں اور رقوم IRIS میں درج کریں۔'),
              btn: t('Open my Form 114(1)', 'میرا فارم 114(1) کھولیں'), go: () => navigate(`/return/${latest.return_id}`) }
          : { n: 3, text: t('Everything is ready. Press the button and FilerFlow prepares your form.', 'سب کچھ تیار ہے۔ بٹن دبائیں، فائلر فلو آپ کا فارم تیار کر دے گا۔'),
              btn: preparing ? t('Preparing...', 'تیار ہو رہا ہے...') : t('Prepare my Form 114(1)', 'میرا فارم 114(1) تیار کریں'), go: prepare }

  return (
    <>
      <div className="page-title">
        <h1>{t('Tax Year', 'ٹیکس سال')} {ws.tax_year}</h1>
        <span className="crumb"><Link to="/">{t('My Tax Years', 'میرے ٹیکس سال')}</Link> › {t('Tax Year', 'ٹیکس سال')} {ws.tax_year}</span>
      </div>

      <div className="next-action">
        <div className="next-action-label">{t('What to do now', 'اب کیا کرنا ہے')}</div>
        <div className="next-action-row">
          <span className="next-action-num">{next.n === 4 ? '✓' : next.n}</span>
          <span className="next-action-text">{next.text}</span>
          {next.btn && <button className="btn btn-primary btn-big" onClick={next.go} disabled={preparing}>{next.btn} ›</button>}
        </div>
      </div>
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>

      <Panel title={`1. ${t('Upload your documents', 'اپنی دستاویزات اپ لوڈ کریں')}`} className="upload-panel">
        <div
          className={`dropzone ${drag ? 'drag' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files) }}
          onClick={() => fileInput.current?.click()}
          role="button" tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && fileInput.current?.click()}
        >
          <div className="dz-icon">⬆</div>
          <div className="dz-main">{t('Drag files here, or', 'فائلیں یہاں لائیں، یا')} <u>{t('click to choose files', 'فائلیں منتخب کرنے کے لیے کلک کریں')}</u></div>
          <div className="dz-sub">{t('Salary slips or salary certificate, bank statement, electricity bills · photo or PDF', 'تنخواہ کی سلپس یا سرٹیفکیٹ، بینک اسٹیٹمنٹ، بجلی کے بل · تصویر یا PDF')}</div>
          <input ref={fileInput} type="file" multiple hidden onChange={(e) => upload(e.target.files)}
            accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,.bmp,.webp,.docx,.xlsx,.csv,image/*,application/pdf" />
        </div>
        {queue.length > 0 && (
          <ul className="upload-queue">
            {queue.map((q, i) => (
              <li key={i} className={q.state}>
                <span>{q.state === 'uploading' ? '⏳' : q.state === 'done' ? '✓' : '✗'}</span> {q.name}
                {q.message && <span className="q-msg"> – {q.message}</span>}
              </li>
            ))}
          </ul>
        )}
        <p className="hint">🔒 {t('Files are encrypted with AES-256 before storage. FilerFlow finds out by itself what each document is.', 'فائلیں محفوظ کرنے سے پہلے AES-256 سے انکرپٹ کی جاتی ہیں۔ فائلر فلو خود پہچان لیتا ہے کہ کون سی دستاویز کیا ہے۔')}</p>

        {docs.length > 0 && (
          <details className="docs-details" open={docs.length <= 4}>
            <summary>{t('Your documents', 'آپ کی دستاویزات')} ({docs.length}){needCheck > 0 && !busy ? ` · ${needCheck} ${t('worth a look', 'دیکھ لیں')}` : ''}</summary>
            <ul className="doc-list">
              {docs.map((d) => (
                <li key={d.document_id}>
                  <span className="doc-name">{d.document_name}</span>
                  <span className="muted small">{TYPE_SHORT[d.document_type] || d.document_type}</span>
                  <StatusBadge status={d.processing_status} />
                  <span className="doc-actions">
                    <Link className="btn btn-small" to={`/document/${d.document_id}`}>{t('View', 'دیکھیں')}</Link>
                    <button className="btn btn-small btn-danger-outline" onClick={() => remove(d)}>{t('Delete', 'حذف کریں')}</button>
                  </span>
                </li>
              ))}
            </ul>
          </details>
        )}
      </Panel>

      <div ref={qRef}>
        <Panel title={`2. ${answered ? t('Your answers: loans, gifts, household expenses', 'آپ کے جوابات: قرض، تحائف، گھریلو اخراجات') : t('A few short questions', 'چند مختصر سوالات')}`}>
          <Questions workspaceId={workspaceId} onSaved={() => setAnswered(true)} />
        </Panel>
      </div>

      <Panel title={`3. ${t('Your Form 114(1)', 'آپ کا فارم 114(1)')}`} className="return-panel">
        <div className="return-box">
          <div>
            {latest ? (
              <>
                <div className="result-line">
                  {bal > 0 ? <>{t('Tax to pay', 'ادا کرنے والا ٹیکس')}: <b className="pay">Rs {rs(bal)}</b></>
                    : bal < 0 ? <>{t('Refund', 'واپسی')}: <b className="refund">Rs {rs(-bal)}</b></>
                    : <b className="refund">{t('Nothing to pay: your tax was already deducted', 'کچھ ادا نہیں کرنا: آپ کا ٹیکس پہلے ہی کٹ چکا ہے')}</b>}
                  {' '}<ReturnStatusBadge status={latest.return_status} />
                </div>
                <div className="hint">{t('Uploaded more documents or changed an answer? Press Prepare again for a new version.', 'مزید دستاویزات اپ لوڈ کیں یا جواب بدلا؟ نیا ورژن بنانے کے لیے دوبارہ "تیار کریں" دبائیں۔')}</div>
              </>
            ) : (
              <div>{t('FilerFlow reads the documents, calculates your tax, balances your wealth statement and gives you the form.', 'فائلر فلو دستاویزات پڑھ کر ٹیکس کا حساب لگاتا ہے، ویلتھ اسٹیٹمنٹ برابر کرتا ہے اور آپ کو فارم دیتا ہے۔')}</div>
            )}
          </div>
          <div className="return-actions">
            {latest && <Link className="btn btn-primary" to={`/return/${latest.return_id}`}>{t('Open my Form 114(1)', 'میرا فارم 114(1) کھولیں')}</Link>}
            <button className={`btn ${latest ? '' : 'btn-primary btn-big'}`} onClick={prepare} disabled={preparing || busy || docs.length === 0}>
              {preparing ? t('Preparing...', 'تیار ہو رہا ہے...') : busy ? t('Reading documents...', 'دستاویزات پڑھی جا رہی ہیں...') : latest ? t('Prepare again', 'دوبارہ تیار کریں') : t('Prepare my Form 114(1) ›', 'میرا فارم 114(1) تیار کریں ›')}
            </button>
          </div>
        </div>
        <div className="hint" style={{ marginTop: '.5rem' }}>{t('Want to change a value yourself?', 'کوئی رقم خود تبدیل کرنا چاہتے ہیں؟')} <Link to={`/tax-year/${ws.workspace_id}/return`}>{t('Open the detailed tax return', 'تفصیلی ٹیکس ریٹرن کھولیں')}</Link>.</div>
      </Panel>
    </>
  )
}
