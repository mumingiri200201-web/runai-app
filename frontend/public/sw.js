/* RunAI service worker: lets the installed app open and work without internet. */
const VERSION = 'runai-v2'
const SHELL = `${VERSION}-shell`
const TILES = `${VERSION}-tiles`
const API = `${VERSION}-api`
const MAX_TILES = 1500

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(['/', '/manifest.webmanifest', '/icon-192.png', '/icon-512.png', '/apple-touch-icon.png'])).then(() => self.skipWaiting()))
})
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k)))).then(() => self.clients.claim()))
})

async function trimTiles() {
  const c = await caches.open(TILES)
  const keys = await c.keys()
  for (let i = 0; i < keys.length - MAX_TILES; i++) await c.delete(keys[i])
}

self.addEventListener('fetch', (e) => {
  const req = e.request
  const url = new URL(req.url)
  if (req.method !== 'GET') return

  // Map tiles: use the saved copy if we have one, otherwise download and keep it for offline use.
  if (url.hostname.endsWith('tile.openstreetmap.org')) {
    e.respondWith(caches.open(TILES).then(async (c) => {
      const hit = await c.match(req)
      if (hit) return hit
      try {
        const res = await fetch(req)
        if (res.ok || res.type === 'opaque') { c.put(req, res.clone()); trimTiles() }
        return res
      } catch { return new Response('', { status: 504 }) }
    }))
    return
  }
  if (url.origin !== self.location.origin) return

  // API reads: fresh from the server when online, last saved copy when offline.
  if (url.pathname.startsWith('/api/')) {
    e.respondWith(fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(API).then((c) => c.put(req, copy)) }
      return res
    }).catch(async () => (await caches.open(API).then((c) => c.match(req))) || new Response(JSON.stringify({ detail: 'offline' }), { status: 503, headers: { 'Content-Type': 'application/json' } })))
    return
  }

  // App pages: network first, fall back to the cached app shell.
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).then((res) => { const copy = res.clone(); caches.open(SHELL).then((c) => c.put('/', copy)); return res })
      .catch(async () => (await caches.match('/')) || Response.error()))
    return
  }

  // Scripts, styles, fonts, images: cache first (file names change on every build).
  e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(SHELL).then((c) => c.put(req, copy)) }
    return res
  })))
})
