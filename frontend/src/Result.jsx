import { useEffect, useMemo, useState } from 'react'
import { useT } from './App.jsx'
import { post, stream } from './api.js'
import Chat from './Chat.jsx'

const pct = (x) => `${Math.round(x * 100)}%`

/** Split the message into runs, each tagged with the red flag and model weight covering it. */
function segments(text, flags, attribution) {
  const flagAt = new Array(text.length).fill(-1)
  flags.forEach((f, i) => { for (let c = f.start; c < f.end; c++) flagAt[c] = i })
  const weightAt = new Array(text.length).fill(0)
  attribution.forEach((a) => { for (let c = a.start; c < a.end; c++) weightAt[c] = Math.max(weightAt[c], a.weight) })
  const bucket = (w) => (w > 0.66 ? 3 : w > 0.33 ? 2 : w > 0 ? 1 : 0)
  const out = []
  for (let c = 0; c < text.length; c++) {
    const key = `${flagAt[c]}|${bucket(weightAt[c])}`
    const last = out[out.length - 1]
    if (last && last.key === key) last.text += text[c]
    else out.push({ key, text: text[c], flag: flags[flagAt[c]], heat: bucket(weightAt[c]) })
  }
  return out
}

function Highlighted({ text, flags, attribution }) {
  const { t } = useT()
  const segs = useMemo(() => segments(text, flags, attribution), [text, flags, attribution])
  return (
    <p className="message" dir="auto">
      {segs.map((s, i) => s.flag ? (
        <mark key={i} className={`flag ${s.flag.strong ? 'strong' : ''} heat-${s.heat}`} title={t.rules[s.flag.rule] || s.flag.reason}>{s.text}</mark>
      ) : s.heat ? (
        <span key={i} className={`heat heat-${s.heat}`}>{s.text}</span>
      ) : <span key={i}>{s.text}</span>)}
    </p>
  )
}

function Meter({ value, verdict, label }) {
  return (
    <div className="meter">
      <div className="meter-label"><span>{label}</span><strong>{pct(value)}</strong></div>
      <div className="meter-track" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value * 100)} aria-label={label}>
        <div className={`meter-fill v-${verdict}`} style={{ width: pct(Math.max(value, 0.02)) }} />
        <span className="tick" style={{ left: '40%' }} aria-hidden="true" />
        <span className="tick" style={{ left: '70%' }} aria-hidden="true" />
      </div>
    </div>
  )
}

function useSpeech(lang) {
  const [speaking, setSpeaking] = useState(false)
  useEffect(() => () => speechSynthesis.cancel(), [])
  const speak = (text) => {
    if (!('speechSynthesis' in window)) return
    speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    const voices = speechSynthesis.getVoices()
    // few systems ship a Nepali voice; Hindi voices read Devanagari closely enough
    const want = lang === 'ne' ? ['ne', 'hi'] : ['en']
    u.voice = want.map((p) => voices.find((v) => v.lang.toLowerCase().startsWith(p))).find(Boolean) || null
    u.lang = u.voice?.lang || (lang === 'ne' ? 'ne-NP' : 'en-US')
    u.rate = 0.9
    u.onend = u.onerror = () => setSpeaking(false)
    setSpeaking(true)
    speechSynthesis.speak(u)
  }
  return { speaking, speak, stop: () => { speechSynthesis.cancel(); setSpeaking(false) } }
}

