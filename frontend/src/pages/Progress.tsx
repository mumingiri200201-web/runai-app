import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Icon, Spinner } from '../components/ui'
import { api, type Analytics, type HistoryItem, type Load } from '../lib/api'
import { fmtDate, fmtDur, fmtPace, TYPES } from '../lib/format'

function LoadGauge({ L }: { L: Load }) {
  const W = 340, v = L.acwr == null ? null : Math.max(0, Math.min(2, L.acwr))
  const zs: [number, number, string][] = [[0, 0.8, '#C9D0FF'], [0.8, 1.3, '#9FD9BF'], [1.3, 1.5, '#F5D08E'], [1.5, 2, '#F2A7AA']]
  return (
    <svg viewBox={`0 0 ${W} 48`} width="100%" role="img" aria-label={`Acute to chronic load ratio ${L.acwr ?? 'not available'}`}>
      {zs.map(([a, b, c]) => <rect key={a} x={(a / 2) * W + 1} y={10} width={((b - a) / 2) * W - 2} height={12} rx={4} fill={c} />)}
      {v != null && <rect x={(v / 2) * W - 2} y={2} width={4} height={28} rx={2} fill="#131418" />}
      {[0, 0.8, 1.3, 1.5, 2].map((t, i) => <text key={t} x={(t / 2) * W} y={44} fontSize={10} fill="#9A978F" textAnchor={i === 0 ? 'start' : i === 4 ? 'end' : 'middle'}>{t.toFixed(1)}</text>)}
    </svg>
  )
}

