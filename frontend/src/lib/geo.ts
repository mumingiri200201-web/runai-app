import type { Segment } from './api'

export function haversine(a: number, b: number, c: number, d: number): number {
  const R = 6371000, k = Math.PI / 180
  const dLat = (c - a) * k, dLng = (d - b) * k
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(a * k) * Math.cos(c * k) * Math.sin(dLng / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(x))
}

const mid = (z: number[]) => (z[0] + z[1]) / 2

/**
 * Simulated GPS for indoor demos and testing: a looping route around a centre point
 * with pacing that follows the workout's segments.
 */
export function makeSim(segments: Segment[] | null, zones: Record<string, [number, number]>, center: [number, number]) {
  const R = 380 + Math.random() * 220, rot = Math.random() * 6.28, a1 = 0.16 + Math.random() * 0.14, a2 = Math.random() * 0.1, N = 360
  const P: [number, number][] = []
  for (let i = 0; i <= N; i++) {
    const th = (2 * Math.PI * i) / N
    const r = R * (1 + a1 * Math.sin(3 * th + rot) + a2 * Math.cos(5 * th))
    P.push([r * Math.cos(th), r * Math.sin(th) * 0.78])
  }
  const cum = [0]
  for (let i = 1; i < P.length; i++) cum.push(cum[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]))
  const L = cum[cum.length - 1], kx = 111195 * Math.cos((center[0] * Math.PI) / 180)
  const segs = segments && segments.length ? segments : [{ km: 999, zone: 'easy' } as Segment]
  return {
    posAt(dm: number): [number, number, number] {
      const d = ((dm % L) + L) % L
      let lo = 0, hi = cum.length - 1
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (cum[m] <= d) lo = m; else hi = m }
      const f = (d - cum[lo]) / (cum[hi] - cum[lo] || 1)
      const x = P[lo][0] + (P[hi][0] - P[lo][0]) * f, y = P[lo][1] + (P[hi][1] - P[lo][1]) * f
      return [center[0] + y / 111195, center[1] + x / kx, 34 + 9 * Math.sin((2 * Math.PI * d) / L + rot)]
    },
    paceAt(dm: number): number {
      const km = dm / 1000
      let acc = 0, s: Segment | null = null, s0 = 0
      for (const g of segs) { if (km < acc + g.km) { s = g; s0 = acc; break } acc += g.km }
      let base: number
      if (!s) base = mid(zones.easy)
      else if (s.reps && s.rep && s.rec) base = (km - s0) % (s.rep + s.rec) < s.rep ? mid(zones.interval) : mid(zones.jog)
      else if (s.fartlek) base = (km - s0) % 0.6 < 0.3 ? mid(zones.interval) * 1.03 : mid(zones.easy)
      else base = mid(zones[s.zone] || zones.easy)
      return base * (1 + (Math.random() - 0.5) * 0.06) + km * 0.6
    },
  }
}
