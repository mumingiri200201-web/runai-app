import { FormEvent, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Icon, Md, Spinner, Typing } from '../components/ui'
import { api, type ChatMsg } from '../lib/api'

const SUGGESTIONS = ['Can I run tomorrow?', 'Can I still achieve my goal?', 'I’ve got a busy week — can you lighten my plan?', 'How do I deal with shin splints?', 'What should I eat before a long run?', 'How do I run a faster 5K?', 'Is it OK to run with a cold?', 'How do I breathe better while running?']

export default function Coach() {
  const [msgs, setMsgs] = useState<ChatMsg[] | null>(null)
  const [ai, setAi] = useState(true)
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const loc = useLocation()
  const nav = useNavigate()
  const asked = useRef(false)

  const scroll = () => requestAnimationFrame(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' }))
  const send = async (content: string) => {
    content = content.trim()
    if (!content || busy) return
    setBusy(true)
    setMsgs((m) => [...(m ?? []), { id: -Date.now(), role: 'user', content, plan_changes: 0, created_at: '' }])
    scroll()
    try {
      const reply = await api.send(content)
      setMsgs((m) => [...(m ?? []), reply])
    } catch (e) {
      setMsgs((m) => [...(m ?? []), { id: -Date.now(), role: 'assistant', content: `Sorry — ${(e as Error).message}`, plan_changes: 0, created_at: '' }])
    } finally { setBusy(false); scroll() }
  }

  useEffect(() => {
    api.messages().then((r) => {
      setMsgs(r.messages); setAi(r.ai_enabled); scroll()
      const q = (loc.state as { ask?: string } | null)?.ask
      if (q && !asked.current) { asked.current = true; nav('.', { replace: true, state: null }); send(q) }
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const submit = (e: FormEvent) => { e.preventDefault(); const t = text; setText(''); send(t) }
  if (!msgs) return <Spinner />
  return (
    <>
      <div className="chatwrap">
        <div className="row between">
          <div><div className="eyebrow">AI running coach</div><div className="h1" style={{ marginTop: 8 }}>Coach</div></div>
          {msgs.length > 0 && <button className="link" onClick={() => api.clearChat().then(() => setMsgs([]))}>New chat</button>}
        </div>
        {msgs.length === 0 && (
          <>
            <div className="card" style={{ marginTop: 18, background: 'var(--ink)', color: '#fff', border: 0 }}>
              <div className="ai-badge" style={{ color: '#9DAAFF' }}><Icon.spark size={14} /> Knows your training</div>
              <p style={{ marginTop: 10, fontSize: 15 }}>Ask me anything about running: training, pacing, injuries, nutrition, recovery, gear or race day. When it helps, I use your profile, plan, logged runs, effort ratings and training load to make the answer personal.</p>
              {!ai && <p className="tiny" style={{ marginTop: 10, color: '#9FA1AB' }}>Running in offline coach mode: answers come from RunAI's built-in running knowledge and your data. Add an ANTHROPIC_API_KEY on the server for fully conversational AI answers.</p>}
            </div>
            <div className="sugg">{SUGGESTIONS.map((q) => <button key={q} onClick={() => send(q)}>{q}</button>)}</div>
          </>
        )}
        <div style={{ marginTop: 8 }}>
          {msgs.map((m) => m.role === 'user'
            ? <div key={m.id} className="msg u">{m.content}</div>
            : <div key={m.id} className="msg a"><Md text={m.content} />{m.plan_changes > 0 && <Link className="planchg" to="/plan">↻ Plan updated · {m.plan_changes} change{m.plan_changes > 1 ? 's' : ''} — view</Link>}</div>)}
          {busy && <div className="msg a"><Typing /></div>}
        </div>
      </div>
      <form className="composer" onSubmit={submit}>
        <input className="inp" placeholder="Ask your coach…" value={text} onChange={(e) => setText(e.target.value)} disabled={busy} maxLength={2000} />
        <button className="btn btn-p" type="submit" aria-label="Send" disabled={busy || !text.trim()}><Icon.send size={18} /></button>
      </form>
    </>
  )
}
