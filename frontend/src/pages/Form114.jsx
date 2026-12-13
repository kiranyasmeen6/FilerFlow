import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, fmtDate, fmtDateTime } from '../api'
import { Logo } from '../components/Layout'
import { Alert, Steps } from '../components/ui'
import { AutoBalance, Reconciliation, ReturnStatusBadge } from './TaxReturn'
import { IrisMenu, IrisPage, normaliseForm, rs } from '../components/IrisForm'
import { StepNav, useLang } from '../i18n'

export default function Form114() {
  const { returnId } = useParams()
  const [r, setR] = useState(null)
  const [error, setError] = useState('')
  const [onlyValues, setOnlyValues] = useState(false)
  const [page, setPage] = useState('salary')
  const [showAll, setShowAll] = useState(false)
  const { t } = useLang()

  useEffect(() => { api(`/returns/${returnId}`).then(setR).catch((e) => setError(e.message)) }, [returnId])

  if (!r) return <>{error ? <Alert type="error">{error}</Alert> : <p>Loading...</p>}</>
  const c = r.computation
  const s = c.summary
  const bal = Number(s.balance)
  const errors = c.issues.filter((x) => x.level === 'error')
  const pages = normaliseForm(c.form)
  const did = [...(s.tax_assumed || []), ...(c.reconciliation.adjustments || [])]
  const SHOWN = ['TAX_ASSUMED', 'AUTO_RECONCILE', 'AUTO_EXPENSES']
  const notes = c.issues.filter((x) => x.level !== 'error' && !SHOWN.includes(x.code))
  const cur = pages.some((p) => p.id === page) ? page : pages[0]?.id
  const pi = pages.findIndex((p) => p.id === cur)
  const go = (id) => { setPage(id); document.querySelector('.iris-form .iris2-layout')?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }

  return (
    <>
      <div className="page-title no-print">
        <h1>{t('Form 114(1): Tax Year', 'فارم 114(1): ٹیکس سال')} {r.tax_year}</h1>
        <span className="crumb"><Link to="/">My Tax Years</Link> › <Link to={`/tax-year/${r.workspace_id}`}>Tax Year {r.tax_year}</Link> › <Link to={`/tax-year/${r.workspace_id}/return`}>Tax return</Link> › Form 114(1) v{r.version_number}</span>
      </div>
      <div className="no-print"><Steps current={3} /></div>
      {r.rules_updated && r.is_latest && <Alert type="warn">{t('The tax rules for this year were updated after this form was prepared. ', 'اس فارم کے بعد اس سال کے ٹیکس قواعد بدل گئے ہیں۔ ')}<Link to={`/tax-year/${r.workspace_id}/return`}>{t('Calculate again', 'دوبارہ حساب لگائیں')}</Link>{t(' to use the newest rules.', '')}</Alert>}
      {!r.is_latest && <Alert type="info">This is an older version (v{r.version_number}). <Link to={`/tax-year/${r.workspace_id}/return`}>Open the tax return</Link> to see the latest one.</Alert>}
      <div className={`result-card no-print ${bal > 0 ? 'pay' : ''}`}>
        <div>
          <div className="big">{bal > 0 ? `${t('Tax to pay', 'ادا کرنے والا ٹیکس')}: Rs ${rs(bal)}` : bal < 0 ? `${t('Refund', 'واپسی')}: Rs ${rs(-bal)}` : t('Nothing to pay', 'کچھ ادا نہیں کرنا')}</div>
          <div className="sub">{bal > 0 ? t('Pay this with a PSID from IRIS before you submit the return.', 'ریٹرن جمع کرنے سے پہلے IRIS سے PSID بنا کر یہ رقم ادا کریں۔')
            : bal < 0 ? t('More tax was deducted than due. You can claim it back in IRIS.', 'واجب سے زیادہ ٹیکس کٹا ہے۔ آپ IRIS میں اس کی واپسی کا دعویٰ کر سکتے ہیں۔')
            : t('Your employer and bank already deducted your tax before paying you.', 'آپ کا ٹیکس آجر اور بینک پہلے ہی کاٹ چکے ہیں۔')}</div>
          {did.length > 0 && (
            <details className="did" style={{ marginTop: '.4rem' }}>
              <summary>{t(`What FilerFlow worked out for you (${did.length})`, `فائلر فلو نے آپ کے لیے کیا کیا (${did.length})`)}</summary>
              <ul className="did-list">{did.map((x, i) => <li key={i}><b>Rs {rs(x.amount)}</b> · {x.code}: {x.reason}</li>)}</ul>
            </details>
          )}
        </div>
        <span style={{ flex: 1 }} />
        <button className="btn btn-primary btn-big" onClick={() => document.querySelector('.iris-form')?.scrollIntoView({ behavior: 'smooth' })}>{t('Show the IRIS form', 'IRIS فارم دکھائیں')} ›</button>
      </div>

      {errors.length > 0 ? (
        <Alert type="error"><b>Not ready for IRIS yet.</b> Fix these first, then calculate again:
          <ul>{errors.map((x, i) => <li key={i}>{x.message}</li>)}</ul>
          <Link className="btn btn-small" to={`/tax-year/${r.workspace_id}/return`}>Go back and fix</Link></Alert>
      ) : (
        <Alert type="success"><b>{t('Ready.', 'تیار ہے۔')}</b> {t('All checks passed and the unreconciled amount is 0. Log in to IRIS and type each value into the field with the same code.', 'تمام جانچ مکمل ہے اور غیر مطابقت صفر ہے۔ IRIS میں لاگ اِن کریں اور ہر رقم اسی کوڈ والے خانے میں لکھیں۔')}</Alert>
      )}

      {notes.length > 0 && (
        <details className="docs-details no-print" style={{ marginBottom: '1rem' }}>
          <summary>{t(`Good to know (${notes.length})`, `جاننا مفید ہے (${notes.length})`)}</summary>
          <ul>{notes.map((x, i) => <li key={i}>{x.message}</li>)}</ul>
        </details>
      )}
      <div className="form-toolbar no-print">
        <label className="check"><input type="checkbox" checked={onlyValues} onChange={(e) => setOnlyValues(e.target.checked)} /> {t('Show only lines with an amount', 'صرف رقم والی لائنیں دکھائیں')}</label>
        <label className="check"><input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> {t('Show all pages at once', 'تمام صفحات ایک ساتھ دکھائیں')}</label>
        <span style={{ flex: 1 }} />
        <Link className="btn" to={`/tax-year/${r.workspace_id}/return`}>{t('Edit values', 'رقوم تبدیل کریں')}</Link>
        <button className="btn btn-primary" onClick={() => window.print()}>{t('Print / Save as PDF', 'پرنٹ / PDF محفوظ کریں')}</button>
      </div>

      <div className="iris-form">
        <div className="iris-form-head">
          <Logo size={54} />
          <div className="iris-form-title">
            <div className="t1">Return of Income Filed Voluntarily for Complete Year</div>
            <div className="t2">Section 114(1): individual deriving income from salary · Tax Year {r.tax_year}</div>
            <div className="t3">Prepared with FilerFlow (a preparation copy, not filed with FBR)</div>
          </div>
          <div className="iris-form-status"><ReturnStatusBadge status={r.return_status} /><div>Version {r.version_number}</div></div>
        </div>

        <table className="iris-info">
          <tbody>
            <tr><th>Name</th><td>{r.taxpayer.name}</td><th>CNIC / NTN</th><td>{r.taxpayer.cnic || <span className="muted">missing</span>}</td></tr>
            <tr><th>Tax year</th><td>{r.tax_year}</td><th>Period</th><td>{fmtDate(r.period_start)} to {fmtDate(r.period_end)}</td></tr>
            <tr><th>Employer</th><td>{c.inputs.employer_name || '—'}{c.inputs.employer_ntn ? ` (NTN ${c.inputs.employer_ntn})` : ''}</td><th>Prepared on</th><td>{fmtDateTime(r.created_at)}</td></tr>
            <tr><th>Address</th><td>{r.taxpayer.address || '—'}</td><th>Tax rules</th><td>Tax Year {r.rule_set.tax_year}, version {r.rule_set.version}</td></tr>
          </tbody>
        </table>

        <div className="iris-totals">
          <div><span>Taxable Income (9100)</span><b>{rs(s.taxable_income)}</b></div>
          <div><span>Tax Chargeable (9200)</span><b>{rs(s.tax_chargeable)}</b></div>
          <div><span>Withholding Income Tax (9201)</span><b>{rs(s.tax_paid)}</b></div>
          <div className={bal > 0 ? 'pay' : 'refund'}><span>{bal > 0 ? 'Payable (9203)' : bal < 0 ? 'Refundable (9210)' : 'Balance'}</span><b>{rs(Math.abs(bal))}</b></div>
          <div className={Number(s.unreconciled) === 0 ? 'ok' : 'bad'}><span>Unreconciled (703000)</span><b>{rs(s.unreconciled)}</b></div>
        </div>

        <div className="iris2-layout">
          {!showAll && <IrisMenu current={cur} onSelect={setPage} />}
          <div className="iris2-main">
            {pages.map((p) => {
              const visible = showAll || p.id === cur
              return (
                <section key={p.id} className={`iris-section ${visible ? '' : 'screen-hidden'}`}>
                  <div className="iris2-crumb">{p.group} › <b>{p.title}</b></div>
                  <IrisPage page={p} onlyValues={onlyValues} />
                </section>
              )
            })}
            {!showAll && pi >= 0 && (
              <div className="no-print">
                <StepNav onBack={pi > 0 ? () => go(pages[pi - 1].id) : null}
                  onNext={pi < pages.length - 1 ? () => go(pages[pi + 1].id) : null}
                  nextLabel={pi < pages.length - 1 ? `${t('Next', 'اگلا')}: ${pages[pi + 1].title}` : null}
                  info={t(`Page ${pi + 1} of ${pages.length}`, `صفحہ ${pi + 1} از ${pages.length}`)} />
                {pi === pages.length - 1 && <p className="hint" style={{ textAlign: 'right' }}>{t('This is the last page. Print it or enter the values in IRIS.', 'یہ آخری صفحہ ہے۔ اسے پرنٹ کریں یا رقوم IRIS میں درج کریں۔')}</p>}
              </div>
            )}
          </div>
        </div>

        <section className="iris-section">
          <div className="iris-section-head"><h2>Reconciliation working</h2><span className="iris-tab">Check</span></div>
          <AutoBalance adjustments={c.reconciliation.adjustments} />
          <Reconciliation r={c.reconciliation} />
        </section>

        <section className="iris-section">
          <div className="iris-section-head"><h2>Tax computation working</h2><span className="iris-tab">Check</span></div>
          <table className="iris-table">
            <tbody>
              {c.steps.map((st, i) => (
                <tr key={i}><td className="code">{st.code || ''}</td><td>{st.label}<div className="iris-note">{st.detail}</div></td><td className="num">{rs(st.amount)}</td></tr>
              ))}
            </tbody>
          </table>
          <p className="iris-note">Rules: {r.rule_set.source_reference}</p>
        </section>
      </div>

      <div className="panel no-print">
        <div className="panel-head"><h2>{t('How to enter this in IRIS', 'اسے IRIS میں کیسے درج کریں')}</h2></div>
        <div className="panel-body">
          <ol className="iris-howto">
            <li>Log in to IRIS and open <b>Declaration</b> › <b>Return of Income</b>, choose <b>114(1) for complete year</b> and Tax Year {r.tax_year}.</li>
            <li>The menu on the left of this form is the same as in IRIS. Open each page in IRIS and type the numbers from the same page here, code by code. Use ⧉ to copy a number.</li>
            <li><b>Employment › Salary:</b> codes 1009, 1049, 1010, 1089. <b>Employment › Tax Deductions:</b> 64020004 (salary u/s 149).</li>
            <li><b>Tax Chargeable / Payments:</b> Zakat under 9009; other withholding and bank profit (Final Tax) under Withholding Tax. Check that Computations shows the same 9200 and 9210 / 9203.</li>
            <li><b>116 - Wealth Statement:</b> each asset (cash in hand 7012, bank accounts 7030, gold 7009 ...), payables 7021, then on Reconciliation of Net Assets: last year's net assets 703002, inflows 7034 to 7088, household expenses 7087, loan repaid 7098, gift 7091.</li>
            <li>Press <b>Calculate</b> in IRIS. The Unreconciled Amount (703000) must be 0, like here. Where a code is shown as "—", pick the line in IRIS by its description.</li>
          </ol>
        </div>
      </div>
    </>
  )
}
