import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { api, ApiError, getToken, setToken } from './lib/api'
import Coach from './pages/Coach'
import Login from './pages/Login'
import Onboarding from './pages/Onboarding'
import PlanPage from './pages/Plan'
import ProfilePage from './pages/Profile'
import Progress from './pages/Progress'
import RunDetail from './pages/RunDetail'
import RunPage from './pages/Run'
import Today from './pages/Today'

interface Me { id: number; email: string; has_profile: boolean; has_goal: boolean }
interface AuthCtx { me: Me | null; refresh: () => Promise<void>; signIn: (token: string) => Promise<void>; signOut: () => void }
const Ctx = createContext<AuthCtx>(null!)
export const useAuth = () => useContext(Ctx)

function Guard({ children }: { children: JSX.Element }) {
  const { me } = useAuth()
  const loc = useLocation()
  if (!me) return <Navigate to="/login" replace />
  if ((!me.has_profile || !me.has_goal) && loc.pathname !== '/onboarding') return <Navigate to="/onboarding" replace />
  return children
}

export default function App() {
  // The signed-in user is remembered on the device so the app still opens without internet.
  const ME_KEY = 'runai_me'
  const [me, setMeState] = useState<Me | null>(() => { try { return getToken() ? JSON.parse(localStorage.getItem(ME_KEY) || 'null') : null } catch { return null } })
  const setMe = (m: Me | null) => { setMeState(m); try { m ? localStorage.setItem(ME_KEY, JSON.stringify(m)) : localStorage.removeItem(ME_KEY) } catch { /* ignore */ } }
  const [loading, setLoading] = useState(() => !!getToken() && !localStorage.getItem('runai_me'))

  const refresh = useCallback(async () => {
    if (!getToken()) { setMe(null); return }
    try { setMe(await api.me()) } catch (e) { if (e instanceof ApiError && e.status === 401) { setToken(null); setMe(null) } /* offline: keep the remembered user */ }
  }, [])
  useEffect(() => { refresh().finally(() => setLoading(false)) }, [refresh])

  const signIn = async (token: string) => { setToken(token); await refresh() }
  const signOut = () => {
    setToken(null); setMe(null)
    // Remove this account's saved data from the device.
    if ('caches' in window) caches.keys().then((ks) => ks.filter((k) => k.endsWith('-api')).forEach((k) => caches.delete(k))).catch(() => undefined)
  }

  if (loading) return <div className="loading"><div style={{ textAlign: 'center' }}><div className="wordmark" style={{ fontSize: 26 }}>RUNAI</div><Spinner dark={false} /></div></div>
  return (
    <Ctx.Provider value={{ me, refresh, signIn, signOut }}>
      <Routes>
        <Route path="/login" element={me ? <Navigate to="/" replace /> : <Login />} />
        <Route path="/onboarding" element={<Guard><Onboarding /></Guard>} />
        <Route path="/run" element={<Guard><RunPage /></Guard>} />
        <Route path="/runs/:id" element={<Guard><RunDetail /></Guard>} />
        <Route path="/profile" element={<Guard><ProfilePage /></Guard>} />
        <Route element={<Guard><Layout /></Guard>}>
          <Route path="/" element={<Today />} />
          <Route path="/plan" element={<PlanPage />} />
          <Route path="/progress" element={<Progress />} />
          <Route path="/coach" element={<Coach />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Ctx.Provider>
  )
}
