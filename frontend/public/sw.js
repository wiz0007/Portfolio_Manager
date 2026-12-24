/* Zero-Risk Service Worker for Portfolio Manager static shell & hashed bundles */
const CACHE_VERSION = 'pm-static-v1';
const SHELL_FALLBACK = '/offline.html';
const OFFLINE_ASSETS = [SHELL_FALLBACK, '/offline.js'];
const MAX_IMMUTABLE_ENTRIES = 160;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION).then((cache) => cache.addAll(OFFLINE_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function trimImmutableCache(cacheName) {
  const cache = await caches.open(cacheName);
  const keys = await cache.keys();
  if (keys.length > MAX_IMMUTABLE_ENTRIES) {
    await Promise.all(keys.slice(0, keys.length - MAX_IMMUTABLE_ENTRIES).map((req) => cache.delete(req)));
  }
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Strictly bypass all API, Django admin, auth, and dynamic backend endpoints
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/admin/') || url.pathname.startsWith('/static/')) {
    return;
  }

  // Network-first for navigation HTML requests; fallback to /offline.html when offline
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(async () => {
        const cache = await caches.open(CACHE_VERSION);
        const offline = await cache.match(SHELL_FALLBACK);
        return offline || new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain' } });
      })
    );
    return;
  }

  // Cache-first for Vite content-hashed immutable bundles under /assets/
  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(
      caches.open(CACHE_VERSION).then(async (cache) => {
        const cached = await cache.match(request);
        if (cached) return cached;
        try {
          const response = await fetch(request);
          if (response && response.ok && response.type === 'basic') {
            event.waitUntil(cache.put(request, response.clone()).then(() => trimImmutableCache(CACHE_VERSION)));
          }
          return response;
        } catch {
          return new Response('', { status: 503, statusText: 'Offline' });
        }
      })
    );
  }
});
