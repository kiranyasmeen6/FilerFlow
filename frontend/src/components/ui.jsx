import { useLang } from '../i18n'
export const STATUS_TEXT = {
  UPLOADED: ['Uploaded', 'grey'],
  PROCESSING: ['Reading document...', 'blue'],
  AWAITING_REVIEW: ['Read (worth a look)', 'blue'],
  REVIEWED: ['Read and checked ✓', 'green'],
  FAILED: ['Could not read', 'red'],
}

export function StatusBadge({ status }) {
  const [text, color] = STATUS_TEXT[status] || [status, 'grey']
  return <span className={`badge badge-${color}`}>{status === 'PROCESSING' && <span className="spinner" />}{text}</span>
}

export function ConfidenceBadge({ value }) {
  if (value === null || value === undefined) return null
  const v = Number(value)
  const [label, color] = v >= 0.85 ? ['High', 'green'] : v >= 0.6 ? ['Medium', 'amber'] : ['Low', 'red']
  return <span className={`badge badge-${color}`} title={`Confidence ${(v * 100).toFixed(0)}%`}>{label}</span>
}

export function Alert({ type = 'info', children, onClose }) {
  if (!children) return null
  return (
    <div className={`alert alert-${type}`} role={type === 'error' ? 'alert' : 'status'}>
      <span className="alert-icon">{type === 'error' ? '!' : type === 'success' ? '✓' : 'i'}</span>
      <div className="alert-body">{children}</div>
      {onClose && <button className="alert-close" onClick={onClose} aria-label="Close">×</button>}
    </div>
  )
}

export function Panel({ title, actions, children, className = '' }) {
  return (
    <section className={`panel ${className}`}>
      {title && (
        <div className="panel-head">
          <h2>{title}</h2>
          {actions && <div className="panel-actions">{actions}</div>}
        </div>
      )}
      <div className="panel-body">{children}</div>
    </section>
  )
}

export function Steps({ current }) {
  const { t } = useLang()
  const steps = [t('Open a tax year', 'ٹیکس سال کھولیں'), t('Upload documents', 'دستاویزات اپ لوڈ کریں'), t('FilerFlow reads, calculates and reconciles', 'فائلر فلو پڑھتا، حساب لگاتا اور ملاتا ہے'), t('Form 114(1) for IRIS', 'IRIS کے لیے فارم 114(1)')]
  return (
    <ol className="steps">
      {steps.map((s, i) => (
        <li key={s} className={i < current ? 'done' : i === current ? 'current' : ''}>
          <span className="step-num">{i < current ? '✓' : i + 1}</span>
          <span>{s}</span>
        </li>
      ))}
    </ol>
  )
}

export function FormRow({ label, hint, children, required, error }) {
  return (
    <div className="form-row">
      <label className="form-label">{label}{required && <span className="req"> *</span>}</label>
      <div className="form-field">
        {children}
        {hint && <div className="hint">{hint}</div>}
        {error && <div className="field-error" role="alert">⚠ {error}</div>}
      </div>
    </div>
  )
}
