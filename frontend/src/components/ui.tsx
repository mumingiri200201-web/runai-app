import { useEffect, useState } from 'react'
import { MapContainer, Marker, Polyline, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Segment, Workout } from '../lib/api'
import { fmtPace, mdBlocks, TYPES, ZCOLOR } from '../lib/format'

const svg = (d: string, fill = false) => (props: { size?: number }) => (
  <svg width={props.size ?? 22} height={props.size ?? 22} viewBox="0 0 24 24" fill={fill ? 'currentColor' : 'none'} stroke={fill ? 'none' : 'currentColor'}
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: d }} />
)
export const Icon = {
  home: svg('<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>'),
  cal: svg('<rect x="3" y="4.5" width="18" height="16.5" rx="3"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4"/>'),
  chart: svg('<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>'),
  chat: svg('<path d="M12 3.5c5 0 9 3.4 9 7.6s-4 7.6-9 7.6c-1 0-2-.1-2.9-.4L4 20.5l1.3-4.1C3.9 15 3 13.1 3 11.1 3 6.9 7 3.5 12 3.5Z"/>'),
  play: svg('<path d="M7 4.8v14.4a1 1 0 0 0 1.5.86l11.7-7.2a1 1 0 0 0 0-1.72L8.5 3.94A1 1 0 0 0 7 4.8Z"/>', true),
  pause: svg('<rect x="6" y="4" width="4.2" height="16" rx="1.2"/><rect x="13.8" y="4" width="4.2" height="16" rx="1.2"/>', true),
  stop: svg('<rect x="5" y="5" width="14" height="14" rx="2.5"/>', true),
  x: svg('<path d="M6 6l12 12M18 6 6 18"/>'),
  back: svg('<path d="M15 5l-7 7 7 7"/>'),
  send: svg('<path d="M12 19V5M5 12l7-7 7 7"/>'),
  spark: svg('<path d="M12 2l2.1 6.4L20.5 10.5 14.1 12.6 12 19l-2.1-6.4L3.5 10.5l6.4-2.1z"/>', true),
  trophy: svg('<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>'),
  pin: svg('<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/>'),
}

export function Spinner({ dark = true }: { dark?: boolean }) {
  return <div className="center"><div className={`spin ${dark ? 'dark' : ''}`} /></div>
}

export function Md({ text }: { text: string }) {
  const inline = (s: string) => s.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith('**') && p.endsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : p))
  return <>{mdBlocks(text).map((b, i) => (b.kind === 'ul' ? <ul key={i}>{b.items.map((it, j) => <li key={j}>{inline(it)}</li>)}</ul> : <p key={i}>{inline(b.items[0])}</p>))}</>
}

export function StatusPill({ status }: { status: string }) {
  const m: Record<string, [string, string]> = { done: ['Done', 'st-done'], missed: ['Missed', 'st-missed'], modified: ['Adjusted', 'st-modified'], planned: ['Planned', 'st-planned'], rest: ['Rest', 'st-rest'] }
  const [l, c] = m[status] || [status, 'st-rest']
  return <span className={`pill ${c}`}>{l}</span>
}

export function TypePill({ type, prefix }: { type: string; prefix?: string }) {
  return <span className="pill" style={{ background: TYPES[type]?.color, color: '#fff' }}>{prefix ? `${prefix} · ` : ''}{TYPES[type]?.name ?? type}</span>
}

export function Segments({ segments }: { segments: Segment[] }) {
  return (
    <div className="seglist">
      {segments.map((s, i) => (
        <div className="seg" key={i} style={{ ['--zc' as string]: ZCOLOR[s.zone] }}>
          <b>{s.label}</b> <span className="muted">· {s.km} km</span>
          <div className="small muted">{s.pace_text}</div>
        </div>
      ))}
    </div>
  )
}

export function Typing() { return <span className="typing"><i /><i /><i /></span> }

