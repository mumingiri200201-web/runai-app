import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Icon, Segments, Spinner, TypePill } from '../components/ui'
import WorkoutSheet from '../components/WorkoutSheet'
import { api, type Dashboard, type Workout } from '../lib/api'
import { fmtDate, fmtDur, fmtPace, goalLabel, initials, TYPES } from '../lib/format'

export default function Today() {
  const [d, setD] = useState<Dashboard | null>(null)
  const [err, setErr] = useState('')
  const [sheet, setSheet] = useState<Workout | null>(null)
  const nav = useNavigate()
  const load = () => api.dashboard().then(setD).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  if (err) return <div className="view"><div className="err">{err}</div></div>
  if (!d) return <Spinner />

  const hr = new Date().getHours()
  const greet = hr < 5 ? 'Late night' : hr < 12 ? 'Good morning' : hr < 18 ? 'Good afternoon' : 'Good evening'
  const days = d.goal.days_to_race
  const w = d.today_workout
  const L = d.load

  return (
    <div className="view">
      <div className="row between" style={{ alignItems: 'flex-start' }}>
        <div><div className="eyebrow">{fmtDate(d.today, { weekday: 'long', day: 'numeric', month: 'long' })}</div><div className="h1" style={{ marginTop: 8 }}>{greet},<br />{d.name || 'runner'}.</div></div>
        <Link className="avatar" to="/profile" aria-label="Profile">{initials(d.name)}</Link>
      </div>

      <div className="hero">
        <svg className="hero-lines" width="220" height="220" viewBox="0 0 220 220" aria-hidden="true">{[0, 1, 2, 3, 4].map((i) => <ellipse key={i} cx="150" cy="70" rx={30 + i * 22} ry={20 + i * 17} fill="none" stroke="#2E47FF" strokeWidth="1.3" transform="rotate(-18 150 70)" />)}</svg>
        <div className="eyebrow">Goal</div>
        <div className="h2" style={{ marginTop: 6, position: 'relative' }}>{goalLabel(d.goal)}</div>
        <div className="row" style={{ marginTop: 16, alignItems: 'flex-end', gap: 16, position: 'relative' }}>
          {days != null
            ? <div><div className="num" style={{ fontSize: 64 }}>{days >= 14 ? Math.floor(days / 7) : Math.max(0, days)}</div><div className="tiny" style={{ color: '#9FA1AB', marginTop: 4 }}>{days >= 14 ? 'weeks to go' : days === 0 ? 'race day!' : 'days to go'}</div></div>
            : <div><div className="num" style={{ fontSize: 64 }}>{d.plan.week_number}</div><div className="tiny" style={{ color: '#9FA1AB', marginTop: 4 }}>week of {d.plan.weeks}</div></div>}
          <div className="grow" style={{ paddingBottom: 6 }}>
            {d.goal.race_date && <div className="small" style={{ color: '#C9CAD1' }}>{fmtDate(d.goal.race_date, { weekday: 'short', day: 'numeric', month: 'long' })}</div>}
            <div className="tiny" style={{ color: '#9FA1AB', margin: '8px 0 6px' }}>Plan progress · {Math.round(d.plan.progress * 100)}%</div>
            <div className="bar"><i style={{ width: `${d.plan.progress * 100}%` }} /></div>
          </div>
        </div>
      </div>

      {!w || w.type === 'rest' ? (
        <div className="wcard">
          <span className="pill st-rest">Today</span>
          <div className="h1" style={{ marginTop: 12 }}>Rest day</div>
          <p className="muted small" style={{ marginTop: 8 }}>Adaptation happens during rest. Sleep, eat well, and keep moving lightly if you like.</p>
          {d.next_workout && <><div className="hr" /><button className="row" style={{ width: '100%' }} onClick={() => setSheet(d.next_workout)}>
            <span className="dot" style={{ background: TYPES[d.next_workout.type].color }} />
            <div className="grow"><div className="tiny muted">Next · {fmtDate(d.next_workout.date)}</div><div className="h3">{d.next_workout.title}</div></div><span className="link">View</span></button></>}
          <button className="btn btn-g btn-full" style={{ marginTop: 14 }} onClick={() => nav('/run')}>Log a free run anyway</button>
        </div>
      ) : w.status === 'done' ? (
        <div className="wcard">
          <div className="row between"><span className="pill st-done">Today · Done</span><span className={`small cls-${w.classification}`}><b>{w.classification_label}</b></span></div>
          <div className="h1" style={{ marginTop: 12 }}>{w.title}</div>
          <button className="btn btn-ink btn-full" style={{ marginTop: 16 }} onClick={() => nav(`/runs/${w.run_id}`)}>See analysis</button>
        </div>
      ) : (
        <div className="wcard" style={{ borderColor: 'var(--ink)' }}>
          <div className="row between"><TypePill type={w.type} prefix="Today" />{w.status === 'modified' && <span className="pill st-modified">Adjusted</span>}</div>
          <div className="h1" style={{ marginTop: 12 }}>{w.title}</div>
          <div className="row" style={{ gap: 22, marginTop: 14 }}>
            <div><div className="num" style={{ fontSize: 40 }}>{w.distance_km}</div><div className="tiny muted">km total</div></div>
            {w.target_pace && <div><div className="num" style={{ fontSize: 40 }}>{fmtPace(w.target_pace[0])}<span style={{ fontSize: 20 }}>–{fmtPace(w.target_pace[1])}</span></div><div className="tiny muted">{w.segments.length > 1 ? 'avg pace /km' : 'target pace /km'}</div></div>}
          </div>
          {w.segments.length > 1 && <Segments segments={w.segments} />}
          <p className="small muted" style={{ marginTop: 12 }}>{w.purpose}</p>
          {w.mod_note && <div className="note" style={{ marginTop: 10 }}>↻ {w.mod_note}{w.orig_title ? ` Originally: ${w.orig_title}.` : ''}</div>}
          <button className="btn btn-p btn-full" style={{ marginTop: 16, height: 58, fontSize: 16 }} onClick={() => nav(`/run?workout=${w.id}`)}><Icon.play size={18} /> Start run</button>
        </div>
      )}

      <div className="stats">
        <div className="stat"><div className="eyebrow">This week</div><div className="num">{d.week.actual_km}<span style={{ fontSize: 18, color: 'var(--ink3)' }}> / {d.week.planned_km} km</span></div><div className="bar lt" style={{ marginTop: 10 }}><i style={{ width: `${d.week.planned_km ? Math.min(100, (d.week.actual_km / d.week.planned_km) * 100) : 0}%` }} /></div></div>
        <div className="stat"><div className="eyebrow">Workouts</div><div className="num">{d.week.done}<span style={{ fontSize: 18, color: 'var(--ink3)' }}> / {d.week.total}</span></div><div className="sub">{d.week.missed ? `${d.week.missed} missed` : 'completed this week'}</div></div>
        <div className="stat"><div className="eyebrow">Current 5K</div><div className="num">{fmtDur(d.predictions['5K'])}</div><div className="sub">estimate · {d.predictions.source === 'runs' ? 'recent runs' : 'from profile'}</div></div>
        <div className="stat"><div className="eyebrow">Longest run</div><div className="num">{d.longest_run?.value ?? 0}<span style={{ fontSize: 18, color: 'var(--ink3)' }}> km</span></div><div className="sub">{d.longest_run ? fmtDate(d.longest_run.date) : 'none yet'}</div></div>
        <Link to="/progress" className="stat" style={{ gridColumn: 'span 2' }}>
          <div className="row between"><div><div className="eyebrow">Training status</div><div className="h2" style={{ marginTop: 8 }}>{L.status}</div></div><span className={`pill tone-${L.tone}`}>{L.acwr != null ? `Load ratio ${L.acwr}` : 'Need 2+ weeks'}</span></div>
          <div className="sub">{L.acute_km} km last 7 days · {L.chronic_km} km/week 4-week average</div>
        </Link>
      </div>

      {d.notifications.length > 0 && (
        <div className="sec">
          <div className="sec-h"><div className="h3">Updates</div><button className="link" onClick={() => api.readNotifications().then(load)}>Mark read</button></div>
          <div className="card" style={{ padding: '4px 16px' }}>{d.notifications.map((n) => (
            <div className="ins" key={n.id}><div className={`ins-ic ${n.kind === 'pr' ? 'tone-good' : 'tone-warn'}`}>{n.kind === 'pr' ? '★' : '↻'}</div><div className="grow small"><b>{n.text}</b><div className="tiny muted">{fmtDate(n.created_at.slice(0, 10))}</div></div></div>
          ))}</div>
        </div>
      )}

      <div className="sec">
        <div className="sec-h"><div className="h3">Coach insights</div><span className="ai-badge"><Icon.spark size={14} /> From your data</span></div>
        <div className="card" style={{ padding: '4px 16px' }}>
          {d.recommendations.length ? d.recommendations.map((r, i) => (
            <div className="ins" key={i}><div className={`ins-ic tone-${r.tone}`}>{r.tone === 'good' ? '✓' : r.tone === 'warn' ? '!' : 'i'}</div><div className="grow"><div className="eyebrow" style={{ fontSize: 9.5 }}>{r.category}</div><div className="small" style={{ marginTop: 3 }}>{r.text}</div></div></div>
          )) : <div className="ins small muted">Log a few runs and your coach will start spotting patterns.</div>}
        </div>
        <button className="btn btn-ink btn-full" style={{ marginTop: 12 }} onClick={() => nav('/coach')}><Icon.chat size={18} /> Ask your coach</button>
      </div>
      {sheet && <WorkoutSheet w={sheet} today={d.today} onClose={() => setSheet(null)} />}
    </div>
  )
}
