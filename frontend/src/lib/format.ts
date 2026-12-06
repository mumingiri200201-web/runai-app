export const DOW = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
export const DLABEL: Record<string, string> = { '5K': '5K', '10K': '10K', HM: 'Half Marathon', M: 'Marathon', Ultra: '50K Ultra' }

export const TYPES: Record<string, { name: string; color: string }> = {
  easy: { name: 'Easy', color: '#5E9E82' }, recovery: { name: 'Recovery', color: '#97B5A7' }, long: { name: 'Long run', color: '#2E47FF' },
  tempo: { name: 'Tempo', color: '#E0952A' }, interval: { name: 'Intervals', color: '#C93A78' }, fartlek: { name: 'Fartlek', color: '#7B5CFF' },
  progression: { name: 'Progression', color: '#14899A' }, racepace: { name: 'Race pace', color: '#131418' }, race: { name: 'Race', color: '#FF4F2E' },
  rest: { name: 'Rest', color: '#CFC8BA' }, free: { name: 'Free run', color: '#8A8F98' },
}
export const ZCOLOR: Record<string, string> = { recovery: '#97B5A7', easy: '#5E9E82', long: '#2E47FF', steady: '#7B5CFF', tempo: '#E0952A', interval: '#C93A78', race: '#FF4F2E', jog: '#97B5A7' }
export const QUALITY = ['tempo', 'interval', 'fartlek', 'progression', 'racepace']

export function fmtPace(s?: number | null): string {
  if (!s || !isFinite(s) || s <= 0 || s > 3600) return '–:––'
  const t = Math.round(s)
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`
}
export function fmtDur(s?: number | null): string {
  const t = Math.round(s || 0), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), x = t % 60
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}` : `${m}:${String(x).padStart(2, '0')}`
}
export function parseDur(str?: string | null): number | null {
  if (!str) return null
  const p = str.trim().split(':').map(Number)
  if (!p.length || p.some((n) => isNaN(n))) return null
  if (p.length === 3) return p[0] * 3600 + p[1] * 60 + p[2]
  if (p.length === 2) return p[0] * 60 + p[1]
  return null
}
export const parseYmd = (s: string) => { const [y, m, d] = s.slice(0, 10).split('-').map(Number); return new Date(y, m - 1, d) }
export const ymd = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
export const addDays = (s: string, n: number) => { const d = parseYmd(s); d.setDate(d.getDate() + n); return ymd(d) }
export function fmtDate(s: string, o: Intl.DateTimeFormatOptions = { weekday: 'short', day: 'numeric', month: 'short' }) {
  return parseYmd(s).toLocaleDateString('en-GB', o)
}
export const zoneText = (z: number[]) => `${fmtPace(z[0])}–${fmtPace(z[1])}`
export const initials = (n?: string) => (n || 'R').split(/\s+/).map((x) => x[0]).join('').slice(0, 2).toUpperCase()

export function goalLabel(g: { type: string; distance?: string | null; target_time_sec?: number | null }) {
  if (g.type === 'fitness') return 'Improve general fitness'
  const d = DLABEL[g.distance || ''] || g.distance
  if (g.target_time_sec) return `${d} — sub ${fmtDur(g.target_time_sec)}`
  return g.type === 'pr' ? `${d} — new PR` : `Finish a ${d}`
}

/** Minimal, safe markdown: paragraphs, "- " bullets and **bold**. Returns React-friendly blocks. */
export function mdBlocks(s: string): { kind: 'p' | 'ul'; items: string[] }[] {
  const out: { kind: 'p' | 'ul'; items: string[] }[] = []
  for (const line of (s || '').split('\n')) {
    const m = line.match(/^\s*[-•*]\s+(.*)/)
    if (m) {
      const last = out[out.length - 1]
      if (last && last.kind === 'ul') last.items.push(m[1]); else out.push({ kind: 'ul', items: [m[1]] })
    } else if (line.trim()) out.push({ kind: 'p', items: [line] })
  }
  return out
}
