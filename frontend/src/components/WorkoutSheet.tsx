import { useNavigate } from 'react-router-dom'
import type { Workout } from '../lib/api'
import { fmtDate, fmtDur } from '../lib/format'
import { Icon, Segments, StatusPill, TypePill } from './ui'

export default function WorkoutSheet({ w, today, onClose }: { w: Workout; today: string; onClose: () => void }) {
  const nav = useNavigate()
  const ask = (q: string) => nav('/coach', { state: { ask: q } })
  return (
    <div className="ov sheet" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="ov-in"><div className="ov-pad">
        <div className="grab" />
        <div className="row between"><TypePill type={w.type} />{w.type !== 'rest' && <StatusPill status={w.status} />}</div>
        <div className="eyebrow" style={{ marginTop: 14 }}>{fmtDate(w.date, { weekday: 'long', day: 'numeric', month: 'long' })}</div>
        <div className="h1" style={{ marginTop: 6 }}>{w.title}</div>
        {w.type !== 'rest' && (
          <>
            <div className="row" style={{ gap: 22, marginTop: 14 }}>
              <div><div className="num" style={{ fontSize: 36 }}>{w.distance_km}</div><div className="tiny muted">km</div></div>
              <div><div className="num" style={{ fontSize: 36 }}>{fmtDur(w.est_duration_sec)}</div><div className="tiny muted">approx. time</div></div>
            </div>
            <Segments segments={w.segments} />
          </>
        )}
        <div style={{ marginTop: 18 }}><div className="eyebrow">Why this session</div><p className="small" style={{ marginTop: 6 }}>{w.purpose}</p></div>
        {w.mod_note && <div className="note" style={{ marginTop: 12 }}>↻ {w.mod_note}{w.orig_title ? ` Originally: ${w.orig_title}.` : ''}</div>}
        {w.run_id && (
          <div className="card" style={{ marginTop: 14 }}>
            <div className="eyebrow">Completed</div>
            <div className={`h3 cls-${w.classification}`} style={{ marginTop: 4 }}>{w.classification_label}</div>
            <button className="btn btn-ink btn-s" style={{ marginTop: 10 }} onClick={() => nav(`/runs/${w.run_id}`)}>Open run</button>
          </div>
        )}
        <div className="row" style={{ marginTop: 18, gap: 8 }}>
          {w.type !== 'rest' && <button className="btn btn-g grow" onClick={() => ask(`Tell me about my ${w.title} on ${fmtDate(w.date)} — how should I approach it given my recent training?`)}><Icon.spark size={18} /> Ask coach</button>}
          {w.date === today && w.type !== 'rest' && w.status !== 'done' && <button className="btn btn-p grow" onClick={() => nav(`/run?workout=${w.id}`)}><Icon.play size={18} /> Start</button>}
        </div>
      </div></div>
    </div>
  )
}
