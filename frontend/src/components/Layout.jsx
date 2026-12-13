import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { LangSwitch, useLang } from '../i18n'

const ROLE_LABEL = { TAXPAYER: ['Taxpayer', 'ٹیکس دہندہ'], CONSULTANT: ['Tax Consultant', 'ٹیکس کنسلٹنٹ'], ADMIN: ['Administrator', 'ایڈمنسٹریٹر'] }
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
  const { t } = useLang()
  return (
    <div className="brand">
      <Logo />
      <div>
        <div className="brand-name">Filer<span>Flow</span></div>
        <div className="brand-tag">{t('Income Tax Return Preparation Assistant', 'انکم ٹیکس ریٹرن کی تیاری میں مددگار')}</div>
      </div>
    </div>
  )
}

export function TextSize() {
  const { t } = useLang()
  const [size, setSize] = useState(() => Number(localStorage.getItem('ff_text') || 1))
  useEffect(() => {
    document.documentElement.style.setProperty('--text-scale', size)
    localStorage.setItem('ff_text', size)
  }, [size])
  return (
    <div className="text-size" aria-label="Text size">
      <span>{t('Text size', 'حروف کا سائز')}</span>
      {SIZES.map((s, i) => (
        <button key={s} className={s === size ? 'active' : ''} onClick={() => setSize(s)} style={{ fontSize: `${12 + i * 3}px` }}
          aria-label={['Normal', 'Large', 'Extra large'][i]}>A</button>
      ))}
    </div>
  )
}

export function Footer() {
  const { t } = useLang()
  return (
    <footer className="footer">
      <span>© {new Date().getFullYear()} FilerFlow</span>
      <span className="footer-sep">|</span>
      <span>{t('Income Tax Return Preparation Assistant', 'انکم ٹیکس ریٹرن کی تیاری میں مددگار')}</span>
    </footer>
  )
}

export default function Layout({ children }) {
  const { me, logout } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const { t, lang } = useLang()
  const role = me.user.role
  const tin = me.taxpayer_profile?.taxpayer_identification_number

  const menu = [
    { to: '/', label: role === 'TAXPAYER' ? t('My Tax Years', 'میرے ٹیکس سال') : role === 'ADMIN' ? t('Admin Dashboard', 'ایڈمن ڈیش بورڈ') : t('Consultant Home', 'کنسلٹنٹ ہوم'), icon: '▦' },
    ...(role === 'CONSULTANT' ? [{ to: '/verification', label: t('My Verification', 'میری تصدیق'), icon: '✔' }, { to: '/tax-rules', label: t('Check Tax Rules', 'ٹیکس قواعد کی جانچ'), icon: '§' }] : []),
    ...(role !== 'CONSULTANT' ? [{ to: '/consultants', label: t('Verified Consultants', 'تصدیق شدہ کنسلٹنٹس'), icon: '✔' }] : []),
    { to: '/profile', label: t('My Profile', 'میری پروفائل'), icon: '☺' },
    { to: '/help', label: t('Help & Guide', 'مدد اور رہنمائی'), icon: '?' },
  ]

  return (
    <div className="app">
      <header className="topbar">
        <button className="menu-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label="Menu">☰</button>
        <Brand />
        <div className="topbar-right">
          <LangSwitch />
          <TextSize />
          <div className="user-box">
            <div className="user-name">{me.user.full_name}</div>
            <div className="user-meta">{t(...(ROLE_LABEL[role] || [role]))}{tin ? <> · <bdi dir="ltr">{tin}</bdi></> : ''}</div>
          </div>
          <button className="btn btn-logout" onClick={async () => { await logout(); navigate('/login') }}>{t('Logout', 'لاگ آؤٹ')}</button>
        </div>
      </header>
      <div className="subbar">
        <span>{t('Welcome', 'خوش آمدید')}, <b>{me.user.full_name}</b></span>
        <span className="subbar-date">{new Date().toLocaleDateString(lang === 'ur' ? 'ur-PK' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</span>
      </div>
      <div className="shell">
        <nav className={`sidebar ${menuOpen ? 'open' : ''}`} onClick={() => setMenuOpen(false)}>
          <div className="sidebar-title">{t('Menu', 'مینو')}</div>
          {menu.map((m) => (
            <NavLink key={m.to} to={m.to} end className={({ isActive }) => `side-link ${isActive ? 'active' : ''}`}>
              <span className="side-icon">{m.icon}</span>{m.label}
            </NavLink>
          ))}
        </nav>
        <main className="content">{children}</main>
      </div>
      <Footer />
    </div>
  )
}
