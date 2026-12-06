import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Icon, RouteSvg, Spinner } from '../components/ui'
import { clearSavedRun, loadSavedRun, useRunTracker, type SavedRun } from '../hooks/useRunTracker'
import { isNetworkError, queueRun } from '../lib/offline'
import { api, type GpsPoint, type Plan, type Segment, type Workout } from '../lib/api'
import { fmtDur, fmtPace, zoneText } from '../lib/format'

function segAt(segs: Segment[], km: number) {
  let acc = 0
  for (const s of segs) { if (km < acc + s.km) return { s, done: km - acc }; acc += s.km }
  return null
}

export default function RunPage() {
  const [params] = useSearchParams()
  const nav = useNavigate()
  const [plan, setPlan] = useState<Plan | null>(null)
  const [mode, setMode] = useState<'gps' | 'sim'>('gps')
  const [speed, setSpeed] = useState(10)
  const [stage, setStage] = useState<'prep' | 'live' | 'review'>('prep')
  const [rpe, setRpe] = useState<number | null>(null)
  const [cond, setCond] = useState<string | null>(null)
  const [notes, setNotes] = useState('')
  const [err, setErr] = useState('')
  const [saving, setSaving] = useState(false)
  const [result, setResult] = useState<{ points: GpsPoint[]; startedAt: Date; source: 'gps' | 'sim'; elapsed: number; distM: number } | null>(null)
  const [autoPause, setAutoPause] = useState(true)
  const [recovered, setRecovered] = useState<SavedRun | null>(() => loadSavedRun())
  const [offlineSaved, setOfflineSaved] = useState(false)

  useEffect(() => { api.plan().then(setPlan).catch((e) => setErr(isNetworkError(e) ? 'You are offline and the plan has not been loaded on this device yet. Open the app once with internet first.' : e.message)) }, [])
  const workout: Workout | null = useMemo(() => {
    if (!plan) return null
    const id = Number(params.get('workout'))
    if (id) return plan.workouts.find((w) => w.id === id) ?? null
    return plan.workouts.find((w) => w.date === plan.today && w.type !== 'rest' && w.status !== 'done') ?? null
  }, [plan, params])
  const zones = plan?.zones ?? {}
  const tracker = useRunTracker({ segments: workout?.segments ?? null, zones, workoutId: workout?.id ?? null })

  if (!plan) return err ? <div className="view"><div className="err">{err}</div></div> : <Spinner />

  const { live, status } = tracker
  const km = (stage === 'review' && result ? result.distM : live.distM) / 1000
  const shownTime = stage === 'review' && result ? result.elapsed : live.elapsed
  const route = live.points.map((p) => [p.lat, p.lng] as [number, number])

  if (stage === 'prep') {
    const tr = workout?.target_pace
    return (
      <div className="view" style={{ paddingBottom: 40 }}>
        <button className="iconbtn" onClick={() => nav(-1)} aria-label="Back"><Icon.back size={18} /></button>
        <div className="eyebrow" style={{ marginTop: 18 }}>Ready to run</div>
        <div className="h1" style={{ marginTop: 6 }}>{workout ? workout.title : 'Free run'}</div>
        <p className="small muted" style={{ marginTop: 6 }}>{workout ? `${workout.distance_km} km${tr ? ` · target ${fmtPace(tr[0])}–${fmtPace(tr[1])}/km` : ''}` : 'Not linked to a planned workout.'}</p>
        {recovered && (
          <div className="card" style={{ marginTop: 16, borderColor: 'var(--acc)' }}>
            <div className="h3">Unfinished run found</div>
            <p className="small muted" style={{ marginTop: 4 }}>{(recovered.distM / 1000).toFixed(2)} km · {fmtDur(recovered.elapsed)}, saved {new Date(recovered.savedAt).toLocaleString()}. The app was closed before this run was saved.</p>
            <div className="row" style={{ gap: 8, marginTop: 10 }}>
              <button className="btn btn-p" onClick={() => { tracker.start(recovered.source, 1, recovered); setStage('live'); setRecovered(null) }}>Continue run</button>
              <button className="btn btn-g" onClick={() => { setResult({ points: recovered.points, startedAt: new Date(recovered.startedAt), source: recovered.source, elapsed: recovered.elapsed, distM: recovered.distM }); setStage('review'); setRecovered(null) }}>Finish & save</button>
              <button className="btn" onClick={() => { clearSavedRun(); setRecovered(null) }}>Discard</button>
            </div>
          </div>
        )}
        <div className="field" style={{ marginTop: 20 }}><label>Location source</label><div className="stack">
          <button className={`opt ${mode === 'gps' ? 'on' : ''}`} onClick={() => setMode('gps')}><b>Device GPS</b><span className="small muted">Records your real route. RunAI collects location only while a run is active, and your routes are private to your account.</span></button>
          <button className={`opt ${mode === 'sim' ? 'on' : ''}`} onClick={() => setMode('sim')}><b>Simulated GPS (demo)</b><span className="small muted">Generates a realistic route with pacing that follows the workout — for testing indoors or on a laptop.</span></button>
        </div></div>
        {mode === 'gps' && <div className="field" style={{ marginTop: 14 }}><label>Auto-pause</label><div className="chips">
          <button className={`chip ${autoPause ? 'on' : ''}`} onClick={() => setAutoPause(true)}>On</button>
          <button className={`chip ${!autoPause ? 'on' : ''}`} onClick={() => setAutoPause(false)}>Off</button></div>
          <div className="tiny muted" style={{ marginTop: 4 }}>Stops the clock when you stop moving, e.g. at traffic lights.</div></div>}
        {mode === 'gps' && <div className="note" style={{ marginTop: 14 }}>For the most accurate distance: start outdoors with a clear view of the sky, wait for "GPS good", keep the app open and the screen on during the run.</div>}
        {mode === 'sim' && <div className="field" style={{ marginTop: 14 }}><label>Simulation speed</label><div className="chips">{[1, 10, 30, 60].map((m) => <button key={m} className={`chip ${speed === m ? 'on' : ''}`} onClick={() => setSpeed(m)}>{m === 1 ? 'Real time' : `${m}×`}</button>)}</div></div>}
        <button className="btn btn-p btn-full" style={{ marginTop: 22, height: 60, fontSize: 17 }} onClick={() => { tracker.setAutoPause(autoPause); tracker.start(mode, mode === 'sim' ? speed : 1); setStage('live') }}><Icon.play size={18} /> Start</button>
      </div>
    )
  }

  if (stage === 'live') {
    const sg = workout ? segAt(workout.segments, km) : null
    const paused = status === 'paused'
    const end = () => {
      const r = tracker.finish()
      if (r.points.length < 2 || r.distM < 100) { clearSavedRun(); setErr('Run too short to save (under 100 m).'); setStage('prep'); return }
      setResult(r); setStage('review')
    }
    return (
      <div className="live" style={{ minHeight: '100dvh' }}>
        <div className="row between"><div className="wordmark">RUNAI</div><span className="simtag">{tracker.mode === 'sim' ? `Simulated GPS · ${speed}×` : status === 'acquiring' ? 'Finding GPS…' : `● ${live.signal.level === 'good' ? 'GPS good' : live.signal.level === 'ok' ? 'GPS fair' : 'GPS weak'}`}</span></div>
        <div className="eyebrow" style={{ marginTop: 18 }}>{paused ? 'Paused' : live.autoPaused ? 'Auto-paused — start moving to resume' : workout?.title ?? 'Free run'}</div>
        <div style={{ marginTop: 10 }}><span className="live-dist">{km.toFixed(2)}</span><span style={{ fontSize: 22, fontWeight: 700, marginLeft: 6 }}>km</span></div>
        <div className="live-grid">
          <div><div className="num">{fmtDur(live.elapsed)}</div><div className="eyebrow" style={{ marginTop: 6 }}>Time</div></div>
          <div><div className="num">{fmtPace(live.paceNow)}</div><div className="eyebrow" style={{ marginTop: 6 }}>Current /km</div></div>
          <div><div className="num">{km > 0.02 ? fmtPace(live.elapsed / km) : '–:––'}</div><div className="eyebrow" style={{ marginTop: 6 }}>Average /km</div></div>
          <div><div className="num">{live.paceNow ? (3600 / live.paceNow).toFixed(1) : '0.0'}</div><div className="eyebrow" style={{ marginTop: 6 }}>km/h</div></div>
        </div>
        {live.gpsError && <div className="live-seg"><b>{live.gpsError}</b></div>}
        {tracker.mode === 'gps' && (status === 'acquiring' || live.signal.level === 'weak' || live.signal.level === 'none') && <div className="live-seg"><b>{live.signal.text}</b></div>}
        <div className="live-seg">
          {sg ? <>
            <div className="row between"><div className="eyebrow">Now</div><div className="tiny" style={{ opacity: 0.8 }}>{sg.done.toFixed(1)} / {sg.s.km} km</div></div>
            <div className="h3" style={{ marginTop: 6 }}>{sg.s.label}</div>
            <div className="small" style={{ opacity: 0.85, marginTop: 2 }}>Target {sg.s.pace_text}</div>
            <div className="bar" style={{ marginTop: 10 }}><i style={{ width: `${Math.min(100, (sg.done / sg.s.km) * 100)}%` }} /></div>
          </> : workout ? <><div className="h3">Planned distance reached 🎉</div><div className="small" style={{ opacity: 0.85, marginTop: 3 }}>Finish whenever you're ready.</div></>
            : <><div className="eyebrow">Free run</div><div className="small" style={{ opacity: 0.85, marginTop: 4 }}>Easy range {zones.easy ? zoneText(zones.easy) : ''}/km</div></>}
        </div>
        <div className="livemap"><RouteSvg pts={route} live /></div>
        <div className="row" style={{ justifyContent: 'center', gap: 22, marginTop: 'auto', paddingTop: 22 }}>
          {paused ? <>
            <button className="ctl ctl-ink" onClick={end} aria-label="Finish run"><Icon.stop size={30} /></button>
            <button className="ctl ctl-w" onClick={tracker.resume} aria-label="Resume"><Icon.play size={30} /></button>
          </> : <button className="ctl ctl-w" onClick={tracker.pause} aria-label="Pause"><Icon.pause size={30} /></button>}
        </div>
        {paused && <p className="tiny" style={{ textAlign: 'center', marginTop: 10, opacity: 0.8 }}>Tap ■ to finish and save</p>}
      </div>
    )
  }

  const save = async () => {
    if (!result || !rpe || !cond) return
    setSaving(true); setErr('')
    const body = { workout_id: workout?.id ?? null, started_at: result.startedAt.toISOString(), source: result.source, points: result.points, feedback: { rpe, condition: cond, notes } }
    try {
      const run = await api.createRun(body)
      clearSavedRun()
      nav(`/runs/${run.id}?new=1`, { replace: true })
    } catch (x) {
      if (isNetworkError(x)) {
        try {
          await queueRun({ body, distM: result.distM, elapsed: result.elapsed, queuedAt: new Date().toISOString() })
          clearSavedRun(); setOfflineSaved(true)
        } catch { setErr('No connection, and the run could not be stored on this device. Keep this screen open and try again when online.') }
      } else setErr((x as Error).message)
      setSaving(false)
    }
  }
  return (
    <div className="view" style={{ paddingBottom: 40 }}>
      {offlineSaved && (
        <div className="card" style={{ marginBottom: 16, borderColor: 'var(--good)' }}>
          <div className="h3">Saved on your phone</div>
          <p className="small muted" style={{ marginTop: 4 }}>There's no connection right now. Your run is stored safely and will upload automatically, with coach feedback, as soon as you're back online.</p>
          <button className="btn btn-ink btn-full" style={{ marginTop: 10 }} onClick={() => nav('/', { replace: true })}>Done</button>
        </div>
      )}
      <div className="eyebrow">Run completed</div>
      <div className="row" style={{ alignItems: 'baseline', marginTop: 6 }}><span className="num" style={{ fontSize: 96 }}>{km.toFixed(2)}</span><span style={{ fontWeight: 700, fontSize: 20 }}>km</span></div>
      <div className="row" style={{ gap: 26, marginTop: 10 }}>
        <div><div className="num" style={{ fontSize: 36 }}>{fmtDur(shownTime)}</div><div className="tiny muted">time</div></div>
        <div><div className="num" style={{ fontSize: 36 }}>{fmtPace(km ? shownTime / km : 0)}</div><div className="tiny muted">avg /km</div></div>
      </div>
      <div className="card" style={{ marginTop: 18 }}>
        <div className="h3">How did that feel?</div>
        <div className="field" style={{ marginTop: 12 }}><label>Rating of perceived exertion · {rpe ? `${rpe}/10` : 'tap one'}</label>
          <div className="rpe">{[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => <button key={n} className={rpe === n ? 'on' : ''} onClick={() => setRpe(n)}>{n}</button>)}</div>
          <div className="row between tiny muted"><span>Very easy</span><span>Max effort</span></div></div>
        <div className="field" style={{ marginTop: 14 }}><label>Condition</label><div className="chips wrap">{['Great', 'Good', 'Normal', 'Tired', 'Very tired'].map((c) => <button key={c} className={`chip ${cond === c ? 'on' : ''}`} onClick={() => setCond(c)}>{c}</button>)}</div></div>
        <div className="field" style={{ marginTop: 14 }}><label htmlFor="notes">Notes (optional)</label><textarea id="notes" className="inp" placeholder="Legs heavy, windy, felt strong at the end…" value={notes} maxLength={500} onChange={(e) => setNotes(e.target.value)} /></div>
      </div>
      {err && <div className="err">{err}</div>}
      <button className="btn btn-p btn-full" style={{ marginTop: 22, height: 58 }} disabled={!rpe || !cond || saving || offlineSaved} onClick={save}>{saving ? 'Analysing your run…' : 'Save & get coach feedback'}</button>
      <button className="btn btn-full" style={{ marginTop: 8, color: 'var(--bad)' }} onClick={() => { if (confirmDiscard()) { clearSavedRun(); nav('/') } }}>Discard run</button>
    </div>
  )
}

function confirmDiscard() {
  return window.confirm('Discard this run? It will not be saved.')
}
