import { createContext, useCallback, useContext, useEffect, useState } from 'react'

// English / Urdu switch, like the language choice in IRIS. The person picks one; it is remembered on this computer.
export const LANG_KEY = 'filerflow_lang'
export const getLang = () => (localStorage.getItem(LANG_KEY) === 'ur' ? 'ur' : 'en')
// usable outside React too (e.g. messages built in auth.jsx)
export const tr = (en, ur) => (getLang() === 'ur' && ur ? ur : en)

const LangContext = createContext({ lang: 'en', setLang: () => {}, t: (en) => en })

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(getLang)
  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.classList.toggle('lang-ur', lang === 'ur')
  }, [lang])
  // another tab switched language: follow it
  useEffect(() => {
    const onStorage = (e) => { if (e.key === LANG_KEY) setLangState(getLang()) }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])
  const setLang = useCallback((l) => { localStorage.setItem(LANG_KEY, l); setLangState(l) }, [])
  const t = useCallback((en, ur) => (lang === 'ur' && ur ? ur : en), [lang])
  return <LangContext.Provider value={{ lang, setLang, t }}>{children}</LangContext.Provider>
}

export const useLang = () => useContext(LangContext)

export function LangSwitch() {
  const { lang, setLang } = useLang()
  return (
    <div className="lang-switch" role="group" aria-label="Language / زبان">
      <button type="button" className={lang === 'en' ? 'active' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>English</button>
      <button type="button" className={lang === 'ur' ? 'active' : ''} onClick={() => setLang('ur')} aria-pressed={lang === 'ur'} lang="ur">اردو</button>
    </div>
  )
}

// Next / Back bar shown at the bottom of every step (like IRIS)
export function StepNav({ onBack, onNext, nextLabel, backLabel, nextDisabled, busy, info }) {
  const { t } = useLang()
  return (
    <div className="step-nav">
      {onBack ? <button type="button" className="btn" onClick={onBack}>‹ {backLabel || t('Back', 'پیچھے')}</button> : <span />}
      {info && <span className="step-nav-info">{info}</span>}
      {onNext ? <button type="button" className="btn btn-primary" onClick={onNext} disabled={nextDisabled || busy}>{nextLabel || t('Next', 'اگلا')} ›</button> : <span />}
    </div>
  )
}

// Red message under a field that must be filled first
export function FieldError({ show, children }) {
  const { t } = useLang()
  if (!show) return null
  return <div className="field-error" role="alert">⚠ {children || t('Please fill this first.', 'پہلے یہ خانہ پُر کریں۔')}</div>
}
