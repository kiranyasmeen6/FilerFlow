import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert } from '../components/ui'
import AuthShell from './AuthShell'
import { useLang } from '../i18n'

export default function Register() {
  const { login } = useAuth()
  const { t } = useLang()
  const navigate = useNavigate()
  const [form, setForm] = useState({ role: 'TAXPAYER', full_name: '', email: '', cnic: '', password: '', confirm: '' })
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (form.password !== form.confirm) return setError(t('The two passwords do not match.', 'دونوں پاس ورڈ ایک جیسے نہیں ہیں۔'))
    setBusy(true)
    try {
      const { confirm, ...body } = form
      if (!body.cnic) delete body.cnic
      await login(await api('/auth/register', { method: 'POST', body }))
      navigate(body.role === 'CONSULTANT' ? '/verification' : '/')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <div className="auth-card-head">{t('Create your account', 'اپنا اکاؤنٹ بنائیں')}</div>
      <form className="auth-form" onSubmit={submit}>
        <Alert type="error">{error}</Alert>
        <div className="label">{t('I am a', 'میں ہوں')}</div>
        <div className="role-cards">
          {[['TAXPAYER', t('Taxpayer', 'ٹیکس دہندہ'), t('I want to prepare my own return', 'میں اپنی ریٹرن خود تیار کرنا چاہتا / چاہتی ہوں')], ['CONSULTANT', t('Tax consultant', 'ٹیکس کنسلٹنٹ'), t('I review returns for clients', 'میں کلائنٹس کی ریٹرن دیکھتا / دیکھتی ہوں')]].map(([v, title, d]) => (
            <label key={v} className={`role-card ${form.role === v ? 'selected' : ''}`}>
              <input type="radio" name="role" value={v} checked={form.role === v} onChange={set('role')} />
              <b>{title}</b><span>{d}</span>
            </label>
          ))}
        </div>
        <label htmlFor="full_name">{t('Full name (as on CNIC)', 'پورا نام (جیسا شناختی کارڈ پر ہے)')}</label>
        <input id="full_name" value={form.full_name} onChange={set('full_name')} required minLength={2} autoComplete="name" />
        <label htmlFor="email">{t('Email', 'ای میل')}</label>
        <input id="email" type="email" value={form.email} onChange={set('email')} required autoComplete="email" />
        {form.role === 'TAXPAYER' && (<>
          <label htmlFor="cnic">{t('CNIC number', 'شناختی کارڈ نمبر')} <span className="optional">{t('(optional, you can add it later)', '(اختیاری، بعد میں بھی لکھ سکتے ہیں)')}</span></label>
          <input id="cnic" value={form.cnic} onChange={set('cnic')} placeholder="35202-1234567-1" inputMode="numeric" />
        </>)}
        {form.role === 'CONSULTANT' && (
          <div className="hint" style={{ marginTop: '.6rem' }}>{t('Next you will verify your account: CNIC, qualification and licence (ICAP, ICMA, PIPFA, ACCA, FBR income tax practitioner or Bar Council). Taxpayers only see verified consultants.', 'اس کے بعد آپ اپنے اکاؤنٹ کی تصدیق کریں گے: شناختی کارڈ، تعلیمی قابلیت اور لائسنس (ICAP، ICMA، PIPFA، ACCA، FBR ٹیکس پریکٹیشنر یا بار کونسل)۔ ٹیکس دہندگان صرف تصدیق شدہ کنسلٹنٹس دیکھتے ہیں۔')}</div>
        )}
        <label htmlFor="password">{t('Password', 'پاس ورڈ')}</label>
        <div className="pw-wrap">
          <input id="password" type={show ? 'text' : 'password'} value={form.password} onChange={set('password')} required minLength={8} autoComplete="new-password" />
          <button type="button" className="pw-toggle" onClick={() => setShow(!show)}>{show ? t('Hide', 'چھپائیں') : t('Show', 'دکھائیں')}</button>
        </div>
        <div className="hint">{t('At least 8 characters, with letters and numbers.', 'کم از کم 8 حروف، جن میں حروف اور ہندسے دونوں ہوں۔')}</div>
        <label htmlFor="confirm">{t('Type the password again', 'پاس ورڈ دوبارہ لکھیں')}</label>
        <input id="confirm" type={show ? 'text' : 'password'} value={form.confirm} onChange={set('confirm')} required autoComplete="new-password" />
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? t('Creating account...', 'اکاؤنٹ بن رہا ہے...') : t('Create account', 'اکاؤنٹ بنائیں')}</button>
        <div className="auth-switch">{t('Already registered?', 'پہلے سے رجسٹرڈ ہیں؟')} <Link to="/login">{t('Login', 'لاگ اِن')}</Link></div>
      </form>
    </AuthShell>
  )
}
