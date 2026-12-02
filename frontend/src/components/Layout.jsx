import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'

const ROLE_LABEL = { TAXPAYER: 'Taxpayer', CONSULTANT: 'Tax Consultant', ADMIN: 'Administrator' }
const SIZES = [1, 1.15, 1.3]

// FilerFlow's own emblem: a round seal (gold ring, blue centre) with a document and tick.
export function Logo({ size = 48 }) {
  return (
    <svg className="brand-mark" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <circle cx="32" cy="32" r="31" fill="#f2b632" />
      <circle cx="32" cy="32" r="27" fill="#fff" />
      <circle cx="32" cy="32" r="24" fill="#13529c" />
      <path d="M22 15h14l7 7v27H22z" fill="#fff" />
      <path d="M36 15v7h7" fill="#cfe0f5" />
      <path d="M26 26h9M26 31h12" stroke="#13529c" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M26.5 39.5l4.5 4.5 8.5-9.5" stroke="#f2b632" strokeWidth="3.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Brand() {
  return (
    <div className="brand">
      <Logo />
      <div>
        <div className="brand-name">Filer<span>Flow</span></div>
        <div className="brand-tag">Income Tax Return Preparation Assistant</div>
      </div>
    </div>
  )
}

export function TextSize() {
  const [size, setSize] = useState(() => Number(localStorage.getItem('ff_text') || 1))
  useEffect(() => {
    document.documentElement.style.setProperty('--text-scale', size)
    localStorage.setItem('ff_text', size)
  }, [size])
  return (
    <div className="text-size" aria-label="Text size">
      <span>Text size</span>
      {SIZES.map((s, i) => (
        <button key={s} className={s === size ? 'active' : ''} onClick={() => setSize(s)} style={{ fontSize: `${12 + i * 3}px` }}
          aria-label={['Normal', 'Large', 'Extra large'][i]}>A</button>
      ))}
    </div>
  )
}

export function Footer() {
  return (
    <footer className="footer">
      <span>© {new Date().getFullYear()} FilerFlow</span>
      <span className="footer-sep">|</span>
      <span>Income Tax Return Preparation Assistant</span>
    </footer>
  )
}

export default function Layout({ children }) {
  const { me, logout } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const role = me.user.role
  const tin = me.taxpayer_profile?.taxpayer_identification_number

  const menu = [
    { to: '/', label: role === 'TAXPAYER' ? 'My Tax Years' : role === 'ADMIN' ? 'Admin Dashboard' : 'Consultant Home', icon: '▦' },
    { to: '/profile', label: 'My Profile', icon: '☺' },
    { to: '/help', label: 'Help & Guide', icon: '?' },
  ]

  return (
    <div className="app">
      <header className="topbar">
        <button className="menu-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label="Menu">☰</button>
        <Brand />
        <div className="topbar-right">
          <TextSize />
          <div className="user-box">
            <div className="user-name">{me.user.full_name}</div>
            <div className="user-meta">{ROLE_LABEL[role]}{tin ? ` · ${tin}` : ''}</div>
          </div>
          <button className="btn btn-logout" onClick={async () => { await logout(); navigate('/login') }}>Logout</button>
        </div>
      </header>
      <div className="subbar">
        <span>Welcome, <b>{me.user.full_name}</b></span>
        <span className="subbar-date">{new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</span>
      </div>
      <div className="shell">
        <nav className={`sidebar ${menuOpen ? 'open' : ''}`} onClick={() => setMenuOpen(false)}>
          <div className="sidebar-title">Menu</div>
          {menu.map((m) => (
            <NavLink key={m.to} to={m.to} end className={({ isActive }) => `side-link ${isActive ? 'active' : ''}`}>
              <span className="side-icon">{m.icon}</span>{m.label}
            </NavLink>
          ))}
          {role === 'TAXPAYER' && (
            <div className="side-soon">
              <div className="sidebar-title">Coming in next release</div>
              <div className="side-link disabled"><span className="side-icon">∑</span>Tax Calculation</div>
              <div className="side-link disabled"><span className="side-icon">⚖</span>Wealth Statement</div>
              <div className="side-link disabled"><span className="side-icon">✉</span>Consultant Review</div>
            </div>
          )}
        </nav>
        <main className="content">{children}</main>
      </div>
      <Footer />
    </div>
  )
}
