import { Fragment, useEffect, useRef, useState } from 'react'
import { api, fmtDate, fmtDateTime, fmtSize } from '../api'
import { useAuth } from '../auth'
import { Alert, FormRow, Panel } from '../components/ui'
import { DOC_TEXT, FilePreview, PublicProfile, StateBadge, VerifiedBadge } from '../components/consultant'
import { StepNav, useLang } from '../i18n'

const STEPS = [['Identity', 'شناخت'], ['Professional details', 'پیشہ ورانہ تفصیلات'], ['Certificates and documents', 'سرٹیفکیٹ اور دستاویزات'], ['Review and submit', 'جائزہ اور جمع کروائیں']]
// Fields that must be filled before Next works on each step. Firm name and NTN stay optional (not every consultant has them).
const REQUIRED = [
  ['cnic', 'name_on_cnic', 'date_of_birth', 'mobile', 'city', 'office_address'],
  ['highest_qualification', 'professional_body', 'membership_number', 'fbr_itp_number', 'years_experience', 'specialisations', 'languages', 'bio'],
]
const digits = (x) => String(x || '').replace(/\D/g, '')
const FIELDS = ['cnic', 'name_on_cnic', 'date_of_birth', 'mobile', 'city', 'office_address', 'firm_name', 'highest_qualification',
  'professional_body', 'membership_number', 'fbr_itp_number', 'ntn', 'years_experience', 'specialisations', 'languages', 'bio']
const PUBLIC = ['mobile', 'city', 'office_address', 'firm_name', 'specialisations', 'languages', 'bio']
const HINTS = {
  CNIC_FRONT: 'A clear photo or scan of the front of your CNIC. All four corners visible.',
  CNIC_BACK: 'The back of the same CNIC.',
  SELFIE_WITH_CNIC: 'A photo of your face holding your CNIC next to it, so we can match you to the card.',
  DEGREE: 'Your highest degree or qualification (e.g. B.Com, ACA, ACMA, LLB).',
  MEMBERSHIP_CERTIFICATE: 'Membership certificate from ICAP, ICMA, PIPFA or ACCA. Type the membership number below.',
  FBR_ITP_LICENCE: 'Your FBR income tax practitioner registration. Type the registration number below.',
  BAR_LICENCE: 'Your Bar Council licence (for advocates). Type the licence number below.',
  PRACTICE_CERTIFICATE: 'Certificate of practice, if your body issues one.',
  EXPERIENCE_LETTER: 'Optional: a letter from a firm or employer confirming your tax experience.',
  OTHER: 'Anything else that supports your application.',
}

function Chips({ options, value, onChange, disabled }) {
  const toggle = (o) => onChange(value.includes(o) ? value.filter((x) => x !== o) : [...value, o])
  return (
    <div className="cv-chips">
      {options.map((o) => (
        <label key={o} className={value.includes(o) ? 'on' : ''}>
          <input type="checkbox" checked={value.includes(o)} onChange={() => toggle(o)} disabled={disabled} />{o}
        </label>
      ))}
    </div>
  )
}

