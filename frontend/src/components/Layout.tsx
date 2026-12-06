import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { queuedRuns } from '../lib/offline'
import { Icon } from './ui'

export default function Layout() {
  const nav = useNavigate()
  const [online, setOnline] = useState(navigator.onLine)
  const [pending, setPending] = useState(0)
  const [toast, setToast] = useState('')
  useEffect(() => {
    const upd = () => { setOnline(navigator.onLine); queuedRuns().then((q) => setPending(q.length)).catch(() => undefined) }
    const synced = (e: Event) => { const n = (e as CustomEvent<number>).detail; setToast(`${n} run${n > 1 ? 's' : ''} saved offline ${n > 1 ? 'have' : 'has'} been uploaded`); upd(); setTimeout(() => setToast(''), 5000) }
    upd()
    window.addEventListener('online', upd); window.addEventListener('offline', upd); window.addEventListener('runai:synced', synced)
    return () => { window.removeEventListener('online', upd); window.removeEventListener('offline', upd); window.removeEventListener('runai:synced', synced) }
  }, [])
  const tab = (to: string, icon: JSX.Element, label: string) => (
    <NavLink to={to} end className={({ isActive }) => `tab ${isActive ? 'on' : ''}`} aria-label={label}>{icon}<span>{label}</span></NavLink>
  )
  return (
    <>
      {(!online || pending > 0 || toast) && (
        <div role="status" style={{ position: 'sticky', top: 0, zIndex: 50, background: toast ? 'var(--good)' : 'var(--ink)', color: '#fff', fontSize: 13, padding: '8px 16px', textAlign: 'center' }}>
          {toast || (!online ? `Offline — you can still track runs${pending ? ` · ${pending} waiting to upload` : ''}` : `${pending} run${pending > 1 ? 's' : ''} waiting to upload…`)}
        </div>
      )}
      <Outlet />
      <nav className="tabbar">
        {tab('/', <Icon.home />, 'Today')}
        {tab('/plan', <Icon.cal />, 'Plan')}
        <button className="runbtn" onClick={() => nav('/run')} aria-label="Start a run"><Icon.play size={24} /></button>
        {tab('/progress', <Icon.chart />, 'Progress')}
        {tab('/coach', <Icon.chat />, 'Coach')}
      </nav>
    </>
  )
}
