import { useRef, useState } from 'react'
import { useT } from './App.jsx'
import { stream } from './api.js'

export default function Chat({ context, scamType }) {
  const { lang, t } = useT()
  const [messages, setMessages] = useState([]) // {role, content, offline?}
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const list = useRef(null)

  async function ask(e) {
    e.preventDefault()
    const question = q.trim()
    if (!question || busy) return
    const history = [...messages, { role: 'user', content: question }]
    setMessages([...history, { role: 'assistant', content: '' }])
    setQ('')
    setBusy(true)
    let answer = ''
    const update = (patch) => setMessages((m) => [...m.slice(0, -1), { ...m[m.length - 1], ...patch }])
    try {
      await stream('/api/chat', { messages: history.map(({ role, content }) => ({ role, content })), context, scam_type: scamType, lang }, (ev) => {
        if (ev.delta) update({ content: (answer += ev.delta) })
        if (ev.done) update({ offline: ev.generated_by !== 'llm' })
        list.current?.lastElementChild?.scrollIntoView({ block: 'nearest' })
      })
    } catch (err) {
      update({ content: err.message || t.errorGeneric })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="chat" aria-labelledby="chat-title">
      <h3 id="chat-title">{t.askTitle}</h3>
      {messages.length > 0 && (
        <ol className="turns" ref={list} aria-live="polite">
          {messages.map((m, i) => (
            <li key={i} className={m.role}>
              <span className="who">{m.role === 'user' ? t.you : t.kavach}</span>
              <p dir="auto">{m.content || '…'}</p>
              {m.offline && <p className="fine">{t.offlineAnswer}</p>}
            </li>
          ))}
        </ol>
      )}
      <form onSubmit={ask} className="chat-form">
        <label htmlFor="q" className="visually-hidden">{t.askTitle}</label>
        <input id="q" value={q} maxLength={2000} onChange={(e) => setQ(e.target.value)} placeholder={t.askPlaceholder} aria-describedby="q-hint" />
        <button className="primary" disabled={busy || !q.trim()}>{t.ask}</button>
      </form>
      <p id="q-hint" className="fine">{t.askHint}</p>
    </section>
  )
}
