import { haversine } from './geo'

/**
 * Live GPS filter used while recording a run.
 *
 * Phones report a position roughly once per second together with an accuracy estimate (metres).
 * Raw positions wander by several metres even when the runner is standing still, and laptops
 * (which have no GPS chip and locate themselves from Wi-Fi) wander by tens of metres. Adding up
 * that wander produces "phantom" distance. The filter removes it in four steps:
 *
 * 1. Signal gate     – fixes less accurate than MAX_ACC are ignored for distance.
 * 2. Kalman smoothing – each fix is blended with the running estimate, weighted by its accuracy.
 * 3. Movement gate   – distance is only added once the smoothed position has moved further than
 *                      the current uncertainty (min MIN_STEP), so jitter around a point adds nothing.
 * 4. Stationary test – if the phone's measured speed (or, when it reports none, the net movement over
 *                      the last few seconds) is below walking pace, the runner is treated as stopped.
 *
 * Phones measure speed directly from the satellite signal (Doppler shift), which is far less noisy
 * than the difference between two positions. When a valid speed is reported, distance is integrated
 * from it; otherwise it is measured between smoothed positions.
 */
export const MAX_ACC = 25 // m – fixes worse than this never add distance
export const WEAK_ACC = 50 // m – above this we tell the user there is no usable GPS
const MIN_STEP = 4 // m
const Q = 3 // m/s – expected change in position per second (process noise)
const STOP_SPEED = 0.6 // m/s – below this the runner is considered stationary
const STOP_WINDOW = 8 // s

export interface Fix { lat: number; lng: number; acc: number; t: number; speed?: number | null }

export class GpsFilter {
  private lat = 0
  private lng = 0
  private variance = -1 // m², <0 = not initialised
  private lastT = 0
  private anchor: { lat: number; lng: number; t: number } | null = null
  private recent: { lat: number; lng: number; t: number }[] = []
  distance = 0
  moving = false
  lastAcc = Infinity

  reset() {
    this.variance = -1; this.anchor = null; this.recent = []; this.moving = false
  }

  /** Feed one fix. Returns the metres added (0 when the fix was rejected or the runner is stationary). */
  push(f: Fix): number {
    this.lastAcc = f.acc
    if (!(f.acc > 0) || f.acc > MAX_ACC) return 0
    const acc = Math.max(f.acc, 3)
    if (this.variance < 0) {
      this.lat = f.lat; this.lng = f.lng; this.variance = acc * acc; this.lastT = f.t
      this.anchor = { lat: f.lat, lng: f.lng, t: f.t }
      this.recent = [{ lat: f.lat, lng: f.lng, t: f.t }]
      return 0
    }
    const dt = Math.max(0, f.t - this.lastT)
    this.lastT = f.t
    this.variance += dt * Q * Q
    const k = this.variance / (this.variance + acc * acc)
    this.lat += k * (f.lat - this.lat)
    this.lng += k * (f.lng - this.lng)
    this.variance *= 1 - k

    this.recent.push({ lat: this.lat, lng: this.lng, t: f.t })
    while (this.recent.length > 2 && f.t - this.recent[0].t > STOP_WINDOW) this.recent.shift()
    const first = this.recent[0]
    const span = f.t - first.t
    const netSpeed = span >= 3 ? haversine(first.lat, first.lng, this.lat, this.lng) / span : null
    const reported = f.speed != null && f.speed >= 0 ? f.speed : null
    const stationary = reported != null ? reported < STOP_SPEED : (netSpeed == null || netSpeed < STOP_SPEED)

    const a = this.anchor!
    const step = haversine(a.lat, a.lng, this.lat, this.lng)
    if (stationary) { this.moving = false; this.anchor = { lat: this.lat, lng: this.lng, t: f.t }; return 0 }
    if (reported != null && dt > 0 && dt <= 5) {
      const inc = Math.min(reported, 12) * dt
      this.moving = true
      this.anchor = { lat: this.lat, lng: this.lng, t: f.t }
      this.distance += inc
      return inc
    }
    const threshold = Math.max(MIN_STEP, Math.sqrt(this.variance) * 2)
    if (step < threshold) return 0
    if (step / Math.max(f.t - a.t, 1) > 12) { this.anchor = { lat: this.lat, lng: this.lng, t: f.t }; return 0 } // impossible jump
    this.moving = true
    this.anchor = { lat: this.lat, lng: this.lng, t: f.t }
    this.distance += step
    return step
  }
}

export function signalLabel(acc: number): { text: string; level: 'good' | 'ok' | 'weak' | 'none' } {
  if (!isFinite(acc)) return { text: 'Searching for GPS…', level: 'none' }
  if (acc <= 10) return { text: `GPS good (±${Math.round(acc)} m)`, level: 'good' }
  if (acc <= MAX_ACC) return { text: `GPS fair (±${Math.round(acc)} m)`, level: 'ok' }
  if (acc <= WEAK_ACC) return { text: `GPS weak (±${Math.round(acc)} m) — not counting distance`, level: 'weak' }
  return { text: `No usable GPS (±${Math.round(acc)} m). Laptops have no GPS; use a phone outdoors.`, level: 'none' }
}
