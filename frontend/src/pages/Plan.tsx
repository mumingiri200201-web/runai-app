import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Icon, Spinner, StatusPill, WorkoutSummaryLine } from '../components/ui'
import WorkoutSheet from '../components/WorkoutSheet'
import { api, type Plan, type Workout } from '../lib/api'
import { addDays, DOW, fmtDate, goalLabel, parseYmd, TYPES, ZCOLOR, zoneText } from '../lib/format'

function cellStyle(w: Workout): React.CSSProperties {
  const col = TYPES[w.type]?.color ?? '#999'
  if (w.type === 'rest') return { background: '#E5E0D5' }
  if (w.status === 'done') return { background: col }
  if (w.status === 'missed') return { background: 'repeating-linear-gradient(135deg,#F5C9CB 0 3px,#FBE1E2 3px 6px)', boxShadow: 'inset 0 0 0 1.5px #D23F47' }
  if (w.status === 'modified') return { background: col + '55', boxShadow: 'inset 0 0 0 1.5px #BF7A0C' }
  return { background: col + '38' }
}

export default function PlanPage() {
  const [p, setP] = useState<Plan | null>(null)
  const [week, setWeek] = useState<number | null>(null)
  const [sheet, setSheet] = useState<Workout | null>(null)
  const [busy, setBusy] = useState(false)
  const nav = useNavigate()
  const load = () => api.plan().then((x) => { setP(x); setWeek((cur) => cur ?? (x.weeks.find((w) => x.today >= w.start && x.today <= addDays(w.start, 6))?.i ?? 0)) })
  useEffect(() => { load() }, [])
  if (!p || week == null) return <Spinner />

  const wk = p.weeks[week] ?? p.weeks[0]
  const curW = p.weeks.find((w) => p.today >= w.start && p.today <= addDays(w.start, 6))
  const list = p.workouts.filter((w) => w.week_index === wk.i)
  const byId = new Map(p.workouts.map((w) => [`${w.week_index}-${parseYmd(w.date).getDay()}`, w]))
  const adj = p.adjustments[0]
  const busyWeek = async () => { setBusy(true); try { await api.adapt('busy'); await load() } finally { setBusy(false) } }

  return (
    <div className="view">
      <div className="eyebrow">Training plan · {p.weeks.length} weeks</div>
      <div className="h1" style={{ marginTop: 8 }}>{goalLabel(p.goal)}</div>

      {adj && (
        <div className="card" style={{ marginTop: 20, borderColor: '#E8C98C', background: '#FBF3E2' }}>
          <div className="row between"><div className="eyebrow" style={{ color: '#8A5600' }}>Plan adapted · {fmtDate(adj.date)}</div><span className="ai-badge" style={{ color: '#8A5600' }}>↻ Adaptive</span></div>
          <p className="small" style={{ marginTop: 8 }}>{adj.reason}</p>
          {adj.changes.map((c, i) => <div className="tiny" style={{ marginTop: 4 }} key={i}><b>{fmtDate(c.date)}</b> · <s className="muted">{c.from}</s> → <b>{c.to}</b></div>)}
          <button className="btn btn-ink btn-s" style={{ marginTop: 12 }} onClick={() => nav('/coach', { state: { ask: `Can you explain why my plan was changed on ${fmtDate(adj.date)}? (${adj.reason})` } })}><Icon.spark size={16} /> Ask coach why</button>
        </div>
      )}

      <div className="sec" style={{ marginTop: 22 }}>
        <div className="sec-h"><div className="h3">Overview</div><div className="tiny muted">tap any day</div></div>
        <div className="card">
          <div className="heat">
            <div />{DOW.map((d) => <div key={d} className="wl" style={{ textAlign: 'center' }}>{d[0]}</div>)}
            {p.weeks.map((W) => [
              <div key={'l' + W.i} className="wl">W{W.i + 1}</div>,
              ...[1, 2, 3, 4, 5, 6, 0].map((jsDay) => {
                const w = byId.get(`${W.i}-${jsDay}`)
                return w ? <button key={w.id} className={`c ${w.date === p.today ? 'today' : ''}`} style={cellStyle(w)} onClick={() => setSheet(w)} aria-label={`${w.date} ${w.title} ${w.status}`} /> : <div key={`${W.i}-${jsDay}`} />
              }),
            ])}
          </div>
          <div className="legend wrap" style={{ marginTop: 12 }}>
            <span><i className="sw" style={{ background: '#2E47FF' }} />Done</span><span><i className="sw" style={{ background: '#2E47FF38' }} />Planned</span>
            <span><i className="sw" style={{ background: '#FBE1E2', boxShadow: 'inset 0 0 0 1.5px #D23F47' }} />Missed</span>
            <span><i className="sw" style={{ boxShadow: 'inset 0 0 0 1.5px #BF7A0C' }} />Adjusted</span><span><i className="sw" style={{ background: '#E5E0D5' }} />Rest</span>
          </div>
        </div>
      </div>

      <div className="sec">
        <div className="chips">{p.weeks.map((W) => <button key={W.i} className={`chip ${W.i === wk.i ? 'on' : ''}`} onClick={() => setWeek(W.i)}>W{W.i + 1}{curW && W.i === curW.i ? ' · now' : ''}</button>)}</div>
        <div className="row between" style={{ margin: '16px 0 4px' }}>
          <div><div className="eyebrow">{wk.phase} phase</div><div className="h2" style={{ marginTop: 4 }}>Week of {fmtDate(wk.start, { day: 'numeric', month: 'long' })}</div></div>
          <div style={{ textAlign: 'right' }}><div className="num" style={{ fontSize: 30 }}>{wk.actual_km}<span style={{ fontSize: 15, color: 'var(--ink3)' }}>/{wk.target_km}</span></div><div className="tiny muted">km</div></div>
        </div>
        <div className="card" style={{ padding: '2px 14px' }}>
          {list.map((w) => (
            <button className="li" key={w.id} onClick={() => setSheet(w)}>
              <div className={`daybox ${w.date === p.today ? 'today-ring' : ''}`}><div className="d">{fmtDate(w.date, { weekday: 'short' })}</div><div className="n">{parseYmd(w.date).getDate()}</div></div>
              <span className="tbar" style={{ background: TYPES[w.type]?.color }} />
              <div className="grow"><div className="h3" style={{ fontSize: 15 }}>{w.title}</div><WorkoutSummaryLine w={w} /></div>
              {w.type !== 'rest' && <StatusPill status={w.status} />}
            </button>
          ))}
        </div>
        {curW && wk.i === curW.i && <button className="btn btn-g btn-full" style={{ marginTop: 12 }} onClick={busyWeek} disabled={busy}>{busy ? 'Adapting…' : 'I have a busy week — lighten it'}</button>}
      </div>

      <div className="sec">
        <div className="sec-h"><div className="h3">Your pace zones</div><div className="tiny muted">per km</div></div>
        <div className="card"><table className="tbl"><tbody>
          {['recovery', 'easy', 'long', 'steady', 'tempo', 'interval', 'race'].map((k) => <tr key={k}><td><span className="dot" style={{ background: ZCOLOR[k], marginRight: 8 }} />{k === 'race' ? 'Goal race pace' : k[0].toUpperCase() + k.slice(1)}</td><td>{zoneText(p.zones[k])}</td></tr>)}
        </tbody></table></div>
      </div>
      {sheet && <WorkoutSheet w={sheet} today={p.today} onClose={() => setSheet(null)} />}
    </div>
  )
}
