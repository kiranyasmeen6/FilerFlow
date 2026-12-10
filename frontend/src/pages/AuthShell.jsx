import { Brand, Footer, TextSize } from '../components/Layout'
import { LangSwitch, useLang } from '../i18n'

const FEATURES = [
  ['🔒', 'Bank-grade security', 'Every file is encrypted with AES-256 and fingerprinted with SHA-256.'],
  ['📄', 'Reads any document', 'Salary slips, bank statements, bills and tax certificates: photo, PDF, Word or Excel.'],
  ['📅', 'Every tax year', 'A separate, organised workspace for Tax Year 2026, 2027 and beyond.'],
  ['👍', 'Simple for everyone', 'Large text, plain language and step-by-step guidance for all ages.'],
]
const STEPS = [
  ['1', 'Open your tax year', 'Tax Year 2026 covers 1 July 2025 to 30 June 2026.'],
  ['2', 'Upload documents', 'Drag and drop, or take a photo with your phone.'],
  ['3', 'Check the numbers', 'FilerFlow reads the amounts. You confirm or correct them.'],
]
const BANKS = ['HBL', 'UBL', 'MCB', 'Meezan', 'Allied', 'Alfalah', 'NBP', 'Faysal', 'Askari', 'Bank AL Habib', 'Standard Chartered', 'JazzCash', 'Easypaisa']

export default function AuthShell({ children }) {
  const { t, lang } = useLang()
  return (
    <div className="app auth-page">
      <header className="topbar">
        <Brand />
        <div className="topbar-right"><LangSwitch /><TextSize /></div>
      </header>
      <div className="subbar"><span>{t('Prepare your income tax return the easy way', 'اپنی انکم ٹیکس ریٹرن آسانی سے تیار کریں')}</span><span className="subbar-date">Tax Year 2026: 1 July 2025 to 30 June 2026</span></div>

      <section className="hero">
        <div className="hero-inner">
          <div className="hero-text">
            <span className="hero-pill">{t('Tax Year 2026 is open', 'ٹیکس سال 2026 کھلا ہے')}</span>
            {lang === 'ur' ? <h1>آپ کی انکم ٹیکس ریٹرن،<br /><span>اب آسان۔</span></h1> : <h1>Your income tax return,<br /><span>made simple.</span></h1>}
            <p>{t('Upload your salary slips and bank statements. FilerFlow reads them, organises the figures by tax year and gets you ready to file with confidence.',
              'اپنی تنخواہ کی سلپس اور بینک اسٹیٹمنٹس اپ لوڈ کریں۔ فائلر فلو انہیں پڑھ کر ٹیکس سال کے حساب سے ترتیب دیتا ہے اور آپ کو اعتماد سے ریٹرن جمع کرانے کے لیے تیار کرتا ہے۔')}</p>
            <ul className="hero-checks">
              <li>{t('No tax knowledge needed', 'ٹیکس کی معلومات کی ضرورت نہیں')}</li>
              <li>{t('Works with every Pakistani bank', 'ہر پاکستانی بینک کے ساتھ کام کرتا ہے')}</li>
              <li>{t('Your data stays private', 'آپ کا ڈیٹا محفوظ اور نجی رہتا ہے')}</li>
            </ul>
          </div>
          <div className="auth-card">{children}</div>
        </div>
      </section>

      <section className="features">
        {FEATURES.map(([icon, title, text]) => (
          <div className="feature" key={title}>
            <div className="feature-icon">{icon}</div>
            <h3>{title}</h3>
            <p>{text}</p>
          </div>
        ))}
      </section>

      <section className="how">
        <h2>{t('How it works', 'یہ کیسے کام کرتا ہے')}</h2>
        <div className="how-steps">
          {STEPS.map(([n, t, d]) => (
            <div className="how-step" key={n}>
              <div className="how-num">{n}</div>
              <div><b>{t}</b><p>{d}</p></div>
            </div>
          ))}
        </div>
      </section>

      <section className="banks">
        <div className="banks-title">{t('Bank statements we can read', 'جن بینکوں کی اسٹیٹمنٹ ہم پڑھ سکتے ہیں')}</div>
        <div className="bank-chips">{BANKS.map((b) => <span key={b}>{b}</span>)}<span>{t('and more', 'اور مزید')}</span></div>
      </section>

      <Footer />
    </div>
  )
}