function UploadBox({ state, onDone, onError }) {
  const types = state.options.credential_types
  const [f, setF] = useState({ credential_type: 'CNIC_FRONT', title: '', issued_by: '', reference_number: '', issue_date: '', valid_until: '' })
  const [busy, setBusy] = useState(false)
  const fileRef = useRef()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const isLicence = ['MEMBERSHIP_CERTIFICATE', 'FBR_ITP_LICENCE', 'BAR_LICENCE', 'PRACTICE_CERTIFICATE', 'DEGREE', 'EXPERIENCE_LETTER', 'OTHER'].includes(f.credential_type)

  const upload = async (e) => {
    e.preventDefault()
    const file = fileRef.current.files[0]
    if (!file) return onError('Choose a file first.')
    const form = new FormData()
    form.append('file', file)
    Object.entries(f).forEach(([k, v]) => form.append(k, v))
    setBusy(true)
    try {
      onDone(await api('/consultant/verification/credentials', { method: 'POST', form }))
      fileRef.current.value = ''
      setF({ ...f, title: '', issued_by: '', reference_number: '', issue_date: '', valid_until: '' })
    } catch (err) { onError(err.message) } finally { setBusy(false) }
  }

  return (
    <form className="cv-upload" onSubmit={upload}>
      <div className="full">
        <label>What is this document?</label>
        <select value={f.credential_type} onChange={set('credential_type')}>
          {Object.entries(types).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <div className="hint">{HINTS[f.credential_type]}</div>
      </div>
      {isLicence && (<>
        <div><label>Name on the document</label><input value={f.title} onChange={set('title')} placeholder="e.g. ICAP membership certificate" /></div>
        <div><label>Issued by</label><input value={f.issued_by} onChange={set('issued_by')} placeholder="e.g. ICAP, University of the Punjab" /></div>
        <div><label>Number on the document</label><input value={f.reference_number} onChange={set('reference_number')} placeholder="Membership / registration / roll no." /></div>
        <div><label>Issue date</label><input type="date" value={f.issue_date} onChange={set('issue_date')} /></div>
        <div><label>Valid until <span className="optional">(leave empty if it does not expire)</span></label><input type="date" value={f.valid_until} onChange={set('valid_until')} /></div>
      </>)}
      <div className="full">
        <label>File (PDF, JPG, PNG or WEBP, up to {state.options.max_upload_mb} MB)</label>
        <input type="file" ref={fileRef} accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/*" />
      </div>
      <div className="full"><button className="btn btn-primary" disabled={busy}>{busy ? 'Uploading securely...' : '⬆ Upload document'}</button>
        <span className="hint" style={{ marginLeft: '.6rem' }}>Files are encrypted (AES-256) before they are stored. Only you and the FilerFlow administrator can open them. Taxpayers never see them.</span></div>
    </form>
  )
}

export default function ConsultantVerification() {
  const { refresh } = useAuth()
  const { t } = useLang()
  const [s, setS] = useState(null)
  const [form, setForm] = useState(null)
  const [step, setStep] = useState(0)
  const [msg, setMsg] = useState(['', ''])
  const [open, setOpen] = useState(null)
  const [accept, setAccept] = useState(false)
  const [errors, setErrors] = useState({}) // field -> red message
  const [docError, setDocError] = useState(false)

  const apply = (state) => {
    setS(state)
    const v = state.verification
    setForm(Object.fromEntries(FIELDS.map((k) => [k, v[k] ?? (k === 'specialisations' || k === 'languages' ? [] : '')])))
  }
  useEffect(() => { api('/consultant/verification').then(apply).catch((e) => setMsg(['error', e.message])) }, [])
  if (!s || !form) return msg[1] ? <Alert type="error">{msg[1]}</Alert> : <div className="page-loading">{t('Loading...', 'لوڈ ہو رہا ہے...')}</div>

  const v = s.verification
  const lockedAll = !s.can_edit_all
  const dis = (k) => (lockedAll && !(s.can_edit_public && PUBLIC.includes(k)))
  const set = (k) => (e) => { setForm({ ...form, [k]: e.target.value }); setErrors((x) => ({ ...x, [k]: '' })) }
  const setList = (k) => (x) => { setForm({ ...form, [k]: x }); setErrors((p) => ({ ...p, [k]: '' })) }
  const FILL = t('Please fill this first.', 'پہلے یہ خانہ پُر کریں۔')

  // what is wrong on a step (field -> message); empty object = step complete
  const problems = (i) => {
    const out = {}
    if (i > 1) return out
    for (const k of REQUIRED[i]) {
      if (k === 'membership_number' && (!form.professional_body || form.professional_body === 'FBR_ITP')) continue
      if (k === 'fbr_itp_number' && form.professional_body !== 'FBR_ITP') continue
      const val = form[k]
      const empty = Array.isArray(val) ? val.length === 0 : String(val ?? '').trim() === ''
      if (empty) out[k] = Array.isArray(val) ? t('Please choose at least one.', 'کم از کم ایک منتخب کریں۔') : FILL
    }
    if (i === 0) {
      if (!out.cnic && !String(form.cnic).includes('*') && digits(form.cnic).length !== 13) out.cnic = t('A CNIC number has 13 digits, e.g. 35202-1234567-1.', 'شناختی کارڈ نمبر 13 ہندسوں کا ہوتا ہے، مثلاً 35202-1234567-1۔')
      if (!out.mobile && (digits(form.mobile).length < 10 || digits(form.mobile).length > 13)) out.mobile = t('Type a full mobile number, e.g. 0300-1234567.', 'پورا موبائل نمبر لکھیں، مثلاً 0300-1234567۔')
    }
    if (i === 1 && !out.years_experience && (Number(form.years_experience) < 0 || Number(form.years_experience) > 60)) out.years_experience = t('Type a number from 0 to 60.', '0 سے 60 تک کا نمبر لکھیں۔')
    return out
  }
  const docsMissing = s.requirements.filter((r) => !r.uploaded)
  const stepOk = (i) => (i <= 1 ? Object.keys(problems(i)).length === 0 : i === 2 ? docsMissing.length === 0 : true)
  const editable = s.can_edit_public || s.can_edit_all

  const showProblems = (i) => {
    if (i <= 1) {
      const p = problems(i)
      setErrors(p)
      setTimeout(() => document.querySelector('.field-error')?.closest('.form-row')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 0)
      setMsg(['error', t(`Please fill the ${Object.keys(p).length} field(s) marked in red before going to the next step.`, `اگلے مرحلے پر جانے سے پہلے سرخ نشان والے ${Object.keys(p).length} خانے پُر کریں۔`)])
    } else {
      setDocError(true)
      setMsg(['error', t('Please upload every required document before going to the next step.', 'اگلے مرحلے پر جانے سے پہلے تمام ضروری دستاویزات اپ لوڈ کریں۔')])
    }
  }
  const goTo = (i) => { setStep(i); setErrors({}); setDocError(false); window.scrollTo({ top: 0, behavior: 'smooth' }) }

  const save = async (next) => {
    const body = {}
    FIELDS.forEach((k) => { if (!dis(k)) body[k] = form[k] === '' ? null : form[k] })
    if (body.years_experience != null) body.years_experience = Number(body.years_experience)
    try {
      apply(await api('/consultant/verification', { method: 'PUT', body }))
      setMsg(['success', t('Saved.', 'محفوظ ہو گیا۔')])
      if (next !== undefined) goTo(next)
    } catch (err) { setMsg(['error', err.message]) }
  }
  // Next: only when everything on this step is filled
  const next = () => {
    if (editable && !stepOk(step)) { showProblems(step); return }
    setMsg(['', ''])
    if (step <= 1 && editable) save(step + 1)
    else goTo(step + 1)
  }
  // step buttons at the top cannot skip over an unfinished step
  const jump = (i) => {
    if (i <= step || !editable) return goTo(i)
    for (let j = step; j < i; j++) {
      if (!stepOk(j)) { if (j !== step) goTo(j); setTimeout(() => showProblems(j), 0); return }
    }
    if (step <= 1) save(i); else goTo(i)
  }
  const del = async (c) => {
    try { apply(await api(`/consultant/verification/credentials/${c.credential_id}`, { method: 'DELETE' })); setMsg(['success', t('Document deleted.', 'دستاویز حذف ہو گئی۔')]) }
    catch (err) { setMsg(['error', err.message]) }
  }
  const submit = async () => {
    try {
      apply(await api('/consultant/verification/submit', { method: 'POST', body: { accept_declaration: accept } }))
      setMsg(['success', t('Submitted. An administrator will check your documents, usually within 2 working days. You will see the result here (and by email if email is set up).',
        'جمع ہو گیا۔ ایڈمنسٹریٹر عموماً 2 کاروباری دنوں میں آپ کی دستاویزات چیک کرے گا۔ نتیجہ آپ کو یہیں نظر آئے گا۔')])
      refresh()
    } catch (err) { setMsg(['error', err.message]) }
  }

  const req = s.requirements
  const doneCount = req.filter((r) => r.uploaded).length + (s.missing.filter((m) => !m.startsWith('Upload')).length === 0 ? 1 : 0)
  const pct = Math.round((doneCount / (req.length + 1)) * 100)
  const stepDone = [
    !['CNIC number', 'Name exactly as on CNIC', 'Date of birth', 'Mobile number', 'City'].some((m) => s.missing.includes(m)) && !!v.office_address,
    !s.missing.some((m) => /qualification|Professional body|Membership|FBR income tax|Years|area of work/.test(m)) && (v.languages || []).length > 0 && !!v.bio,
    req.every((r) => r.uploaded),
    ['SUBMITTED', 'VERIFIED'].includes(v.status),
  ]
  const opt = <span className="optional"> {t('(optional)', '(اختیاری)')}</span>

  return (
    <>
      <div className="page-title"><h1>{t('Consultant verification', 'کنسلٹنٹ کی تصدیق')}</h1><span className="crumb">{t('Home', 'ہوم')} › {t('Verification', 'تصدیق')}</span></div>

      <div className="cv-status">
        <div className="grow">
          <div><b>{t('Status', 'حالت')}:</b> <StateBadge status={v.status} /> {s.badge_active && <VerifiedBadge small />}
            <span className="muted small" style={{ marginLeft: '.6rem' }}>{t('Your FilerFlow ID', 'آپ کی فائلر فلو آئی ڈی')}: <b>{v.verification_code}</b></span></div>
          {!['SUBMITTED', 'VERIFIED'].includes(v.status) && <div className="cv-progress" title={`${pct}%`}><div style={{ width: `${pct}%` }} /></div>}
          <div className="small muted" style={{ marginTop: '.3rem' }}>
            {v.status === 'SUBMITTED' && t(`Submitted ${fmtDateTime(v.submitted_at)}. Your details are locked while the administrator reviews them.`, `${fmtDateTime(v.submitted_at)} کو جمع ہوا۔ جائزے کے دوران آپ کی تفصیلات تبدیل نہیں ہو سکتیں۔`)}
            {v.status === 'VERIFIED' && t(`Verified until ${fmtDate(v.verified_until)}. Taxpayers can find you in the verified consultants list.`, `${fmtDate(v.verified_until)} تک تصدیق شدہ۔ ٹیکس دہندگان آپ کو تصدیق شدہ کنسلٹنٹس کی فہرست میں دیکھ سکتے ہیں۔`)}
            {['DRAFT', 'CHANGES_REQUIRED', 'REJECTED', 'REVOKED'].includes(v.status) && t(`${pct}% ready. Complete the four steps and submit.`, `${pct}% مکمل۔ چاروں مراحل مکمل کر کے جمع کروائیں۔`)}
          </div>
        </div>
      </div>
      {v.admin_note && ['CHANGES_REQUIRED', 'REJECTED', 'REVOKED'].includes(v.status) && (
        <Alert type={v.status === 'CHANGES_REQUIRED' ? 'info' : 'error'}><b>{t('Message from FilerFlow:', 'فائلر فلو کا پیغام:')}</b> {v.admin_note}</Alert>
      )}
      <Alert type={msg[0]} onClose={() => setMsg(['', ''])}>{msg[1]}</Alert>

      <div className="cv-steps">
        {STEPS.map(([en, ur], i) => (
          <button key={en} className={`${step === i ? 'active' : ''} ${stepDone[i] ? 'done' : ''}`} onClick={() => jump(i)}>
            <span className="num">{stepDone[i] ? '✓' : i + 1}</span>{t(en, ur)}
          </button>
        ))}
      </div>

      {step === 0 && (
        <Panel title={`1. ${t('Identity', 'شناخت')}`}>
          <p className="hint">{t('This must match your CNIC exactly. It is only seen by the FilerFlow administrator, never by taxpayers. Fields marked * must be filled before you can go to the next step.',
            'یہ معلومات بالکل آپ کے شناختی کارڈ کے مطابق ہوں۔ یہ صرف فائلر فلو ایڈمنسٹریٹر دیکھ سکتا ہے، ٹیکس دہندگان نہیں۔ * والے خانے پُر کیے بغیر اگلا مرحلہ نہیں کھلے گا۔')}</p>
          <div className="form-grid">
            <FormRow label={t('CNIC number', 'شناختی کارڈ نمبر')} required error={errors.cnic}><input className={errors.cnic ? 'invalid' : ''} value={form.cnic} onChange={set('cnic')} placeholder="35202-1234567-1" inputMode="numeric" disabled={dis('cnic')} /></FormRow>
            <FormRow label={t('Name as on CNIC', 'نام (جیسا شناختی کارڈ پر ہے)')} required error={errors.name_on_cnic}><input className={errors.name_on_cnic ? 'invalid' : ''} value={form.name_on_cnic} onChange={set('name_on_cnic')} disabled={dis('name_on_cnic')} /></FormRow>
            <FormRow label={t('Date of birth', 'تاریخِ پیدائش')} required error={errors.date_of_birth}><input className={errors.date_of_birth ? 'invalid' : ''} type="date" value={form.date_of_birth} onChange={set('date_of_birth')} disabled={dis('date_of_birth')} /></FormRow>
            <FormRow label={t('Mobile number', 'موبائل نمبر')} required error={errors.mobile} hint={t('The administrator may call you to confirm your application.', 'ایڈمنسٹریٹر تصدیق کے لیے آپ کو کال کر سکتا ہے۔')}><input className={errors.mobile ? 'invalid' : ''} value={form.mobile} onChange={set('mobile')} placeholder="0300-1234567" inputMode="tel" disabled={dis('mobile')} /></FormRow>
            <FormRow label={t('City', 'شہر')} required error={errors.city}><input className={errors.city ? 'invalid' : ''} value={form.city} onChange={set('city')} placeholder={t('e.g. Islamabad', 'مثلاً اسلام آباد')} disabled={dis('city')} /></FormRow>
            <FormRow label={t('Office address', 'دفتر کا پتہ')} required error={errors.office_address}><textarea className={errors.office_address ? 'invalid' : ''} rows={2} value={form.office_address} onChange={set('office_address')} disabled={dis('office_address')} /></FormRow>
          </div>
        </Panel>
      )}

      {step === 1 && (
        <Panel title={`2. ${t('Professional details', 'پیشہ ورانہ تفصیلات')}`}>
          <p className="hint">{t('These details appear on your public profile so taxpayers can trust you and check your licence number themselves. Fields marked * must be filled before you can go to the next step.',
            'یہ تفصیلات آپ کی پبلک پروفائل پر نظر آئیں گی تاکہ ٹیکس دہندگان آپ پر اعتماد کر سکیں اور آپ کا لائسنس نمبر خود چیک کر سکیں۔ * والے خانے پُر کیے بغیر اگلا مرحلہ نہیں کھلے گا۔')}</p>
          <div className="form-grid">
            <FormRow label={<>{t('Firm / practice name', 'فرم / پریکٹس کا نام')}{opt}</>}><input value={form.firm_name} onChange={set('firm_name')} placeholder="e.g. Khan & Co. Chartered Accountants" disabled={dis('firm_name')} /></FormRow>
            <FormRow label={t('Highest qualification', 'اعلیٰ ترین تعلیمی قابلیت')} required error={errors.highest_qualification}><input className={errors.highest_qualification ? 'invalid' : ''} value={form.highest_qualification} onChange={set('highest_qualification')} placeholder="e.g. ACA, ACMA, LLB, M.Com" disabled={dis('highest_qualification')} /></FormRow>
            <FormRow label={t('Professional body / licence', 'پیشہ ورانہ ادارہ / لائسنس')} required error={errors.professional_body}>
              <select className={errors.professional_body ? 'invalid' : ''} value={form.professional_body} onChange={set('professional_body')} disabled={dis('professional_body')}>
                <option value="">{t('-- Select --', '-- منتخب کریں --')}</option>
                {Object.entries(s.options.professional_bodies).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
            </FormRow>
            {form.professional_body && form.professional_body !== 'FBR_ITP' && (
              <FormRow label={t('Membership / licence number', 'رکنیت / لائسنس نمبر')} required error={errors.membership_number}><input className={errors.membership_number ? 'invalid' : ''} value={form.membership_number} onChange={set('membership_number')} disabled={dis('membership_number')} /></FormRow>
            )}
            <FormRow label={<>{t('FBR income tax practitioner no.', 'FBR انکم ٹیکس پریکٹیشنر نمبر')}{form.professional_body !== 'FBR_ITP' && opt}</>} required={form.professional_body === 'FBR_ITP'} error={errors.fbr_itp_number}
              hint={t('If you are registered with FBR as an income tax practitioner.', 'اگر آپ FBR میں انکم ٹیکس پریکٹیشنر کے طور پر رجسٹرڈ ہیں۔')}>
              <input className={errors.fbr_itp_number ? 'invalid' : ''} value={form.fbr_itp_number} onChange={set('fbr_itp_number')} disabled={dis('fbr_itp_number')} />
            </FormRow>
            <FormRow label={<>{t('Your NTN', 'آپ کا NTN')}{opt}</>}><input value={form.ntn} onChange={set('ntn')} placeholder="1234567-8" disabled={dis('ntn')} /></FormRow>
            <FormRow label={t('Years of tax experience', 'ٹیکس کے کام کا تجربہ (سال)')} required error={errors.years_experience}><input className={errors.years_experience ? 'invalid' : ''} type="number" min="0" max="60" value={form.years_experience} onChange={set('years_experience')} disabled={dis('years_experience')} style={{ maxWidth: 120 }} /></FormRow>
            <FormRow label={t('Areas of work', 'کام کے شعبے')} required error={errors.specialisations}><Chips options={s.options.specialisations} value={form.specialisations} onChange={setList('specialisations')} disabled={dis('specialisations')} /></FormRow>
            <FormRow label={t('Languages', 'زبانیں')} required error={errors.languages}><Chips options={s.options.languages} value={form.languages} onChange={setList('languages')} disabled={dis('languages')} /></FormRow>
            <FormRow label={t('About you', 'آپ کا تعارف')} required error={errors.bio} hint={t('A few lines taxpayers will read: what you do, who you usually help.', 'چند سطریں جو ٹیکس دہندگان پڑھیں گے: آپ کیا کام کرتے ہیں اور کن کی مدد کرتے ہیں۔')}><textarea className={errors.bio ? 'invalid' : ''} rows={4} maxLength={1500} value={form.bio} onChange={set('bio')} disabled={dis('bio')} /></FormRow>
          </div>
        </Panel>
      )}

      {step === 2 && (
        <Panel title={`3. ${t('Certificates and documents', 'سرٹیفکیٹ اور دستاویزات')}`}>
          <ul className="cv-req">
            {req.map((r) => (
              <li key={r.key} className={docError && !r.uploaded ? 'missing' : ''}>
                <span className={`mark ${r.accepted ? 'ok' : r.uploaded ? 'up' : ''}`}>{r.accepted ? '✓' : r.uploaded ? '↑' : '!'}</span>
                <span style={{ flex: 1 }}>{r.label}
                  {docError && !r.uploaded && <span className="field-error">⚠ {t('Please upload this first.', 'پہلے یہ دستاویز اپ لوڈ کریں۔')}</span>}</span>
                <span className="small muted">{r.accepted ? t('Accepted', 'منظور') : r.uploaded ? t('Uploaded', 'اپ لوڈ ہو گئی') : t('Needed', 'ضروری')}</span>
              </li>
            ))}
          </ul>
          {s.can_upload && <UploadBox state={s} onDone={(x) => { apply(x); setMsg(['success', t('Document uploaded and encrypted.', 'دستاویز اپ لوڈ اور انکرپٹ ہو گئی۔')]) }} onError={(e) => setMsg(['error', e])} />}
          {v.credentials.length === 0 ? <p className="empty">{t('No documents uploaded yet.', 'ابھی کوئی دستاویز اپ لوڈ نہیں ہوئی۔')}</p> : (
            <div className="table-wrap">
              <table className="grid">
                <thead><tr><th>{t('Document', 'دستاویز')}</th><th>{t('Number', 'نمبر')}</th><th>{t('Valid until', 'کب تک کارآمد')}</th><th>{t('File', 'فائل')}</th><th>{t('Check', 'جانچ')}</th><th></th></tr></thead>
                <tbody>
                  {v.credentials.map((c) => (<Fragment key={c.credential_id}>
                    <tr>
                      <td><b>{c.title || c.type_label}</b><div className="muted small">{c.type_label}{c.issued_by ? ` · ${c.issued_by}` : ''}</div></td>
                      <td>{c.reference_number || '-'}</td>
                      <td>{c.valid_until ? <>{fmtDate(c.valid_until)} {c.expired && <span className="badge badge-red">{t('Expired', 'میعاد ختم')}</span>}</> : '-'}</td>
                      <td className="small">{c.document_name}<div className="muted">{fmtSize(c.file_size)}</div></td>
                      <td><StateBadge status={c.review_status} map={DOC_TEXT} />{c.review_note && <div className="small" style={{ color: 'var(--red)' }}>{c.review_note}</div>}</td>
                      <td className="actions">
                        <button className="btn btn-small" onClick={() => setOpen(open === c.credential_id ? null : c.credential_id)}>{open === c.credential_id ? t('Close', 'بند کریں') : t('View', 'دیکھیں')}</button>
                        {s.can_upload && v.status !== 'SUBMITTED' && c.review_status !== 'ACCEPTED' && <button className="btn btn-small btn-danger-outline" onClick={() => del(c)}>{t('Delete', 'حذف کریں')}</button>}
                      </td>
                    </tr>
                    {open === c.credential_id && <tr><td colSpan={6}><FilePreview path={`/consultant/verification/credentials/${c.credential_id}/file`} mime={c.mime_type} name={c.document_name} height={360} /></td></tr>}
                  </Fragment>))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      )}

      {step === 3 && (
        <Panel title={`4. ${t('Review and submit', 'جائزہ اور جمع کروائیں')}`}>
          {s.missing.length > 0 ? (
            <Alert type="info"><b>{t('Still needed before you can submit:', 'جمع کروانے سے پہلے ابھی یہ باقی ہے:')}</b><ul className="cv-safety">{s.missing.map((m) => <li key={m}>{m}</li>)}</ul></Alert>
          ) : v.status === 'SUBMITTED' ? (
            <Alert type="info">{t('Your application is with the administrator. You will be told the result here.', 'آپ کی درخواست ایڈمنسٹریٹر کے پاس ہے۔ نتیجہ آپ کو یہیں بتایا جائے گا۔')}</Alert>
          ) : (
            <div className="cv-declaration">
              <b>{t('Declaration', 'اقرار نامہ')}</b>
              <p style={{ margin: '.4rem 0 0' }}>{s.options.declaration}</p>
              <label><input type="checkbox" checked={accept} onChange={(e) => setAccept(e.target.checked)} />{t('I have read and accept this declaration.', 'میں نے یہ اقرار نامہ پڑھ لیا ہے اور اسے قبول کرتا / کرتی ہوں۔')}</label>
              <button className="btn btn-primary" style={{ marginTop: '.8rem' }} disabled={!accept || !s.can_submit} onClick={submit}>
                {v.status === 'VERIFIED' ? t('Submit for renewal', 'تجدید کے لیے جمع کروائیں') : t('Submit for verification', 'تصدیق کے لیے جمع کروائیں')}
              </button>
            </div>
          )}
          <h3 style={{ marginTop: '1.4rem' }}>{t('How taxpayers will see you', 'ٹیکس دہندگان آپ کو کیسے دیکھیں گے')}</h3>
          <div className="panel" style={{ padding: '1rem' }}><PublicProfile p={s.public_profile} /></div>
        </Panel>
      )}

      <StepNav onBack={step > 0 ? () => goTo(step - 1) : null}
        onNext={step < 3 ? next : null}
        nextLabel={step < 3 ? `${step <= 1 && editable ? t('Save and next', 'محفوظ کریں اور آگے') : t('Next', 'اگلا')}: ${t(...STEPS[step + 1])}` : null}
        info={t(`Step ${step + 1} of 4`, `مرحلہ ${step + 1} از 4`)} />
    </>
  )
}
