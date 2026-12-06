import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../App'
import { Icon, Spinner } from '../components/ui'
import { api, download, type GoalIn, type Profile } from '../lib/api'
import { fmtDur, parseDur } from '../lib/format'
import { DayPicker, GoalFields } from './Onboarding'

export default function ProfilePage() {
  const nav = useNavigate()
  const { me, signOut } = useAuth()
  const [p, setP] = useState<Profile | null>(null)
  const [g, setG] = useState<GoalIn | null>(null)
  const [pb5, setPb5] = useState('')
  const [tt, setTt] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.profile().then((r) => {
      setP(r.profile); setPb5(r.profile.pb_5k_sec ? fmtDur(r.profile.pb_5k_sec) : '')
      const goal = r.goal ?? { type: 'fitness', distance: null, race_date: null, target_time_sec: null }
      setG(goal); setTt(goal.target_time_sec ? fmtDur(goal.target_time_sec) : '')
    })
  }, [])
  if (!p || !g) return <Spinner />
  const num = (k: keyof Profile) => (e: React.ChangeEvent<HTMLInputElement>) => { const v = e.target.value; setP((prev) => prev && ({ ...prev, [k]: v === '' ? null : Number(v) })) }

  const save = async () => {
    setErr(''); setBusy(true)
    try {
      await api.saveProfile({ ...p, pb_5k_sec: parseDur(pb5) })
      await api.setGoal({ ...g, target_time_sec: g.type === 'fitness' ? null : parseDur(tt) })
      nav('/', { replace: true })
    } catch (x) { setErr((x as Error).message) } finally { setBusy(false) }
  }
  const del = async () => {
    if (!window.confirm('Delete your account and all runs permanently?')) return
    await api.deleteAccount(); signOut(); nav('/login')
  }

  return (
    <div className="view" style={{ paddingBottom: 40 }}>
      <div className="row between"><button className="iconbtn" onClick={() => nav(-1)} aria-label="Back"><Icon.back size={18} /></button><div className="h3">Profile & goal</div><div style={{ width: 40 }} /></div>
      <div className="stack" style={{ marginTop: 20 }}>
        <div className="field"><label htmlFor="n">Name</label><input id="n" className="inp" value={p.name} onChange={(e) => { const v = e.target.value; setP((prev) => prev && ({ ...prev, name: v })) }} /></div>
        <div className="grid3">
          <div className="field"><label htmlFor="a">Age</label><input id="a" className="inp" type="number" value={p.age ?? ''} onChange={num('age')} /></div>
          <div className="field"><label htmlFor="h">Height cm</label><input id="h" className="inp" type="number" value={p.height_cm ?? ''} onChange={num('height_cm')} /></div>
          <div className="field"><label htmlFor="w">Weight kg</label><input id="w" className="inp" type="number" value={p.weight_kg ?? ''} onChange={num('weight_kg')} /></div>
        </div>
        <div className="field"><label htmlFor="e">Experience</label><select id="e" className="inp" value={p.experience} onChange={(e) => { const v = e.target.value; setP((prev) => prev && ({ ...prev, experience: v })) }}>{['beginner', 'intermediate', 'advanced'].map((k) => <option key={k} value={k}>{k[0].toUpperCase() + k.slice(1)}</option>)}</select></div>
        <div className="grid2">
          <div className="field"><label htmlFor="k">Weekly km</label><input id="k" className="inp" type="number" value={p.weekly_km ?? ''} onChange={num('weekly_km')} /></div>
          <div className="field"><label htmlFor="pb">5K best</label><input id="pb" className="inp" placeholder="mm:ss" value={pb5} onChange={(e) => setPb5(e.target.value)} /></div>
        </div>
        <div className="field"><label>Training days</label><DayPicker days={p.training_days} onChange={(d) => setP((prev) => prev && ({ ...prev, training_days: d, runs_per_week: d.length }))} /></div>
        <div className="hr" />
        <GoalFields g={g} set={setG} tt={tt} setTt={setTt} />
      </div>
      {err && <div className="err">{err}</div>}
      <button className="btn btn-ink btn-full" style={{ marginTop: 22 }} onClick={save} disabled={busy}>{busy ? 'Rebuilding…' : 'Save & rebuild plan from today'}</button>
      <p className="tiny muted" style={{ marginTop: 8, textAlign: 'center' }}>Your run history is kept. Workouts from today onward are regenerated.</p>
      <div className="hr" style={{ margin: '24px 0' }} />
      <div className="h3">Your data</div>
      <p className="tiny muted" style={{ marginTop: 4 }}>Download every run you've logged: a spreadsheet (CSV) with distance, time, pace, effort and notes, or the full data (JSON) including routes and splits.</p>
      <div className="row" style={{ gap: 8, marginTop: 10 }}>
        <button className="btn btn-g" style={{ flex: 1 }} onClick={() => download('/api/runs/export?format=csv', 'runai-runs.csv').catch((e) => setErr(e.message))}>Export CSV</button>
        <button className="btn btn-g" style={{ flex: 1 }} onClick={() => download('/api/runs/export?format=json', 'runai-runs.json').catch((e) => setErr(e.message))}>Export JSON</button>
      </div>
      <div className="hr" style={{ margin: '24px 0' }} />
      <div className="tiny muted">Signed in as {me?.email}</div>
      <button className="btn btn-g btn-full" style={{ marginTop: 12 }} onClick={() => { signOut(); nav('/login') }}>Log out</button>
      <button className="btn btn-full" style={{ marginTop: 8, color: 'var(--bad)', border: '1.5px solid var(--bad)' }} onClick={del}>Delete account & data</button>
    </div>
  )
}
