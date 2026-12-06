/**
 * Offline support for runs.
 * If a finished run cannot be uploaded (no signal on the trail, server unreachable), it is stored in
 * the phone's IndexedDB and uploaded automatically when the connection returns.
 */
import { api, ApiError, type GpsPoint } from './api'

export interface QueuedRun {
  id?: number
  body: { workout_id: number | null; started_at: string; source: 'gps' | 'sim'; points: GpsPoint[]; feedback: { rpe: number; condition: string; notes: string } }
  distM: number; elapsed: number; queuedAt: string
}

const DB = 'runai', STORE = 'queued_runs'
function open(): Promise<IDBDatabase> {
  return new Promise((res, rej) => {
    const r = indexedDB.open(DB, 1)
    r.onupgradeneeded = () => r.result.createObjectStore(STORE, { keyPath: 'id', autoIncrement: true })
    r.onsuccess = () => res(r.result)
    r.onerror = () => rej(r.error)
  })
}
async function tx<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open()
  return new Promise((res, rej) => {
    const t = db.transaction(STORE, mode), req = fn(t.objectStore(STORE))
    req.onsuccess = () => res(req.result)
    req.onerror = () => rej(req.error)
  })
}

export const queueRun = (q: QueuedRun) => tx('readwrite', (s) => s.add(q))
export const queuedRuns = () => tx<QueuedRun[]>('readonly', (s) => s.getAll() as IDBRequest<QueuedRun[]>)
const removeQueued = (id: number) => tx('readwrite', (s) => s.delete(id))

/** True when the error means "could not reach the server" rather than "the server said no". */
export const isNetworkError = (e: unknown) => !(e instanceof ApiError) || e.status >= 500 || !navigator.onLine

let syncing = false
/** Upload any runs saved while offline. Returns how many were uploaded. */
export async function syncQueued(): Promise<number> {
  if (syncing || !navigator.onLine) return 0
  syncing = true
  let n = 0
  try {
    for (const q of await queuedRuns()) {
      try { await api.createRun(q.body); await removeQueued(q.id!); n++ } catch (e) {
        if (isNetworkError(e)) break
        await removeQueued(q.id!) // rejected by the server (e.g. invalid): don't retry forever
      }
    }
  } catch { /* IndexedDB unavailable */ } finally { syncing = false }
  if (n) window.dispatchEvent(new CustomEvent('runai:synced', { detail: n }))
  return n
}

export function startAutoSync() {
  syncQueued()
  window.addEventListener('online', () => { syncQueued() })
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') syncQueued() })
}
