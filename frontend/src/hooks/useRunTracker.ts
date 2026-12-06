import { useCallback, useEffect, useRef, useState } from 'react'
import type { GpsPoint, Segment } from '../lib/api'
import { makeSim } from '../lib/geo'
import { GpsFilter, MAX_ACC, signalLabel } from '../lib/gpsFilter'

export type TrackerStatus = 'idle' | 'acquiring' | 'running' | 'paused' | 'finished'
export type TrackerMode = 'gps' | 'sim'

interface Live {
  elapsed: number; distM: number; paceNow: number | null; points: GpsPoint[]; gpsError: string | null
  signal: ReturnType<typeof signalLabel>; autoPaused: boolean
}

/** A run in progress is saved on the device every few seconds so it survives an app reload or crash. */
export const ACTIVE_KEY = 'runai_active_run'
export interface SavedRun { points: GpsPoint[]; elapsed: number; distM: number; startedAt: string; source: TrackerMode; workoutId: number | null; savedAt: number }
export function loadSavedRun(): SavedRun | null {
  try { const r = JSON.parse(localStorage.getItem(ACTIVE_KEY) || 'null'); return r && r.points?.length ? r : null } catch { return null }
}
export function clearSavedRun() { try { localStorage.removeItem(ACTIVE_KEY) } catch { /* ignore */ } }

/**
 * GPS run tracker (proposal §11).
 * - Raw fixes go through GpsFilter: weak fixes are ignored, positions are Kalman-smoothed, and jitter
 *   while standing still adds no distance.
 * - Auto-pause stops the clock when the runner stops moving (traffic lights, laptop on a desk).
 * - `seg` increments on every resume, so the server never counts distance across a pause.
 * - The server re-computes all final metrics from the recorded points.
 */
