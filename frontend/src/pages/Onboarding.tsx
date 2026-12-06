import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../App'
import { Icon } from '../components/ui'
import { api, type GoalIn, type Profile } from '../lib/api'
import { addDays, DLABEL, DOW, parseDur, ymd } from '../lib/format'

export const DEFAULT_PROFILE: Profile = { name: '', age: 25, height_cm: 170, weight_kg: 65, experience: 'intermediate', weekly_km: 20, runs_per_week: 4, pb_5k_sec: null, pb_10k_sec: null, training_days: [1, 3, 5, 6], units: 'km' }

export function DayPicker({ days, onChange }: { days: number[]; onChange: (d: number[]) => void }) {
  return (
    <div className="daypick">
      {DOW.map((d, i) => <button type="button" key={d} className={days.includes(i) ? 'on' : ''} onClick={() => onChange(days.includes(i) ? days.filter((x) => x !== i) : [...days, i].sort())}>{d.slice(0, 2)}</button>)}
    </div>
  )
}

export function GoalFields({ g, set, tt, setTt }: { g: GoalIn; set: (g: GoalIn) => void; tt: string; setTt: (s: string) => void }) {
  const race = g.type !== 'fitness'
  return (
    <div className="stack">
      <div className="grid2">
        {([['fitness', 'Get fitter', 'General fitness'], ['finish', 'Finish a distance', 'Complete it comfortably'], ['pr', 'Set a PR', 'Beat my best'], ['race', 'Target time', 'Finish under a time']] as const).map(([k, t, d]) => (
          <button type="button" key={k} className={`opt ${g.type === k ? 'on' : ''}`} onClick={() => set({ ...g, type: k, distance: k === 'fitness' ? null : g.distance || '10K', race_date: k === 'fitness' ? null : g.race_date || addDays(ymd(new Date()), 84) })}><b>{t}</b><span className="small muted">{d}</span></button>
        ))}
      </div>
      {race ? (
        <>
          <div className="field"><label>Distance</label><div className="chips">{Object.keys(DLABEL).map((k) => <button type="button" key={k} className={`chip ${g.distance === k ? 'on' : ''}`} onClick={() => set({ ...g, distance: k })}>{DLABEL[k]}</button>)}</div></div>
          <div className="grid2">
            <div className="field"><label htmlFor="g-date">Race date</label><input id="g-date" className="inp" type="date" min={addDays(ymd(new Date()), 7)} value={g.race_date || ''} onChange={(e) => set({ ...g, race_date: e.target.value })} /></div>
            <div className="field"><label htmlFor="g-tt">Target time {g.type === 'race' ? '' : '(optional)'}</label><input id="g-tt" className="inp" inputMode="numeric" placeholder={g.distance === 'M' ? '3:59:00' : g.distance === 'HM' ? '1:50:00' : '50:00'} value={tt} onChange={(e) => setTt(e.target.value)} /></div>
          </div>
        </>
      ) : <div className="note">You'll get a rolling 8-week plan focused on consistency, aerobic base and some speed work.</div>}
    </div>
  )
}

export default function Onboarding() {
  const { refresh } = useAuth()
  const nav = useNavigate()
  // The whole form is one draft object, saved to the device as the user types, so nothing is lost
  // if the page reloads (common on phones when switching apps) or the component re-mounts.
  const DRAFT = 'runai_onboarding_draft'
  const initial = (() => {
    try { const d = JSON.parse(localStorage.getItem(DRAFT) || 'null'); if (d && d.p && d.g) return d } catch { /* ignore */ }
    return { step: 1, p: DEFAULT_PROFILE, pb5: '', pb10: '', g: { type: 'race', distance: '10K', race_date: addDays(ymd(new Date()), 84), target_time_sec: null } as GoalIn, tt: '' }
  })()
  const [step, setStep] = useState<number>(initial.step)
  const [p, setPState] = useState<Profile>(initial.p)
  const [pb5, setPb5] = useState<string>(initial.pb5)
  const [pb10, setPb10] = useState<string>(initial.pb10)
  const [g, setG] = useState<GoalIn>(initial.g)
  const [tt, setTt] = useState<string>(initial.tt)
  // Functional updates: each change merges into the latest state instead of a possibly stale copy.
  const upd = (patch: Partial<Profile>) => setPState((prev) => ({ ...prev, ...patch }))
  useEffect(() => { try { localStorage.setItem(DRAFT, JSON.stringify({ step, p, pb5, pb10, g, tt })) } catch { /* storage full */ } }, [step, p, pb5, pb10, g, tt])
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const next = async () => {
    setErr('')
    if (step === 2 && (p.training_days.length < 2 || p.training_days.length > 6)) return setErr('Pick between 2 and 6 training days')
    if (step < 3) return setStep(step + 1)
    const goal: GoalIn = { ...g, target_time_sec: g.type === 'fitness' ? null : parseDur(tt) }
    if (goal.type === 'race' && !goal.target_time_sec) return setErr('Add a target time, e.g. 1:50:00')
    setBusy(true)
    try {
      await api.saveProfile({ ...p, runs_per_week: p.training_days.length, pb_5k_sec: parseDur(pb5), pb_10k_sec: parseDur(pb10) })
      await api.setGoal(goal)
      try { localStorage.removeItem(DRAFT) } catch { /* ignore */ }
      await refresh()
      nav('/', { replace: true })
    } catch (x) { setErr((x as Error).message) } finally { setBusy(false) }
  }
  const num = (k: keyof Profile) => (e: React.ChangeEvent<HTMLInputElement>) => { const v = e.target.value; upd({ [k]: v === '' ? null : Number(v) } as Partial<Profile>) }

  return (
    <div className="view" style={{ paddingBottom: 40 }}>
      <div className="row between">
        <button className="iconbtn" onClick={() => setStep(Math.max(1, step - 1))} aria-label="Back" style={{ visibility: step > 1 ? 'visible' : 'hidden' }}><Icon.back size={18} /></button>
        <div className="wordmark">RUNAI</div><div style={{ width: 40 }} />
      </div>
      <div className="steps">{[1, 2, 3].map((i) => <i key={i} className={step >= i ? 'on' : ''} />)}</div>
      <div className="eyebrow">Step {step} of 3</div>
      <div className="h1" style={{ margin: '8px 0 22px' }}>{['About you', 'Your running now', 'Your goal'][step - 1]}</div>

      {step === 1 && (
        <div className="stack">
          <div className="field"><label htmlFor="name">Name</label><input id="name" className="inp" value={p.name} placeholder="Your first name" onChange={(e) => { const v = e.target.value; upd({ name: v }) }} /></div>
          <div className="grid3">
            <div className="field"><label htmlFor="age">Age</label><input id="age" className="inp" type="number" value={p.age ?? ''} onChange={num('age')} /></div>
            <div className="field"><label htmlFor="h">Height cm</label><input id="h" className="inp" type="number" value={p.height_cm ?? ''} onChange={num('height_cm')} /></div>
            <div className="field"><label htmlFor="w">Weight kg</label><input id="w" className="inp" type="number" value={p.weight_kg ?? ''} onChange={num('weight_kg')} /></div>
          </div>
          <div className="field"><label>Running experience</label><div className="stack">
            {([['beginner', 'Beginner', 'Running under a year, or returning'], ['intermediate', 'Intermediate', 'Run regularly, maybe raced a few times'], ['advanced', 'Advanced', 'Structured training, chasing PRs']] as const).map(([k, t, d]) => (
              <button key={k} type="button" className={`opt ${p.experience === k ? 'on' : ''}`} onClick={() => upd({ experience: k })}><b>{t}</b><span className="small muted">{d}</span></button>
            ))}
          </div></div>
        </div>
      )}
      {step === 2 && (
        <div className="stack">
          <div className="grid2">
            <div className="field"><label htmlFor="km">Weekly distance (km)</label><input id="km" className="inp" type="number" value={p.weekly_km ?? ''} onChange={num('weekly_km')} /></div>
            <div className="field"><label>Runs per week</label><div className="inp" aria-live="polite" style={{ display: 'flex', alignItems: 'center' }}>{p.training_days.length} <span className="small muted" style={{ marginLeft: 6 }}>= days picked below</span></div></div>
          </div>
          <div className="grid2">
            <div className="field"><label htmlFor="pb5">5K best (mm:ss)</label><input id="pb5" className="inp" placeholder="e.g. 26:30" value={pb5} onChange={(e) => setPb5(e.target.value)} /></div>
            <div className="field"><label htmlFor="pb10">10K best (optional)</label><input id="pb10" className="inp" placeholder="e.g. 55:00" value={pb10} onChange={(e) => setPb10(e.target.value)} /></div>
          </div>
          <div className="field"><label>Preferred training days</label><DayPicker days={p.training_days} onChange={(d) => upd({ training_days: d, runs_per_week: d.length })} /><div className="tiny muted">Pick 2–6 days; this sets how many runs per week your plan has. Your long run lands on the weekend if you choose one.</div></div>
        </div>
      )}
      {step === 3 && <GoalFields g={g} set={setG} tt={tt} setTt={setTt} />}
      {err && <div className="err">{err}</div>}
      <button className="btn btn-ink btn-full" style={{ marginTop: 28 }} onClick={next} disabled={busy}>{busy ? 'Building your plan…' : step === 3 ? 'Build my plan' : 'Continue'}</button>
    </div>
  )
}