/** Lightweight SVG route (used on the live screen, no tiles needed). */
export function RouteSvg({ pts, w = 400, h = 150, live = false }: { pts: [number, number][]; w?: number; h?: number; live?: boolean }) {
  const grid = []
  for (let x = 20; x < w; x += 28) grid.push(<line key={'x' + x} x1={x} y1={0} x2={x} y2={h} stroke={live ? 'rgba(255,255,255,.07)' : 'rgba(19,20,24,.06)'} />)
  for (let y = 14; y < h; y += 28) grid.push(<line key={'y' + y} x1={0} y1={y} x2={w} y2={y} stroke={live ? 'rgba(255,255,255,.07)' : 'rgba(19,20,24,.06)'} />)
  if (pts.length < 2) return <svg viewBox={`0 0 ${w} ${h}`} width="100%" height="100%">{grid}<text x={w / 2} y={h / 2} textAnchor="middle" fontSize="12" fill={live ? 'rgba(255,255,255,.7)' : '#9A978F'}>Waiting for GPS…</text></svg>
  const lats = pts.map((p) => p[0]), lngs = pts.map((p) => p[1])
  const la0 = Math.min(...lats), la1 = Math.max(...lats), ln0 = Math.min(...lngs), ln1 = Math.max(...lngs)
  const kx = Math.cos((la0 * Math.PI) / 180), ww = (ln1 - ln0) * kx || 1e-6, hh = la1 - la0 || 1e-6, pad = 18
  const sc = Math.min((w - 2 * pad) / ww, (h - 2 * pad) / hh), ox = (w - ww * sc) / 2, oy = (h - hh * sc) / 2
  const XY = (p: [number, number]) => [ox + (p[1] - ln0) * kx * sc, h - (oy + (p[0] - la0) * sc)]
  const d = pts.map((p, i) => { const [x, y] = XY(p); return `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}` }).join('')
  const [sx, sy] = XY(pts[0]), [ex, ey] = XY(pts[pts.length - 1])
  return (
    <svg viewBox={`0 0 ${w} ${h}`} width="100%" height="100%">
      {grid}
      <path d={d} fill="none" stroke={live ? 'rgba(255,255,255,.25)' : 'rgba(46,71,255,.18)'} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" />
      <path d={d} fill="none" stroke={live ? '#fff' : '#2E47FF'} strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={sx} cy={sy} r={6} fill="#13915E" stroke="#fff" strokeWidth={2.5} />
      <circle cx={ex} cy={ey} r={6} fill={live ? '#fff' : '#131418'} stroke={live ? '#2E47FF' : '#fff'} strokeWidth={2.5} />
    </svg>
  )
}

const dot = (bg: string) => L.divIcon({ className: '', html: `<div style="width:16px;height:16px;border-radius:50%;background:${bg};border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4)"></div>`, iconSize: [16, 16], iconAnchor: [8, 8] })
function Fit({ pts }: { pts: [number, number][] }) {
  const map = useMap()
  useEffect(() => { if (pts.length > 1) map.fitBounds(L.latLngBounds(pts), { padding: [24, 24] }) }, [map, pts])
  return null
}

/** Interactive map of a completed run (§24) — OpenStreetMap tiles via Leaflet. */
export function RouteMap({ pts }: { pts: [number, number][] }) {
  // Map tiles come from the internet. Without a connection (and no saved tiles for this area),
  // the route is still drawn on a plain grid so the run can always be reviewed.
  const [offline, setOffline] = useState(() => !navigator.onLine)
  const [tileErrors, setTileErrors] = useState(0)
  useEffect(() => {
    const on = () => { setOffline(false); setTileErrors(0) }, off = () => setOffline(true)
    window.addEventListener('online', on); window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])
  if (pts.length < 2) return <div className="card muted small" style={{ marginTop: 16 }}>No GPS route recorded.</div>
  if (offline || tileErrors > 6) return (
    <div className="mapbox" style={{ background: '#F7F5EF', position: 'relative' }}>
      <RouteSvg pts={pts} h={260} />
      <div className="tiny muted" style={{ position: 'absolute', left: 10, bottom: 8 }}>Offline — map background will load when you're back online</div>
    </div>
  )
  return (
    <div className="mapbox">
      <MapContainer center={pts[0]} zoom={15} scrollWheelZoom={false} attributionControl>
        <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="&copy; OpenStreetMap contributors" eventHandlers={{ tileerror: () => setTileErrors((n) => n + 1) }} />
        <Polyline positions={pts} pathOptions={{ color: '#2E47FF', weight: 4 }} />
        <Marker position={pts[0]} icon={dot('#13915E')} />
        <Marker position={pts[pts.length - 1]} icon={dot('#131418')} />
        <Fit pts={pts} />
      </MapContainer>
    </div>
  )
}

export function Splits({ splits, pattern }: { splits: { km: number; sec: number }[]; pattern?: { text: string } | null }) {
  const full = splits.filter((s) => s.km >= 0.999)
  const fastest = full.length ? Math.min(...full.map((s) => s.sec)) : 0
  const slowest = full.length ? Math.max(...full.map((s) => s.sec)) : 1
  return (
    <div className="card splits">
      {splits.map((s, i) => {
        const pc = s.sec / s.km
        const wv = full.length > 1 ? 40 + (60 * (slowest - Math.min(pc, slowest))) / (slowest - fastest || 1) : 80
        const best = s.km >= 0.999 && s.sec === fastest
        return (
          <div className="sp" key={i}>
            <b>{s.km < 0.999 ? s.km : i + 1}</b>
            <div className="b"><i style={{ width: `${Math.max(10, Math.min(100, wv))}%`, background: best ? 'var(--ink)' : undefined }} /></div>
            <span style={{ textAlign: 'right', fontVariantNumeric: 'tabular-nums', fontWeight: best ? 800 : 600 }}>{fmtPace(pc)}</span>
          </div>
        )
      })}
      {pattern && <p className="small muted" style={{ marginTop: 10 }}>{pattern.text}.</p>}
    </div>
  )
}

export function WorkoutSummaryLine({ w }: { w: Workout }) {
  return <span className="tiny muted">{w.type === 'rest' ? 'Recover' : TYPES[w.type]?.name}{w.classification && w.status === 'done' ? <> · <span className={`cls-${w.classification}`}>{w.classification_label}</span></> : null}</span>
}