function Overview({ a }: { a: Analytics }) {
  const weekly = a.weekly.map((w) => ({ ...w, label: fmtDate(w.week_start, { day: 'numeric', month: 'numeric' }), planned: w.planned_km ?? 0 }))
  const pace = a.pace_trend.map((p) => ({ ...p, label: fmtDate(p.date, { day: 'numeric', month: 'short' }) }))
  const pr = a.predictions
  return (
    <>
      <div className="stats">
        <div className="stat"><div className="eyebrow">Last 30 days</div><div className="num">{a.totals.last_30_days_km}<span style={{ fontSize: 18, color: 'var(--ink3)' }}> km</span></div></div>
        <div className="stat"><div className="eyebrow">Avg / week</div><div className="num">{a.totals.avg_week_km}<span style={{ fontSize: 18, color: 'var(--ink3)' }}> km</span></div></div>
        <div className="stat"><div className="eyebrow">Runs logged</div><div className="num">{a.totals.runs}</div><div className="sub">{a.totals.streak_weeks ? `${a.totals.streak_weeks}-week streak` : 'keep it going'}</div></div>
        <div className="stat"><div className="eyebrow">Plan completion</div><div className="num">{Math.round(a.totals.completion * 100)}<span style={{ fontSize: 18, color: 'var(--ink3)' }}>%</span></div><div className="sub">{a.totals.completed} of {a.totals.scheduled} sessions</div></div>
      </div>
      <div className="sec"><div className="sec-h"><div className="h3">Weekly distance</div><div className="tiny muted">last 8 weeks</div></div>
        <div className="card" style={{ height: 230 }}>
          <ResponsiveContainer>
            <BarChart data={weekly} barGap={-22} margin={{ top: 8, right: 4, left: -24, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="#E0DACD" strokeDasharray="3 4" />
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#9A978F' }} axisLine={{ stroke: '#CFC8BA' }} tickLine={false} />
              <YAxis tick={{ fontSize: 10, fill: '#9A978F' }} axisLine={false} tickLine={false} />
              <Tooltip formatter={(v: number, n: string) => [`${v} km`, n]} cursor={{ fill: 'rgba(46,71,255,.06)' }} />
              <Legend wrapperStyle={{ fontSize: 12 }} payload={[{ value: 'Actual', type: 'square', color: '#2E47FF' }, { value: 'Planned', type: 'square', color: '#B9B3A6' }]} />
              <Bar dataKey="planned" name="Planned" fill="transparent" stroke="#B9B3A6" strokeWidth={1.5} radius={[4, 4, 0, 0]} barSize={22} />
              <Bar dataKey="actual_km" name="Actual" fill="#2E47FF" radius={[4, 4, 0, 0]} barSize={22} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="sec"><div className="sec-h"><div className="h3">Easy-run pace</div><div className="tiny muted">faster ↑</div></div>
        <div className="card" style={{ height: pace.length > 1 ? 210 : 'auto' }}>
          {pace.length > 1 ? (
            <ResponsiveContainer>
              <LineChart data={pace} margin={{ top: 8, right: 8, left: -14, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="#E0DACD" strokeDasharray="3 4" />
                <ReferenceArea y1={a.easy_zone[0]} y2={a.easy_zone[1]} fill="#5E9E82" fillOpacity={0.13} label={{ value: 'Easy range', position: 'insideTopLeft', fontSize: 10, fill: '#3F7A60' }} />
                <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#9A978F' }} tickLine={false} axisLine={{ stroke: '#CFC8BA' }} />
                <YAxis reversed domain={['dataMin - 15', 'dataMax + 15']} tickFormatter={(v: number) => fmtPace(v)} tick={{ fontSize: 10, fill: '#9A978F' }} axisLine={false} tickLine={false} />
                <Tooltip formatter={(v: number) => [`${fmtPace(v)}/km`, 'Avg pace']} />
                <Line dataKey="avg_pace_sec" stroke="#2E47FF" strokeWidth={2} dot={{ r: 4, fill: '#2E47FF', stroke: '#FAF8F3', strokeWidth: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : <div className="muted small">Log a few easy runs to see your easy-pace trend.</div>}
        </div>
      </div>
      <div className="sec"><div className="sec-h"><div className="h3">Training load</div><span className={`pill tone-${a.load.tone}`}>{a.load.status}</span></div>
        <div className="card"><LoadGauge L={a.load} /><p className="small muted" style={{ marginTop: 8 }}>Compares the last 7 days ({a.load.acute_km} km) with your 4-week weekly average ({a.load.chronic_km} km). 0.8–1.3 is a well-managed progression. This is a training-management signal, not an injury diagnosis.</p></div>
      </div>
      <div className="sec"><div className="sec-h"><div className="h3">Race predictions</div><div className="tiny muted">estimates, not guarantees</div></div>
        <div className="card"><table className="tbl"><tbody>
          <tr><td>5K</td><td>{fmtDur(pr['5K'])}</td></tr><tr><td>10K</td><td>{fmtDur(pr['10K'])}</td></tr>
          <tr><td>Half marathon</td><td>{fmtDur(pr.HM)}</td></tr><tr><td>Marathon range</td><td>{fmtDur(pr.M[0])}–{fmtDur(pr.M[1])}</td></tr>
        </tbody></table><p className="tiny muted" style={{ marginTop: 8 }}>Based on {pr.source === 'runs' ? 'your best recent efforts (last 8 weeks)' : 'your profile — log runs to refine'}.</p></div>
      </div>
    </>
  )
}

function History() {
  const [type, setType] = useState('all')
  const [status, setStatus] = useState('all')
  const [items, setItems] = useState<HistoryItem[] | null>(null)
  useEffect(() => { setItems(null); api.runs({ type }).then(setItems) }, [type])
  const shown = (items ?? []).filter((i) => status === 'all' || (status === 'done' ? i.kind === 'run' : i.kind === 'missed'))
  return (
    <>
      <div className="chips" style={{ marginTop: 14 }}>{[['all', 'All types'], ['easy', 'Easy'], ['long', 'Long'], ['quality', 'Quality'], ['recovery', 'Recovery'], ['free', 'Free']].map(([k, l]) => <button key={k} className={`chip ${type === k ? 'on' : ''}`} onClick={() => setType(k)}>{l}</button>)}</div>
      <div className="chips" style={{ marginTop: 8 }}>{[['all', 'All'], ['done', 'Completed'], ['missed', 'Missed']].map(([k, l]) => <button key={k} className={`chip ${status === k ? 'on' : ''}`} onClick={() => setStatus(k)}>{l}</button>)}</div>
      <div className="card" style={{ padding: '2px 14px', marginTop: 14 }}>
        {!items ? <div className="li"><div className="spin dark" style={{ margin: '6px auto' }} /></div> : shown.length ? shown.map((i) => i.kind === 'run' ? (
          <Link className="li" key={'r' + i.id} to={`/runs/${i.id}`}>
            <span className="tbar" style={{ background: TYPES[i.type]?.color }} />
            <div className="grow"><div className="tiny muted">{fmtDate(i.date)} · {new Date(i.started_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div><div className="h3" style={{ fontSize: 15 }}>{i.title}</div><div className={`tiny cls-${i.classification}`}>{i.classification_label}</div></div>
            <div style={{ textAlign: 'right' }}><div className="num" style={{ fontSize: 24 }}>{i.distance_km}</div><div className="tiny muted">{fmtPace(i.avg_pace_sec)}/km</div></div>
          </Link>
        ) : (
          <div className="li" key={'m' + i.workout_id}><span className="tbar" style={{ background: '#D23F47' }} /><div className="grow"><div className="tiny muted">{fmtDate(i.date)}</div><div className="h3" style={{ fontSize: 15 }}>{i.title}</div><div className="tiny cls-missed">Missed</div></div><div className="tiny muted">{i.distance_km} km</div></div>
        )) : <div className="li muted small">Nothing matches these filters.</div>}
      </div>
    </>
  )
}

function Records({ a }: { a: Analytics }) {
  const R = a.records
  const card = (l: string, v: string, r: { run_id: number; date: string } | null) => (
    <Link className="stat" to={r ? `/runs/${r.run_id}` : '#'} key={l}>
      <div className="row between"><div className="eyebrow">{l}</div><span style={{ color: 'var(--acc)' }}><Icon.trophy size={18} /></span></div>
      <div className="num">{v}</div><div className="sub">{r ? fmtDate(r.date, { day: 'numeric', month: 'short', year: 'numeric' }) : 'Not yet'}</div>
    </Link>
  )
  return (
    <>
      <div className="stats">
        {card('Fastest 1 km', R.k1 ? fmtDur(R.k1.value) : '—', R.k1)}
        {card('Best 5K', R.k5 ? fmtDur(R.k5.value) : '—', R.k5)}
        {card('Best 10K', R.k10 ? fmtDur(R.k10.value) : '—', R.k10)}
        {card('Longest run', R.longest ? `${R.longest.value} km` : '—', R.longest)}
      </div>
      <p className="tiny muted" style={{ marginTop: 12 }}>Records come from GPS splits within any run (for example your fastest five consecutive kilometres). You'll get a notification when one falls.</p>
    </>
  )
}

export default function Progress() {
  const [tab, setTab] = useState<'overview' | 'history' | 'records'>('overview')
  const [a, setA] = useState<Analytics | null>(null)
  useEffect(() => { api.analytics().then(setA) }, [])
  return (
    <div className="view">
      <div className="eyebrow">Your running</div><div className="h1" style={{ marginTop: 8 }}>Progress</div>
      <div className="chips" style={{ marginTop: 16 }}>{([['overview', 'Overview'], ['history', 'History'], ['records', 'Records']] as const).map(([k, l]) => <button key={k} className={`chip ${tab === k ? 'on' : ''}`} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === 'history' ? <History /> : !a ? <Spinner /> : tab === 'overview' ? <Overview a={a} /> : <Records a={a} />}
    </div>
  )
}
