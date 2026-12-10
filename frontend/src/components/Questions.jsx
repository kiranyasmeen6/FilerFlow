import { useEffect, useState } from 'react'
import { api, fmtDateTime } from '../api'
import { MoneyInput } from '../pages/TaxReturn'
import { Alert } from './ui'
import { StepNav, useLang } from '../i18n'

// Things documents cannot show. Asked before the form is prepared, so the wealth statement is right first time.
// Every question and label exists in English and Urdu; the person's language choice (top of the page) decides which is shown.
// One question per screen with Next / Back at the bottom, like IRIS.
const QUESTIONS = [
  { id: 'prev', q: 'Did you file an income tax return last year?', ur: 'کیا آپ نے پچھلے سال انکم ٹیکس ریٹرن جمع کروائی تھی؟',
    fields: [['previous_net_assets', 'Net assets at the end of last year (from last year\'s wealth statement)', 'پچھلے سال کے آخر میں خالص اثاثے (پچھلے سال کے ویلتھ اسٹیٹمنٹ سے)', '703002']] },
  { id: 'loan', q: 'Did you borrow money or take a loan this year?', ur: 'کیا آپ نے اس سال کسی سے رقم ادھار لی یا قرض لیا؟',
    fields: [['inflow_loan_received', 'Amount you received this year', 'اس سال ملنے والی رقم', '7034'], ['liability_loans', 'Amount you still owe on 30 June', '30 جون کو ابھی تک واجب الادا رقم', '7021']] },
  { id: 'repaid', q: 'Did you repay a loan this year?', ur: 'کیا آپ نے اس سال کوئی قرض واپس کیا؟',
    fields: [['outflow_loan_repaid', 'Amount you repaid this year', 'اس سال واپس کی گئی رقم', '7098']] },
  { id: 'gift_in', q: 'Did you receive a gift (money, gold, property)?', ur: 'کیا آپ کو کوئی تحفہ ملا (رقم، سونا، جائیداد)؟',
    fields: [['inflow_gifts', 'Value of gifts received', 'ملنے والے تحائف کی مالیت', '7037']] },
  { id: 'inherit', q: 'Did you inherit money or property?', ur: 'کیا آپ کو وراثت میں رقم یا جائیداد ملی؟',
    fields: [['inflow_inheritance', 'Value inherited', 'وراثت میں ملنے والی مالیت', '7036']] },
  { id: 'remit', q: 'Did you receive money from abroad (foreign remittance)?', ur: 'کیا آپ کو بیرونِ ملک سے رقم موصول ہوئی (فارن ریمیٹنس)؟',
    fields: [['inflow_foreign_remittance', 'Amount received', 'موصول ہونے والی رقم', '7035']] },
  { id: 'gift_out', q: 'Did you give a gift to someone?', ur: 'کیا آپ نے کسی کو تحفہ دیا؟',
    fields: [['outflow_gifts', 'Value of gifts given', 'دیے گئے تحائف کی مالیت', '7091']] },
  { id: 'family', q: 'Do family members (spouse, parents, children) pay part of the household expenses?', ur: 'کیا گھر کے دوسرے افراد (شریکِ حیات، والدین، بچے) گھر کے خرچ کا کچھ حصہ ادا کرتے ہیں؟',
    fields: [['exp_family_contribution', 'Their contribution for the whole year', 'پورے سال میں ان کا حصہ', '7088']] },
  { id: 'household', q: 'Do you know how much your household spent this year?', ur: 'کیا آپ کو معلوم ہے کہ اس سال آپ کے گھر کا کتنا خرچ ہوا؟',
    no: 'No problem: FilerFlow works it out from your income and assets.', noUr: 'کوئی بات نہیں: فائلر فلو آپ کی آمدنی اور اثاثوں سے خود حساب لگا لے گا۔',
    fields: [['exp_other', 'Household expenses for the whole year (food, bills, fees, clothes ...)', 'پورے سال کے گھریلو اخراجات (کھانا، بل، فیس، کپڑے ...)', '7087']] },
  { id: 'sold', q: 'Did you sell anything (car, plot, gold) this year?', ur: 'کیا آپ نے اس سال کوئی چیز بیچی (گاڑی، پلاٹ، سونا)؟',
    fields: [['inflow_asset_sale', 'Money received from the sale', 'فروخت سے ملنے والی رقم', '7034']] },
  { id: 'zakat', q: 'Was Zakat deducted from your bank account, or did you pay Zakat to an approved fund?', ur: 'کیا آپ کے بینک اکاؤنٹ سے زکوٰۃ کٹی، یا آپ نے کسی منظور شدہ فنڈ میں زکوٰۃ دی؟',
    fields: [['zakat_paid', 'Zakat for the year', 'سال بھر کی زکوٰۃ', '9009']] },
  {
    id: 'assets', q: 'Did you own anything on 30 June besides your bank account (cash at home, gold, car, plot ...)?',
    ur: 'کیا 30 جون کو آپ کے پاس بینک اکاؤنٹ کے علاوہ کچھ اور تھا (گھر میں نقد رقم، سونا، گاڑی، پلاٹ ...)؟',
    fields: [['asset_cash_hand', 'Cash in hand', 'گھر میں نقد رقم', '7012'], ['asset_precious', 'Gold and jewellery (value)', 'سونا اور زیورات (مالیت)', '7009'],
      ['asset_vehicle', 'Motor vehicle (cost)', 'گاڑی (قیمتِ خرید)', '7008'], ['asset_property', 'House, flat, plot (cost)', 'مکان، فلیٹ، پلاٹ (قیمتِ خرید)', '7002'],
      ['asset_investment', 'Shares, savings certificates, funds', 'شیئرز، سیونگ سرٹیفکیٹ، فنڈز', '7006'], ['asset_other', 'Any other asset', 'کوئی اور اثاثہ', '7013'],
      ['asset_others_name', 'Assets in the name of a non-filer spouse / dependents', 'نان فائلر شریکِ حیات یا زیرِ کفالت افراد کے نام اثاثے', '7014']],
  },
]

