import { FormEvent, useState } from 'react'
import { useAuth } from '../App'
import { api } from '../lib/api'

export default function Login() {
  const { signIn } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('register')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setErr(''); setBusy(true)
    try {
      const r = mode === 'register' ? await api.register(email, password) : await api.login(email, password)
      await signIn(r.access_token)
    } catch (x) { setErr((x as Error).message) } finally { setBusy(false) }
  }

  return (
    <div className="welcome">
      <svg width="420" height="420" viewBox="0 0 420 420" style={{ position: 'absolute', right: -120, top: 40, opacity: 0.35 }} aria-hidden="true">
        {[0, 1, 2, 3, 4, 5, 6].map((i) => <ellipse key={i} cx="210" cy="210" rx={60 + i * 24} ry={40 + i * 20} fill="none" stroke="#fff" strokeWidth="1.5" transform={`rotate(${-20 + i * 4} 210 210)`} />)}
      </svg>
      <div className="row between"><div className="wordmark">RUNAI</div><div className="tiny" style={{ opacity: 0.75 }}>AI running coach</div></div>
      <div className="big">Run<br />smarter,<br />not just<br />more.</div>
      <p style={{ marginTop: 18, fontSize: 16, opacity: 0.88, maxWidth: 330 }}>GPS tracking, a training plan built around you, and an AI coach that reads every run you log.</p>
      <form onSubmit={submit} style={{ marginTop: 24, display: 'flex', flexDirection: 'column', gap: 10, position: 'relative' }}>
        <input className="inp" type="email" required placeholder="Email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} style={{ color: 'var(--ink)' }} />
        <input className="inp" type="password" required minLength={8} placeholder="Password (8+ characters)" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} value={password} onChange={(e) => setPassword(e.target.value)} style={{ color: 'var(--ink)' }} />
        {err && <div className="err" style={{ color: '#FFD9DB' }}>{err}</div>}
        <button className="btn btn-w btn-full" disabled={busy}>{busy ? '…' : mode === 'register' ? 'Create account' : 'Log in'}</button>
        <button type="button" className="btn btn-full" style={{ color: '#fff', border: '1.5px solid rgba(255,255,255,.6)' }} onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setErr('') }}>
          {mode === 'register' ? 'I already have an account' : 'Create a new account'}
        </button>
      </form>
      <p className="tiny" style={{ opacity: 0.7, marginTop: 14, textAlign: 'center' }}>Training guidance only — not medical advice.</p>
    </div>
  )
}
