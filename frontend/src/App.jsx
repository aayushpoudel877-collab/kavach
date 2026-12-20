import { createContext, useContext, useEffect, useState } from 'react'
import { STRINGS } from './i18n.js'
import Check from './Check.jsx'
import Trends from './Trends.jsx'

const Lang = createContext({ lang: 'en', t: STRINGS.en })
export const useT = () => useContext(Lang)

const route = () => (location.hash === '#/trends' ? 'trends' : 'check')

export default function App() {
  const [lang, setLang] = useState(() => localStorage.getItem('kavach-lang') || (navigator.language.startsWith('ne') ? 'ne' : 'en'))
  const [page, setPage] = useState(route)
  useEffect(() => {
    const on = () => setPage(route())
    addEventListener('hashchange', on)
    return () => removeEventListener('hashchange', on)
  }, [])
  useEffect(() => {
    localStorage.setItem('kavach-lang', lang)
    document.documentElement.lang = lang
  }, [lang])
  const t = STRINGS[lang]

  return (
    <Lang.Provider value={{ lang, t }}>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <a className="brand" href="#/" aria-label="Kavach home">
          <svg viewBox="0 0 32 36" width="28" height="32" aria-hidden="true">
            <path d="M16 1 3 6v10c0 9 5.6 15.6 13 19 7.4-3.4 13-10 13-19V6L16 1Z" fill="var(--brand)" />
            <path d="m10 18 4.2 4.2L22.5 13" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <span>Kavach <span className="brand-ne" lang="ne">कवच</span></span>
        </a>
        <nav aria-label="Pages">
          <a href="#/" aria-current={page === 'check' ? 'page' : undefined}>{t.navCheck}</a>
          <a href="#/trends" aria-current={page === 'trends' ? 'page' : undefined}>{t.navTrends}</a>
        </nav>
        <div className="lang" role="group" aria-label="Language">
          <button aria-pressed={lang === 'ne'} onClick={() => setLang('ne')} lang="ne">नेपाली</button>
          <button aria-pressed={lang === 'en'} onClick={() => setLang('en')}>English</button>
        </div>
      </header>
      <main id="main">{page === 'trends' ? <Trends /> : <Check />}</main>
      <footer className="foot">
        <p>{t.disclaimer}</p>
        <p>{t.privacy} <a href="https://github.com/aayushpoudel877-collab/kavach">Source code</a></p>
      </footer>
    </Lang.Provider>
  )
}
