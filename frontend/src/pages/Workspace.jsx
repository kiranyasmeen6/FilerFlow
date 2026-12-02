import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, fmtDateTime, fmtSize } from '../api'
import { Alert, Panel, StatusBadge, Steps } from '../components/ui'

const TYPE_SHORT = {
  AUTO: 'Detecting...', SALARY_SLIP: 'Salary slip / certificate', BANK_STATEMENT: 'Bank statement',
  TAX_CERTIFICATE: 'Tax certificate', RECEIPT_BILL: 'Receipt / bill', OTHER: 'Other',
}

export default function Workspace() {
  const { workspaceId } = useParams()
  const [ws, setWs] = useState(null)
  const [docs, setDocs] = useState([])
  const [types, setTypes] = useState({ types: {}, accept: '', max_upload_mb: 10 })
  const [docType, setDocType] = useState('AUTO')
  const [queue, setQueue] = useState([]) // {name, state, message}
  const [error, setError] = useState('')
  const [drag, setDrag] = useState(false)
  const fileInput = useRef(null)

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

  if (!ws) return <>{error ? <Alert type="error">{error}</Alert> : <p>Loading...</p>}</>
  const needCheck = docs.filter((d) => d.processing_status === 'AWAITING_REVIEW').length

  return (
    <>
      <div className="page-title">
        <h1>Tax Year {ws.tax_year}</h1>
        <span className="crumb"><Link to="/">My Tax Years</Link> › Tax Year {ws.tax_year}</span>
      </div>
      <Steps current={docs.length === 0 ? 1 : needCheck || busy ? 2 : 3} />
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      {needCheck > 0 && <Alert type="info"><b>{needCheck} document(s) need checking.</b> Press <b>Check values</b> next to each one and confirm the amounts.</Alert>}

      <Panel title="Upload documents" className="upload-panel">
        <div className="form-row">
          <label className="form-label" htmlFor="dtype">What are you uploading?</label>
          <div className="form-field">
            <select id="dtype" value={docType} onChange={(e) => setDocType(e.target.value)}>
              {Object.entries(types.types).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </div>
        </div>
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
          <div className="dz-main">Drag files here, or <u>click to choose files</u></div>
          <div className="dz-sub">{types.accept} · up to {types.max_upload_mb} MB each · you can select several files</div>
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
        <p className="hint">🔒 Files are encrypted with AES-256 before storage and fingerprinted with SHA-256.</p>
      </Panel>

      <Panel title={`Uploaded documents (${docs.length})`} actions={<button className="btn btn-small" onClick={load}>↻ Refresh</button>}>
        {docs.length === 0 ? <p className="empty">No documents yet. Upload your salary slips, bank statements and bills above.</p> : (
          <div className="table-wrap">
            <table className="grid">
              <thead><tr><th>Document</th><th>Type</th><th>Status</th><th>Values found</th><th>Uploaded</th><th></th></tr></thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.document_id}>
                    <td><div className="doc-name">{d.document_name}</div><div className="muted">{fmtSize(d.file_size)}</div></td>
                    <td>{TYPE_SHORT[d.document_type] || d.document_type}</td>
                    <td><StatusBadge status={d.processing_status} /></td>
                    <td>{['UPLOADED', 'PROCESSING'].includes(d.processing_status) ? '…' : d.record_count}</td>
                    <td>{fmtDateTime(d.uploaded_at)}</td>
                    <td className="actions">
                      <Link className={`btn btn-small ${d.processing_status === 'AWAITING_REVIEW' ? 'btn-primary' : ''}`} to={`/document/${d.document_id}`}>
                        {d.processing_status === 'AWAITING_REVIEW' ? 'Check values' : 'View'}
                      </Link>
                      <button className="btn btn-small btn-danger-outline" onClick={() => remove(d)}>Delete</button>
                    </td>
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
