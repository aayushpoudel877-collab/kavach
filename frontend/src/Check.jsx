import { useEffect, useRef, useState } from 'react'
import { useT } from './App.jsx'
import { checkImage, get, post } from './api.js'
import Result from './Result.jsx'

export default function Check() {
  const { lang, t } = useT()
  const [text, setText] = useState('')
  const [shot, setShot] = useState(null) // { file, url }
  const [canRead, setCanRead] = useState(false) // can this server read screenshots?
  const [examples, setExamples] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [dragging, setDragging] = useState(false)
  const fileInput = useRef(null)
  const resultRef = useRef(null)

  useEffect(() => { get('/api/examples').then(setExamples).catch(() => {}) }, [])
  useEffect(() => { get('/api/health').then((h) => setCanRead(h.screenshots)).catch(() => {}) }, [])

  // Android share target and links: /?text=... fills the box and checks at once
  useEffect(() => {
    const q = new URLSearchParams(location.search)
    const shared = [q.get('title'), q.get('text'), q.get('url')].filter(Boolean).join(' ').trim()
    if (shared) {
      history.replaceState(null, '', location.pathname + location.hash)
      setText(shared)
      run(shared, null)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => shot && URL.revokeObjectURL(shot.url), [shot])

  async function run(msg = text, image = shot) {
    if (!msg.trim() && !image) return setError(canRead ? t.errorEmpty : t.errorEmptyText)
    setBusy(true)
    setError('')
    setResult(null)
    try {
      const r = image ? await checkImage(image.file, lang) : await post('/api/check', { text: msg, lang })
      setResult({ ...r, text: r.ocr_text || msg.trim() })
      requestAnimationFrame(() => resultRef.current?.focus())
    } catch (e) {
      setError(e.message || t.errorGeneric)
    } finally {
      setBusy(false)
    }
  }

  function attach(file) {
    if (!canRead || !file || !file.type.startsWith('image/')) return
    setShot({ file, url: URL.createObjectURL(file) })
    setError('')
  }

  function onPaste(e) {
    const img = canRead && [...e.clipboardData.items].find((i) => i.type.startsWith('image/'))
    if (img) {
      e.preventDefault()
      attach(img.getAsFile())
    }
  }

  return (
    <>
      <section className="ask" aria-labelledby="ask-title">
        <h1 id="ask-title">{t.tagline}</h1>
        <form
          onSubmit={(e) => { e.preventDefault(); run() }}
          className={`bubble${dragging ? ' dragging' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDragging(canRead) }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); attach(e.dataTransfer.files[0]) }}
        >
          <label htmlFor="msg" className="label">{t.inputLabel}</label>
          <p id="msg-hint" className="hint">{canRead ? t.inputHint : t.inputHintText}</p>
          {shot ? (
            <div className="shot">
              <img src={shot.url} alt="" />
              <button type="button" className="link-btn" onClick={() => setShot(null)}>{t.removeShot}</button>
            </div>
          ) : (
            <textarea
              id="msg" value={text} maxLength={2000} rows={5} placeholder={t.placeholder}
              aria-describedby="msg-hint" onChange={(e) => setText(e.target.value)} onPaste={onPaste}
              onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) run() }}
            />
          )}
          <div className="row">
            <button type="submit" className="primary" disabled={busy}>
              {busy ? (shot ? t.reading : t.checking) : t.check}
            </button>
            {canRead && !shot && (
              <>
                <button type="button" className="secondary" onClick={() => fileInput.current.click()}>
                  <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M4 5h3l2-2h6l2 2h3a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Zm8 3.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9Z" fill="currentColor" /></svg>
                  {t.addShot}
                </button>
                <input ref={fileInput} type="file" accept="image/png,image/jpeg,image/webp" hidden
                  onChange={(e) => attach(e.target.files[0])} />
              </>
            )}
            <span className="count" aria-live="polite">{!shot && text.length > 1800 ? `${text.length}/2000` : ''}</span>
          </div>
          {error && <p className="error" role="alert">{error}</p>}
        </form>
        {examples.length > 0 && (
          <div className="examples">
            <span>{t.tryOne}</span>
            {examples.map((ex, i) => (
              <button key={i} type="button" className="chip" onClick={() => { setShot(null); setText(ex); run(ex, null) }}>
                {t.examples[i] || `#${i + 1}`}
              </button>
            ))}
          </div>
        )}
      </section>
      <div ref={resultRef} tabIndex={-1} className="result-anchor" aria-live="polite">
        {result && <Result key={result.text + lang} r={result} fromImage={!!result.ocr_text} />}
      </div>
    </>
  )
}
