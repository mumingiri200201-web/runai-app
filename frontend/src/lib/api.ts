const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''
const TOKEN_KEY = 'runai_token'

export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY))

/** Download a file from the API with the login token (used for exporting runs). */
export async function download(path: string, filename: string) {
  const res = await fetch(BASE + path, { headers: { Authorization: `Bearer ${getToken()}` } })
  if (!res.ok) throw new ApiError(res.status, res.statusText)
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a'); a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function req<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (opts.body && typeof opts.body === 'string') headers['Content-Type'] = 'application/json'
  const res = await fetch(BASE + path, { ...opts, headers })
  if (res.status === 401 && token) {
    setToken(null)
    window.location.assign('/login')
  }
  if (!res.ok) {
    let msg = res.statusText
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : Array.isArray(j.detail) ? j.detail.map((d: { msg: string }) => d.msg).join(', ') : msg
    } catch { /* not json */ }
    throw new ApiError(res.status, msg)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) })

// ---------- types ----------
export interface Segment { label: string; km: number; zone: string; pace_text: string; reps?: number; rep?: number; rec?: number; fartlek?: number }
export interface Workout {
  id: number; date: string; week_index: number; type: string; title: string; distance_km: number; purpose: string
  status: 'planned' | 'done' | 'missed' | 'modified' | 'rest'; classification: string | null; classification_label: string | null
  run_id: number | null; orig_title: string | null; mod_note: string | null; target_pace: [number, number] | null
  est_duration_sec: number; segments: Segment[]
}
export interface Adjustment { id: number; date: string; trigger: string; reason: string; source: string; changes: { workout_id: number; date: string; from: string; to: string }[] }
export interface Goal { type: string; distance: string | null; distance_label?: string; race_date: string | null; target_time_sec: number | null; days_to_race?: number | null }
export interface Plan {
  id: number; start_date: string; end_date: string; today: string; goal: Goal
  zones: Record<string, [number, number]>
  weeks: { i: number; start: string; phase: string; target_km: number; actual_km: number; done: number; total: number }[]
  workouts: Workout[]; adjustments: Adjustment[]
}
export interface Load { acute_km: number; chronic_km: number; acwr: number | null; status: string; tone: string }
export interface Rec { category: string; tone: string; text: string }
export interface Predictions { source: string; '5K': number; '10K': number; HM: number; M: [number, number] }
export interface Dashboard {
  today: string; name: string; goal: Goal; plan: { weeks: number; progress: number; week_number: number }
  today_workout: Workout | null; next_workout: Workout | null
  week: { planned_km: number; actual_km: number; total: number; done: number; missed: number }
  predictions: Predictions; longest_run: { value: number; date: string; run_id: number } | null; load: Load
  recommendations: Rec[]; notifications: { id: number; kind: string; text: string; created_at: string }[]; latest_adjustment: Adjustment | null
}
export interface RunSummary {
  id: number; workout_id: number | null; date: string; started_at: string; ended_at: string; type: string; title: string
  distance_km: number; duration_sec: number; avg_pace_sec: number; classification: string | null; classification_label: string | null
  rpe: number | null; condition: string | null
}
export interface Run extends RunSummary {
  avg_speed_kmh: number; max_speed_kmh: number; route: [number, number][]; elevation: number[]; elevation_gain_m: number
  splits: { km: number; sec: number }[]; calories_est: number; source: string; class_detail: string | null; prs: string[]; notes: string
  pacing: { kind: string; text: string } | null
  analysis: { text: string; source: string; adjustments: Adjustment[] } | null
  workout: Workout | null
}
export type HistoryItem = ({ kind: 'run' } & RunSummary) | { kind: 'missed'; workout_id: number; date: string; type: string; title: string; distance_km: number }
export interface Record_ { value: number; run_id: number; date: string }
export interface Analytics {
  totals: { last_30_days_km: number; runs: number; avg_week_km: number; completion: number; completed: number; scheduled: number; streak_weeks: number }
  weekly: { week_start: string; planned_km: number | null; actual_km: number }[]
  pace_trend: { date: string; run_id: number; type: string; distance_km: number; avg_pace_sec: number }[]
  easy_zone: [number, number]; load: Load; predictions: Predictions
  records: { k1: Record_ | null; k5: Record_ | null; k10: Record_ | null; longest: Record_ | null }
}
export interface Profile {
  name: string; age: number | null; height_cm: number | null; weight_kg: number | null; experience: string
  weekly_km: number; runs_per_week: number; pb_5k_sec: number | null; pb_10k_sec: number | null; training_days: number[]; units: string
}
export interface GoalIn { type: string; distance: string | null; race_date: string | null; target_time_sec: number | null }
export interface ChatMsg { id: number; role: 'user' | 'assistant'; content: string; plan_changes: number; created_at: string }
export interface GpsPoint { lat: number; lng: number; alt?: number | null; acc?: number | null; t: number; seg: number }

// ---------- endpoints ----------
export const api = {
  register: (email: string, password: string) => req<{ access_token: string }>('/api/auth/register', json('POST', { email, password })),
  login: (email: string, password: string) =>
    req<{ access_token: string }>('/api/auth/login', { method: 'POST', body: new URLSearchParams({ username: email, password }) }),
  me: () => req<{ id: number; email: string; has_profile: boolean; has_goal: boolean }>('/api/auth/me'),
  deleteAccount: () => req<void>('/api/auth/me', { method: 'DELETE' }),
  profile: () => req<{ profile: Profile; goal: (GoalIn & { id: number }) | null }>('/api/profile'),
  saveProfile: (p: Profile) => req<Profile>('/api/profile', json('PUT', p)),
  setGoal: (g: GoalIn) => req<{ weeks: number }>('/api/goals', json('POST', g)),
  plan: () => req<Plan>('/api/plan'),
  adapt: (reason: 'fatigue' | 'busy' | 'load', note?: string) => req<Adjustment>('/api/plan/adapt', json('POST', { reason, note })),
  dashboard: () => req<Dashboard>('/api/dashboard'),
  analytics: () => req<Analytics>('/api/analytics'),
  readNotifications: () => req<void>('/api/notifications/read', { method: 'POST' }),
  runs: (f: { type?: string } = {}) => req<HistoryItem[]>(`/api/runs${f.type && f.type !== 'all' ? `?type=${encodeURIComponent(f.type)}` : ''}`),
  run: (id: number) => req<Run>(`/api/runs/${id}`),
  createRun: (body: { workout_id: number | null; started_at: string; source: 'gps' | 'sim'; points: GpsPoint[]; feedback: { rpe: number; condition: string; notes: string } }) =>
    req<Run>('/api/runs', json('POST', body)),
  regenerateAnalysis: (id: number) => req<Run>(`/api/runs/${id}/analysis`, { method: 'POST' }),
  deleteRun: (id: number) => req<void>(`/api/runs/${id}`, { method: 'DELETE' }),
  messages: () => req<{ ai_enabled: boolean; messages: ChatMsg[] }>('/api/coach/messages'),
  send: (content: string) => req<ChatMsg>('/api/coach/messages', json('POST', { content })),
  clearChat: () => req<void>('/api/coach/messages', { method: 'DELETE' }),
}