export default function Questions({ workspaceId, onSaved, startOpen = false }) {
  const { t } = useLang()
  const [q, setQ] = useState(null)
  const [answers, setAnswers] = useState({})
  const [values, setValues] = useState({})
  const [open, setOpen] = useState(startOpen)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [i, setI] = useState(0)
  const [check, setCheck] = useState(false) // show red messages for the current question

  useEffect(() => {
    api(`/workspaces/${workspaceId}/return/questions`).then((d) => {
      setQ(d); setAnswers(d.answers || {})
      const v = { ...d.values }
      if (!v.previous_net_assets && d.suggested?.previous_net_assets) v.previous_net_assets = d.suggested.previous_net_assets
      setValues(v); if (!d.answered) setOpen(true)
    }).catch((e) => setError(e.message))
  }, [workspaceId])

  if (!q) return error ? <Alert type="error">{error}</Alert> : null
  const x = QUESTIONS[i]
  const a = answers[x.id]
  const noAmount = a === 'yes' && !x.fields.some(([k]) => Number(String(values[k] || '').replace(/,/g, '')) > 0)
  const problem = !a ? 'answer' : noAmount ? 'amount' : ''
  const last = i === QUESTIONS.length - 1

  const answer = (v) => { setAnswers((p) => ({ ...p, [x.id]: v })); setCheck(false) }

  const save = async () => {
    setBusy(true); setError('')
    const out = {}
    for (const y of QUESTIONS) {
      const ans = answers[y.id]
      if (!ans) continue
      for (const [k] of y.fields) out[k] = ans === 'yes' ? (values[k] || '0') : '0'
      if (y.id === 'household') out.auto_balance_expenses = ans !== 'yes'
    }
    try {
      const d = await api(`/workspaces/${workspaceId}/return/questions`, { method: 'PUT', body: { answers, values: out } })
      setQ(d); setOpen(false); setI(0); onSaved && onSaved(d)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const next = () => {
    if (problem) { setCheck(true); return }
    setCheck(false)
    if (last) save(); else setI(i + 1)
  }
  const back = () => { setCheck(false); setI(i - 1) }

  if (!open) {
    const yes = QUESTIONS.filter((y) => answers[y.id] === 'yes').map((y) => t(y.q, y.ur).replace(/[?؟]$/, ''))
    return (
      <div>
        <p style={{ marginTop: 0 }}>✓ {t('Answered', 'جواب دے دیے گئے')} {q.answered_at ? `(${fmtDateTime(q.answered_at)})` : ''}.{' '}
          {yes.length ? <>{t('You said yes to:', 'آپ نے "ہاں" کہا:')} {yes.join('; ')}.</> : t('You said no to every question.', 'آپ نے ہر سوال کا جواب "نہیں" دیا۔')}</p>
        <button className="btn btn-small" onClick={() => { setI(0); setOpen(true) }}>{t('Change my answers', 'جوابات تبدیل کریں')}</button>
      </div>
    )
  }
  return (
    <div className="q-wizard">
      <p className="hint" style={{ marginTop: 0 }}>{t('Your documents cannot show these things, but IRIS needs them for the wealth statement. Answer yes or no. Only fill in amounts for a yes.',
        'یہ باتیں آپ کے کاغذات سے معلوم نہیں ہوتیں، لیکن ویلتھ اسٹیٹمنٹ کے لیے IRIS کو ان کی ضرورت ہے۔ ہاں یا نہیں میں جواب دیں۔ رقم صرف "ہاں" کی صورت میں لکھیں۔')}</p>
      <Alert type="error" onClose={() => setError('')}>{error}</Alert>
      <div className="q-progress">
        <span>{t(`Question ${i + 1} of ${QUESTIONS.length}`, `سوال ${i + 1} از ${QUESTIONS.length}`)}</span>
        <div className="q-dots">
          {QUESTIONS.map((y, j) => (
            <button key={y.id} type="button" title={t(y.q, y.ur)} aria-label={`${j + 1}`}
              className={`${j === i ? 'cur' : ''} ${answers[y.id] ? 'done' : ''}`}
              disabled={j > i && !QUESTIONS.slice(0, j).every((z) => answers[z.id])}
              onClick={() => { setCheck(false); setI(j) }} />
          ))}
        </div>
      </div>
      <div className={`q-item q-card ${a === 'yes' ? 'on' : ''} ${check && problem ? 'q-missing' : ''}`}>
        <div className="q-head">
          <span className="q-text">{t(x.q, x.ur)}</span>
          <span className="q-yesno">
            <button type="button" className={a === 'yes' ? 'sel' : ''} onClick={() => answer('yes')}>{t('Yes', 'ہاں')}</button>
            <button type="button" className={a === 'no' ? 'sel' : ''} onClick={() => answer('no')}>{t('No', 'نہیں')}</button>
          </span>
        </div>
        {check && problem === 'answer' && <div className="field-error" role="alert">⚠ {t('Please choose Yes or No first.', 'پہلے "ہاں" یا "نہیں" منتخب کریں۔')}</div>}
        {a === 'no' && x.no && <div className="hint">{t(x.no, x.noUr)}</div>}
        {a === 'yes' && (
          <div className="q-fields">
            {x.fields.map(([k, label, ur, code]) => (
              <div key={k}>
                <label htmlFor={`q_${k}`}>{t(label, ur)}<span className="q-code">IRIS {code}</span></label>
                <MoneyInput id={`q_${k}`} value={values[k] || ''} onChange={(v) => { setValues((p) => ({ ...p, [k]: v })); setCheck(false) }} />
              </div>
            ))}
            {check && problem === 'amount' && <div className="field-error full" role="alert">⚠ {t('Please type the amount first, or choose No.', 'پہلے رقم لکھیں، یا "نہیں" منتخب کریں۔')}</div>}
          </div>
        )}
      </div>
      <StepNav onBack={i > 0 ? back : null} onNext={next} busy={busy}
        nextLabel={last ? (busy ? t('Saving...', 'محفوظ ہو رہا ہے...') : t('Save my answers', 'جوابات محفوظ کریں')) : null} />
    </div>
  )
}