export function useRunTracker(opts: { segments: Segment[] | null; zones: Record<string, [number, number]>; workoutId?: number | null }) {
  const [status, setStatus] = useState<TrackerStatus>('idle')
  const [live, setLive] = useState<Live>({ elapsed: 0, distM: 0, paceNow: null, points: [], gpsError: null, signal: signalLabel(Infinity), autoPaused: false })
  const pts = useRef<GpsPoint[]>([])
  const elapsed = useRef(0)
  const dist = useRef(0)
  const seg = useRef(0)
  const statusRef = useRef<TrackerStatus>('idle')
  const mode = useRef<TrackerMode>('gps')
  const mult = useRef(1)
  const watch = useRef<number | null>(null)
  const timer = useRef<number | null>(null)
  const sim = useRef<ReturnType<typeof makeSim> | null>(null)
  const simD = useRef(0)
  const startedAt = useRef<Date | null>(null)
  const wake = useRef<{ release: () => Promise<void> } | null>(null)
  const gpsError = useRef<string | null>(null)
  const filter = useRef(new GpsFilter())
  const autoPause = useRef(true)
  const autoPaused = useRef(false)
  const lastMoveWall = useRef(0)
  const lastSave = useRef(0)
  const distLog = useRef<{ t: number; d: number }[]>([])

  const setS = (s: TrackerStatus) => { statusRef.current = s; setStatus(s) }

  const paceNow = () => {
    const a = distLog.current, now = elapsed.current, win = mode.current === 'sim' ? Math.max(30, mult.current * 3) : 30
    if (a.length < 2) return null
    let i = a.length - 1
    while (i > 0 && a[i].t > now - win) i--
    const d = dist.current - a[i].d, dt = now - a[i].t
    return d > 10 && dt > 0 ? (dt / d) * 1000 : null
  }

  const persist = () => {
    if (Date.now() - lastSave.current < 5000) return
    lastSave.current = Date.now()
    try {
      const r: SavedRun = { points: pts.current, elapsed: elapsed.current, distM: dist.current, startedAt: (startedAt.current ?? new Date()).toISOString(), source: mode.current, workoutId: opts.workoutId ?? null, savedAt: Date.now() }
      localStorage.setItem(ACTIVE_KEY, JSON.stringify(r))
    } catch { /* storage full: run still continues in memory */ }
  }

  const publish = () => setLive({
    elapsed: elapsed.current, distM: dist.current, paceNow: autoPaused.current ? null : paceNow(), points: pts.current.slice(), gpsError: gpsError.current,
    signal: mode.current === 'sim' ? { text: 'Simulated GPS', level: 'good' } : signalLabel(filter.current.lastAcc), autoPaused: autoPaused.current,
  })

  const tick = () => {
    if (statusRef.current !== 'running') return
    if (mode.current === 'sim' && sim.current) {
      const step = Math.min(2, mult.current)
      for (let s = 0; s < mult.current; s += step) {
        elapsed.current += step
        const before = simD.current
        simD.current += (1000 / sim.current.paceAt(simD.current)) * step
        dist.current += simD.current - before
        const [lat, lng, alt] = sim.current.posAt(simD.current)
        pts.current.push({ lat, lng, alt, acc: 5, t: elapsed.current, seg: seg.current })
      }
    } else {
      // Auto-pause after a few seconds without movement; the clock only runs while moving.
      const still = Date.now() - lastMoveWall.current > 6000
      if (autoPause.current && still) {
        if (!autoPaused.current) autoPaused.current = true
      } else if (!autoPaused.current) elapsed.current += 1
    }
    distLog.current.push({ t: elapsed.current, d: dist.current })
    if (distLog.current.length > 600) distLog.current.splice(0, 300)
    persist()
    publish()
  }

  const onFix = (pos: GeolocationPosition) => {
    const c = pos.coords
    if (gpsError.current && !gpsError.current.startsWith('Location permission')) gpsError.current = null
    if (statusRef.current === 'acquiring') {
      if (c.accuracy <= MAX_ACC) { setS('running'); startedAt.current = new Date(); lastMoveWall.current = Date.now() } else { filter.current.lastAcc = c.accuracy; publish(); return }
    }
    if (statusRef.current !== 'running') return
    const wallT = pos.timestamp / 1000
    const added = filter.current.push({ lat: c.latitude, lng: c.longitude, acc: c.accuracy, t: wallT, speed: c.speed })
    if (added > 0) {
      lastMoveWall.current = Date.now()
      if (autoPaused.current) { autoPaused.current = false; seg.current += 1 } // new segment: the stop is not counted
      dist.current += added
    }
    if (c.accuracy <= MAX_ACC && !autoPaused.current) pts.current.push({ lat: c.latitude, lng: c.longitude, alt: c.altitude, acc: c.accuracy, t: elapsed.current, seg: seg.current })
  }

  const stopWatch = () => { if (watch.current != null) navigator.geolocation.clearWatch(watch.current); watch.current = null }

  const requestWake = async () => {
    try { wake.current = await (navigator as unknown as { wakeLock?: { request: (t: string) => Promise<{ release: () => Promise<void> }> } }).wakeLock?.request('screen') ?? null } catch { /* optional */ }
  }

  const start = useCallback(async (m: TrackerMode, speed = 1, resumeFrom?: SavedRun) => {
    mode.current = m; mult.current = speed
    pts.current = resumeFrom?.points ?? []; elapsed.current = resumeFrom?.elapsed ?? 0; dist.current = resumeFrom?.distM ?? 0
    seg.current = resumeFrom ? (resumeFrom.points[resumeFrom.points.length - 1]?.seg ?? 0) + 1 : 0
    simD.current = 0; gpsError.current = null; distLog.current = []; autoPaused.current = false
    filter.current = new GpsFilter()
    startedAt.current = resumeFrom ? new Date(resumeFrom.startedAt) : new Date()
    await requestWake()
    if (m === 'sim') {
      const c: [number, number] = [37.5206, 127.1214]
      sim.current = makeSim(opts.segments, opts.zones, c)
      const [lat, lng, alt] = sim.current.posAt(0)
      pts.current.push({ lat, lng, alt, acc: 5, t: elapsed.current, seg: seg.current })
      setS('running')
    } else {
      if (!('geolocation' in navigator)) { gpsError.current = 'This device has no GPS / location support.'; publish(); return }
      setS('acquiring')
      watch.current = navigator.geolocation.watchPosition(
        onFix,
        (err) => { gpsError.current = err.code === err.PERMISSION_DENIED ? 'Location permission was denied. Allow location access for RunAI in Settings to track runs.' : 'Waiting for a GPS signal…'; publish() },
        { enableHighAccuracy: true, maximumAge: 0, timeout: 30000 },
      )
    }
    if (timer.current) clearInterval(timer.current)
    timer.current = window.setInterval(tick, 1000)
    publish()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [opts.segments, opts.zones])

  const pause = useCallback(() => { if (statusRef.current === 'running') { setS('paused'); lastSave.current = 0; persist(); publish() } }, [])
  const resume = useCallback(() => {
    if (statusRef.current === 'paused') { seg.current += 1; autoPaused.current = false; lastMoveWall.current = Date.now(); filter.current.reset(); setS('running') }
  }, [])
  const finish = useCallback(() => {
    if (timer.current) clearInterval(timer.current)
    stopWatch(); wake.current?.release().catch(() => undefined)
    setS('finished'); publish()
    return { points: pts.current.slice(), startedAt: startedAt.current ?? new Date(), source: mode.current, elapsed: elapsed.current, distM: dist.current }
  }, [])
  const setSpeed = (s: number) => { mult.current = s }
  const setAutoPause = (on: boolean) => { autoPause.current = on }

  // Screens often lose the wake lock when the app goes to the background; ask again on return.
  useEffect(() => {
    const vis = () => { if (document.visibilityState === 'visible' && (statusRef.current === 'running' || statusRef.current === 'paused')) requestWake() }
    document.addEventListener('visibilitychange', vis)
    return () => document.removeEventListener('visibilitychange', vis)
  }, [])
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); stopWatch(); wake.current?.release().catch(() => undefined) }, [])

  return { status, live, start, pause, resume, finish, setSpeed, setAutoPause, mode: mode.current }
}