function Feedback({ r }) {
  const { t } = useT()
  const [state, setState] = useState('ask') // ask | wrong | done
  const [label, setLabel] = useState('')
  const [consent, setConsent] = useState(false)
  const send = (correct, lbl) => post('/api/feedback', {
    predicted: r.verdict, correct, label: lbl || (correct ? r.scam_type || 'safe' : null),
    text: consent ? r.text : null, consent,
  }).then(() => setState('done')).catch(() => setState('done'))

  if (state === 'done') return <p className="note">{t.thanks}</p>
  return (
    <div className="feedback">
      <span>{t.wasRight}</span>
      {state === 'ask' ? (
        <>
          <button className="secondary small" onClick={() => send(true)}>{t.yes}</button>
          <button className="secondary small" onClick={() => setState('wrong')}>{t.no}</button>
        </>
      ) : (
        <form className="wrong" onSubmit={(e) => { e.preventDefault(); send(false, label || null) }}>
          <label>{t.whatWasIt}{' '}
            <select value={label} onChange={(e) => setLabel(e.target.value)}>
              <option value="">—</option>
              {Object.entries(t.types).filter(([k]) => k !== 'unknown').map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label className="consent">
            <input type="checkbox" checked={consent} disabled={!label} onChange={(e) => setConsent(e.target.checked)} />
            {t.shareText}
          </label>
          <button className="secondary small" type="submit">{t.sendFeedback}</button>
        </form>
      )}
    </div>
  )
}

export default function Result({ r, fromImage }) {
  const { lang, t } = useT()
  const [explanation, setExplanation] = useState(r.explanation)
  const [byLLM, setByLLM] = useState(false)
  const [reportMsg, setReportMsg] = useState('')
  const reportable = r.indicators.filter((i) => !(i.kind === 'url' && i.risk < 0.1))
  const { speaking, speak, stop } = useSpeech(lang)

  useEffect(() => {
    const ctrl = new AbortController()
    let text = ''
    // the server streams the LLM answer, or sends the same template as one chunk when no model runs
    stream('/api/explain', { text: r.text, verdict: r.verdict, scam_type: r.scam_type, lang }, (e) => {
      if (e.delta) setExplanation((text += e.delta))
      if (e.done) setByLLM(e.generated_by === 'llm')
    }, ctrl.signal).catch(() => {})
    return () => ctrl.abort()
  }, [r, lang])

  async function report() {
    if (!reportable.length) return setReportMsg(t.reportNothing)
    try {
      const { saved } = await post('/api/report', { indicators: reportable.map(({ kind, value }) => ({ kind, value })), scam_type: r.scam_type })
      setReportMsg(t.reported(saved))
    } catch (e) { setReportMsg(e.message) }
  }

  const v = r.verdict
  return (
    <article className={`result v-${v}`} aria-labelledby="verdict">
      <header className="verdict">
        <div>
          <h2 id="verdict">{t.verdict[v]}</h2>
          {r.scam_type && <p className="type">{t.types[r.scam_type]}</p>}
          <p className="lead">{t.verdictLead[v]}</p>
        </div>
        <Meter value={r.risk} verdict={v} label={t.risk} />
      </header>

      <div className="tools">
        <button className="secondary" onClick={() => speaking ? stop() : speak(`${t.verdict[v]}. ${t.verdictLead[v]} ${explanation}`)}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4Zm12.5 3a4.5 4.5 0 0 0-2.5-4v8a4.5 4.5 0 0 0 2.5-4Z" fill="currentColor" /></svg>
          {speaking ? t.stop : t.readAloud}
        </button>
        {v !== 'safe' && <button className="danger" onClick={report}>{t.report}</button>}
        {reportMsg && <p className="note" role="status">{reportMsg}</p>}
      </div>

      <section>
        <h3>{fromImage ? t.readText : t.yourMessage}</h3>
        <Highlighted text={r.text} flags={r.red_flags} attribution={r.attribution} />
        {(r.red_flags.length > 0 || r.attribution.length > 0) && (
          <div className="legend" aria-hidden="true">
            <span><mark className="flag strong">abc</mark> {t.legendFlag}</span>
            <span><span className="heat heat-3">abc</span> {t.legendModel}</span>
          </div>
        )}
        {r.red_flags.length > 0 && (
          <ul className="flags">
            {[...new Map(r.red_flags.map((f) => [f.rule, f])).values()].map((f) => (
              <li key={f.rule} className={f.strong ? 'strong' : ''}><q dir="auto">{f.phrase}</q> {t.rules[f.rule] || f.reason}</li>
            ))}
          </ul>
        )}
      </section>

      {r.indicators.length > 0 && (
        <section>
          <h3>{t.linksTitle}</h3>
          <ul className="indicators">
            {r.indicators.map((i) => (
              <li key={i.value} className={i.risk >= 0.5 ? 'bad' : i.risk !== undefined && i.risk < 0.1 ? 'good' : ''}>
                <div className="ind-head">
                  <span className="kind">{t.kinds[i.kind]}</span>
                  <code>{i.value}</code>
                  {i.risk !== undefined && <span className="ind-risk">{i.risk < 0.1 ? t.official : `${t.risk} ${pct(i.risk)}`}</span>}
                </div>
                {i.imitates && <p className="imitates">{t.imitates(i.imitates)}</p>}
                {i.codes?.filter(([c]) => c === 'brand' || c === 'lookalike').map(([c, ...args]) => <p key={c} className="fine">{t.linkReasons[c](...args)}</p>)}
                {i.codes?.some(([c]) => t.linkReasons[c] && c !== 'brand' && c !== 'lookalike') && (
                  <ul className="reasons">
                    {i.codes.filter(([c]) => t.linkReasons[c] && c !== 'brand' && c !== 'lookalike')
                      .map(([c, ...args]) => <li key={c}>{t.linkReasons[c](...args)}</li>)}
                  </ul>
                )}
                <p className={`reports${i.reports ? ' some' : ''}`}>{t.reports(i.reports)}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h3>{t.whyTitle}</h3>
        <p className="explain" dir="auto">{explanation}</p>
        {byLLM && <p className="fine">{t.aiWritten}</p>}
      </section>

      <section>
        <h3>{t.stepsTitle}</h3>
        <ol className="steps">{r.next_steps.map((s) => <li key={s}>{s}</li>)}</ol>
        <p className="fine">{t.sourcesTitle}: {r.sources.map((s) => `${s.title} (${s.source})`).join('; ')}</p>
      </section>

      <details className="how">
        <summary>{t.howTitle}</summary>
        <p className="fine">{t.howIntro}</p>
        <div className="signals">
          {r.signals.map((s) => <Meter key={s.name} value={s.risk} verdict={s.risk >= 0.7 ? 'likely_scam' : s.risk >= 0.4 ? 'suspicious' : 'safe'} label={t.signal[s.name]} />)}
        </div>
      </details>

      <Feedback r={r} />
      <Chat context={r.text} scamType={r.scam_type} />
    </article>
  )
}
