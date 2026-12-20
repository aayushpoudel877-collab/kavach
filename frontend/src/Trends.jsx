import { useEffect, useState } from 'react'
import { useT } from './App.jsx'
import { get } from './api.js'

const pct = (x) => `${(x * 100).toFixed(1)}%`

/** Single-series column chart with a per-bar hover/focus tooltip. */
function Columns({ data, label }) {
  const [hover, setHover] = useState(null)
  const max = Math.max(1, ...data.map((d) => d.count))
  const W = 600, H = 160, gap = 2, bw = W / data.length
  const ticks = [...new Set([0, Math.ceil(max / 2), max])]
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W + 28} ${H + 24}`} role="img" aria-label={label}>
        {ticks.map((v) => {
          const y = H - (v / max) * H
          return (
            <g key={v} className="grid">
              <line x1={28} x2={W + 28} y1={y} y2={y} />
              <text x={22} y={y + 4} textAnchor="end">{v}</text>
            </g>
          )
        })}
        {data.map((d, i) => {
          const h = (d.count / max) * H
          const x = 28 + i * bw
          return (
            <g key={d.day} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(i)} onBlur={() => setHover(null)} tabIndex={d.count ? 0 : -1}
              aria-label={`${d.day}: ${d.count}`}>
              <rect className="hit" x={x} y={0} width={bw} height={H} />
              {d.count > 0 && <rect className="bar" x={x + gap / 2} y={H - h} width={bw - gap} height={h} rx={Math.min(4, (bw - gap) / 2)} />}
            </g>
          )
        })}
        <text x={28} y={H + 18} className="axis">{data[0]?.day.slice(5)}</text>
        <text x={W + 28} y={H + 18} className="axis" textAnchor="end">{data[data.length - 1]?.day.slice(5)}</text>
      </svg>
      {hover !== null && (
        <div className="tip" style={{ left: `${((28 + (hover + 0.5) * bw) / (W + 28)) * 100}%` }}>
          <strong>{data[hover].count}</strong> {data[hover].day}
        </div>
      )}
    </figure>
  )
}

function Bars({ rows }) {
  const max = Math.max(1, ...rows.map((r) => r.n))
  return (
    <ul className="hbars">
      {rows.map((r) => (
        <li key={r.key} title={`${r.label}: ${r.n}`}>
          <span className="hb-label">{r.label}</span>
          <span className="hb-track"><span className="hb-bar" style={{ width: `${(r.n / max) * 100}%` }} /></span>
          <span className="hb-n">{r.n}</span>
        </li>
      ))}
    </ul>
  )
}

function Lookup() {
  const { t } = useT()
  const [q, setQ] = useState('')
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  async function go(e) {
    e.preventDefault()
    setErr('')
    setRes(null)
    try { setRes(await get(`/api/lookup?q=${encodeURIComponent(q)}`)) } catch (x) { setErr(x.message) }
  }
  return (
    <section className="panel">
      <h2>{t.lookupTitle}</h2>
      <p className="fine">{t.lookupHint}</p>
      <form onSubmit={go} className="chat-form">
        <label htmlFor="lk" className="visually-hidden">{t.lookupTitle}</label>
        <input id="lk" value={q} onChange={(e) => setQ(e.target.value)} placeholder="98XXXXXXXX / example.com" maxLength={300} />
        <button className="primary" disabled={!q.trim()}>{t.lookup}</button>
      </form>
      {err && <p className="error" role="alert">{err}</p>}
      {res && (
        <div className={`lookup ${res.reports || res.risk >= 0.5 ? 'bad' : ''}`} role="status">
          <p><span className="kind">{t.kinds[res.kind]}</span> <code>{res.value}</code></p>
          <p><strong>{t.reports(res.reports)}</strong>{res.last_reported ? ` · ${res.last_reported}` : ''}</p>
          {res.risk !== undefined && <p>{res.risk < 0.1 ? t.official : `${t.risk}: ${Math.round(res.risk * 100)}%`}{res.imitates ? ` · ${t.imitates(res.imitates)}` : ''}</p>}
        </div>
      )}
    </section>
  )
}

export default function Trends() {
  const { t } = useT()
  const [s, setS] = useState(null)
  const [table, setTable] = useState(false)
  useEffect(() => { get('/api/stats').then(setS).catch(() => setS({ error: true })) }, [])
  if (!s) return <p className="loading">…</p>
  if (s.error) return <p className="error">{t.errorGeneric}</p>

  const total = s.last_30_days.reduce((a, d) => a + d.count, 0)
  const types = Object.entries(s.by_type).map(([k, n]) => ({ key: k, label: t.types[k] || k, n }))
  const checks = Object.values(s.checks_30_days || {}).reduce((a, b) => a + b, 0)
  const m = s.model

  return (
    <div className="trends">
      <h1>{t.trendsTitle}</h1>
      <p className="lead">{t.trendsIntro}</p>
      <p className="stat"><strong>{checks}</strong> {t.checks}</p>

      <section className="panel">
        <h2>{t.perDay}</h2>
        {total ? <Columns data={s.last_30_days} label={t.perDay} /> : <p className="fine">{t.noReports}</p>}
        {total > 0 && (
          <>
            <button className="link-btn" onClick={() => setTable(!table)}>{table ? t.hideTable : t.showTable}</button>
            {table && (
              <table><thead><tr><th>{t.day}</th><th>{t.count}</th></tr></thead>
                <tbody>{s.last_30_days.filter((d) => d.count).map((d) => <tr key={d.day}><td>{d.day}</td><td>{d.count}</td></tr>)}</tbody></table>
            )}
          </>
        )}
      </section>

      {types.length > 0 && (
        <section className="panel">
          <h2>{t.byType}</h2>
          <Bars rows={types} />
        </section>
      )}

      {s.top.length > 0 && (
        <section className="panel">
          <h2>{t.topReported}</h2>
          <ol className="toplist">{s.top.map((x) => <li key={x.value}><span className="kind">{t.kinds[x.kind]}</span> <code>{x.value}</code> <span>{t.reports(x.reports)}</span></li>)}</ol>
        </section>
      )}

      <Lookup />

      {m && (
        <section className="panel">
          <h2>{t.modelTitle}</h2>
          <p className="fine">{t.modelIntro} ({m.data.test_messages} / {m.data.messages})</p>
          <table>
            <thead><tr><th>{t.col.model}</th><th>{t.col.recall}</th><th>{t.col.fa}</th><th>{t.col.auc}</th><th>{t.col.f1}</th></tr></thead>
            <tbody>
              {['ensemble', 'transformer', 'classical', 'rules'].map((k) => (
                <tr key={k} className={k === 'ensemble' ? 'em' : ''}>
                  <td>{k === 'ensemble' ? t.combined : t.signal[k]}</td>
                  <td>{pct(m[k].scam_recall)}</td><td>{pct(m[k].safe_false_alarm)}</td><td>{m[k].auc.toFixed(3)}</td><td>{m[k].macro_f1 !== undefined ? m[k].macro_f1.toFixed(2) : '–'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  )
}
