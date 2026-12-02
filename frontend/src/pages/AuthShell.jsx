import { Brand, Footer, TextSize } from '../components/Layout'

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
  return (
    <div className="app auth-page">
      <header className="topbar">
        <Brand />
        <div className="topbar-right"><TextSize /></div>
      </header>
      <div className="subbar"><span>Prepare your income tax return the easy way</span><span className="subbar-date">Tax Year 2026: 1 July 2025 to 30 June 2026</span></div>

      <section className="hero">
        <div className="hero-inner">
          <div className="hero-text">
            <span className="hero-pill">Tax Year 2026 is open</span>
            <h1>Your income tax return,<br /><span>made simple.</span></h1>
            <p>Upload your salary slips and bank statements. FilerFlow reads them, organises the figures by tax year
              and gets you ready to file with confidence.</p>
            <ul className="hero-checks">
              <li>No tax knowledge needed</li>
              <li>Works with every Pakistani bank</li>
              <li>Your data stays private</li>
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
        <h2>How it works</h2>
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
        <div className="banks-title">Bank statements we can read</div>
        <div className="bank-chips">{BANKS.map((b) => <span key={b}>{b}</span>)}<span>and more</span></div>
      </section>

      <Footer />
    </div>
  )
}
