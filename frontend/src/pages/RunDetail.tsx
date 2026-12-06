import { useEffect, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Icon, Md, RouteMap, Spinner, Splits, Typing, TypePill } from '../components/ui'
import { api, type Run } from '../lib/api'
import { fmtDate, fmtDur, fmtPace } from '../lib/format'

function Elevation({ el }: { el: number[] }) {
  if (el.length < 3) return null
  const W = 340, H = 60, lo = Math.min(...el) - 2, hi = Math.max(...el) + 2
  const pts = el.map((v, i) => `${((i / (el.length - 1)) * W).toFixed(1)},${(H - ((v - lo) / (hi - lo)) * (H - 6)).toFixed(1)}`).join(' ')
  return <svg viewBox={`0 0 ${W} ${H}`} width="100%" preserveAspectRatio="none" role="img" aria-label="Elevation profile"><polygon points={`0,${H} ${pts} ${W},${H}`} fill="#E4E8FF" /><polyline points={pts} fill="none" stroke="#2E47FF" strokeWidth="1.5" /></svg>
}

export default function RunDetail() {
  const { id } = useParams()
  const [sp] = useSearchParams()
  const isNew = sp.get('new') === '1'
  const nav = useNavigate()
  const [r, setR] = useState<Run | null>(null)
  const [err, setErr] = useState('')
  const [regen, setRegen] = useState(false)
  useEffect(() => { api.run(Number(id)).then(setR).catch((e) => setErr(e.message)) }, [id])
  if (err) return <div className="view"><div className="err">{err}</div></div>
  if (!r) return <Spinner />

  const del = async () => { if (window.confirm('Delete this run permanently?')) { await api.deleteRun(r.id); nav('/progress', { replace: true }) } }
  const regenerate = async () => { setRegen(true); try { setR(await api.regenerateAnalysis(r.id)) } finally { setRegen(false) } }
  const adjs = r.analysis?.adjustments.filter((a) => a.changes.length) ?? []

  return (
    <div className="view" style={{ paddingBottom: 40 }}>
      <div className="row between"><button className="iconbtn" onClick={() => (isNew ? nav('/') : nav(-1))} aria-label="Back"><Icon.back size={18} /></button><TypePill type={r.type} /></div>
      <div className="eyebrow" style={{ marginTop: 18 }}>{isNew ? 'Run saved · ' : ''}{fmtDate(r.date, { weekday: 'long', day: 'numeric', month: 'long' })} · {new Date(r.started_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div>
      <div className="h1" style={{ marginTop: 6 }}>{r.title}</div>
      <div className="row" style={{ gap: 24, marginTop: 16 }}>
        <div><div className="num" style={{ fontSize: 44 }}>{r.distance_km}</div><div className="tiny muted">km</div></div>
        <div><div className="num" style={{ fontSize: 44 }}>{fmtDur(r.duration_sec)}</div><div className="tiny muted">time</div></div>
        <div><div className="num" style={{ fontSize: 44 }}>{fmtPace(r.avg_pace_sec)}</div><div className="tiny muted">avg /km</div></div>
      </div>

      {r.prs.length > 0 && <div className="card" style={{ marginTop: 16, background: 'var(--ink)', color: '#fff', border: 0 }}><div className="row"><span style={{ color: '#FFD15C' }}><Icon.trophy size={22} /></span><b>New personal record{r.prs.length > 1 ? 's' : ''}: {r.prs.join(', ')}</b></div></div>}

      <div className="card" style={{ marginTop: 16 }}>
        <div className="eyebrow">Planned vs actual</div>
        <div className={`h2 cls-${r.classification}`} style={{ marginTop: 6 }}>{r.classification_label}</div>
        {r.workout && <div className="tiny muted" style={{ marginTop: 3 }}>Prescribed: {r.workout.orig_title || r.workout.title}</div>}
        <p className="small" style={{ marginTop: 6 }}>{r.class_detail}</p>
        {r.rpe && <div className="row wrap" style={{ marginTop: 10, gap: 6 }}><span className="pill st-rest">RPE {r.rpe}/10</span><span className="pill st-rest">{r.condition}</span></div>}
        {r.notes && <p className="small muted" style={{ marginTop: 8 }}>“{r.notes}”</p>}
      </div>

      <div className="card" style={{ marginTop: 12, borderColor: 'var(--acc)', boxShadow: 'inset 0 0 0 1px var(--acc)' }}>
        <div className="row between"><div className="ai-badge"><Icon.spark size={14} /> Coach feedback</div>
          <button className="link" onClick={regenerate} disabled={regen}>{regen ? '…' : 'Regenerate'}</button></div>
        <div className="msgbody" style={{ marginTop: 10, fontSize: 14.5 }}>{regen ? <Typing /> : r.analysis ? <Md text={r.analysis.text} /> : <p className="small muted">No analysis yet.</p>}</div>
        {r.analysis?.source === 'rules' && <p className="tiny muted" style={{ marginTop: 8 }}>Rules-based feedback (AI model not configured on the server).</p>}
      </div>

      {adjs.map((a) => (
        <div key={a.id} className="card" style={{ marginTop: 12, borderColor: '#E8C98C', background: '#FBF3E2' }}>
          <div className="eyebrow" style={{ color: '#8A5600' }}>↻ Plan adapted</div>
          <p className="small" style={{ marginTop: 6 }}>{a.reason}</p>
          {a.changes.map((c, i) => <div className="tiny" style={{ marginTop: 4 }} key={i}><b>{fmtDate(c.date)}</b> · <s className="muted">{c.from}</s> → <b>{c.to}</b></div>)}
        </div>
      ))}

      <RouteMap pts={r.route} />
      <div className="stats">
        <div className="stat"><div className="eyebrow">Avg speed</div><div className="num" style={{ fontSize: 28 }}>{r.avg_speed_kmh}<span style={{ fontSize: 14, color: 'var(--ink3)' }}> km/h</span></div></div>
        <div className="stat"><div className="eyebrow">Max speed</div><div className="num" style={{ fontSize: 28 }}>{r.max_speed_kmh}<span style={{ fontSize: 14, color: 'var(--ink3)' }}> km/h</span></div></div>
        <div className="stat"><div className="eyebrow">Elevation gain</div><div className="num" style={{ fontSize: 28 }}>{r.elevation_gain_m}<span style={{ fontSize: 14, color: 'var(--ink3)' }}> m</span></div></div>
        <div className="stat"><div className="eyebrow">Calories</div><div className="num" style={{ fontSize: 28 }}>{r.calories_est}<span style={{ fontSize: 14, color: 'var(--ink3)' }}> kcal</span></div><div className="sub">estimated</div></div>
      </div>
      <p className="tiny muted" style={{ marginTop: 8 }}>{r.source === 'gps' ? 'Distance, pace and route measured from device GPS.' : 'Recorded with simulated GPS.'} Calories are an estimate from body weight and distance.</p>
      {r.elevation.length > 2 && <div className="sec" style={{ marginTop: 20 }}><div className="sec-h"><div className="h3">Elevation</div></div><div className="card" style={{ padding: 12 }}><Elevation el={r.elevation} /></div></div>}
      <div className="sec" style={{ marginTop: 20 }}>
        <div className="sec-h"><div className="h3">Splits</div>{r.pacing && <span className={`pill ${r.pacing.kind === 'positive' ? 'tone-warn' : 'tone-good'}`}>{r.pacing.kind} split</span>}</div>
        <Splits splits={r.splits} pattern={r.pacing} />
      </div>
      <button className="btn btn-g btn-full" style={{ marginTop: 20 }} onClick={() => nav('/coach', { state: { ask: `Talk me through my ${r.title} on ${fmtDate(r.date)} — what does it say about my training?` } })}><Icon.spark size={18} /> Discuss with coach</button>
      <button className="btn btn-full" style={{ marginTop: 8, color: 'var(--bad)' }} onClick={del}>Delete run</button>
    </div>
  )
}
