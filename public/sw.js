/* KrishiJal Progressive Web App Service Worker */
const CACHE_VERSION = 'krishijal-v3';
const SHELL_CACHE = `${CACHE_VERSION}-shell`;
const STATIC_CACHE = `${CACHE_VERSION}-static`;

const PRECACHE_URLS = [
  '/offline',
  '/manifest.json',
  '/icons/icon-192x192.png',
  '/icons/icon-512x512.png',
  '/icons/icon-maskable-192x192.png',
  '/icons/icon-maskable-512x512.png',
  '/icons/apple-touch-icon.png',
];

const APP_SHELL_ROUTES = new Set([
  '/',
  '/login',
  '/register',
  '/dashboard',
  '/my-fields',
  '/soil-monitoring',
  '/weather',
  '/irrigation-schedule',
  '/alerts',
  '/history',
  '/reports',
  '/ai-assistant',
  '/settings',
  '/offline',
]);

function isSensitiveOrLiveApiRequest(url, request) {
  if (request.headers && request.headers.has('Authorization')) {
    return true;
  }
  if (url.port === '8000') {
    return true;
  }
  if (
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/backend-api/')
  ) {
    return true;
  }
  if (url.hostname.includes('openweathermap.org')) {
    return true;
  }
  return false;
}

function isStaticUiResource(url) {
  return (
    url.pathname.startsWith('/_next/static/') ||
    url.pathname.startsWith('/icons/') ||
    url.pathname === '/manifest.json' ||
    /\.(?:js|css|png|jpg|jpeg|svg|webp|ico|woff2?)$/i.test(url.pathname)
  );
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(SHELL_CACHE)
      .then((cache) =>
        Promise.allSettled(
          PRECACHE_URLS.map((asset) =>
            cache.add(new Request(asset, { cache: 'reload' }))
          )
        )
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== SHELL_CACHE && k !== STATIC_CACHE)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') {
    return;
  }

  const url = new URL(request.url);

  // 1. Explicit Network-Only Policy for Live Telemetry, Weather, Auth & ML Predictions
  // Never store sensitive farmer data or stale telemetry/predictions in SW CacheStorage.
  if (isSensitiveOrLiveApiRequest(url, request)) {
    event.respondWith(
      fetch(request, { cache: 'no-store' }).catch((err) => {
        const isBrowserOffline = typeof self.navigator !== 'undefined' && self.navigator.onLine === false;
        if (!isBrowserOffline && url.origin !== self.location.origin) {
          // Allow client-side fetchBackendWithRetry to fall back cleanly (e.g. 127.0.0.1 or /backend-api proxy)
          return Promise.reject(err);
        }
        return new Response(
          JSON.stringify({
            offline: isBrowserOffline,
            backendOffline: !isBrowserOffline,
            cached: false,
            stale: true,
            detail: isBrowserOffline
              ? 'Offline: live soil moisture, weather forecasts, and ML irrigation predictions require an active internet connection.'
              : 'Unable to reach FastAPI backend server on port 8000. Start the backend server with npm run backend.',
          }),
          {
            status: 503,
            statusText: isBrowserOffline ? 'Service Unavailable (Offline)' : 'Backend Unreachable',
            headers: {
              'Content-Type': 'application/json',
              'Cache-Control': 'no-store',
              'X-KrishiJal-Cache-Status': isBrowserOffline ? 'offline-no-cache' : 'backend-unreachable',
            },
          }
        );
      })
    );
    return;
  }

  // Only handle same-origin UI/navigation requests in SW caches
  if (url.origin !== self.location.origin) {
    return;
  }

  // 2. Navigation Requests (App Shell): Network-First with Shell Cache + /offline Fallback
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((networkResponse) => {
          if (
            networkResponse &&
            networkResponse.status === 200 &&
            APP_SHELL_ROUTES.has(url.pathname)
          ) {
            const copy = networkResponse.clone();
            caches.open(SHELL_CACHE).then((cache) => cache.put(url.pathname, copy));
          }
          return networkResponse;
        })
        .catch(async () => {
          const cachedShell = await caches.match(url.pathname);
          if (cachedShell) {
            return cachedShell;
          }
          const offlinePage = await caches.match('/offline');
          if (offlinePage) {
            return offlinePage;
          }
          return new Response(
            '<h1>KrishiJal is Offline</h1><p>Please reconnect to load live farm telemetry and irrigation schedules.</p>',
            { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
          );
        })
    );
    return;
  }

  // 3. Static Assets & UI Resources: Stale-While-Revalidate
  if (isStaticUiResource(url)) {
    event.respondWith(
      caches.open(STATIC_CACHE).then(async (cache) => {
        const cached = await cache.match(request);
        const fetchPromise = fetch(request)
          .then((networkResponse) => {
            if (networkResponse && networkResponse.status === 200) {
              cache.put(request, networkResponse.clone());
            }
            return networkResponse;
          })
          .catch(() => cached);

        return cached || fetchPromise;
      })
    );
  }
});

// Web Push Notification Event Listener
self.addEventListener('push', (event) => {
  if (!event.data) return;
  let data = {
    title: 'KrishiJal Alert',
    body: 'Check your irrigation schedule.',
    url: '/alerts',
    tag: 'krishijal-alert',
    alert_id: null,
    field_id: null,
  };
  try {
    const parsed = event.data.json();
    if (parsed && typeof parsed === 'object') {
      data = { ...data, ...parsed };
    }
  } catch {
    data.body = event.data.text();
  }

  const targetUrl = typeof data.url === 'string' && data.url.startsWith('/') ? data.url : '/alerts';

  event.waitUntil(
    self.registration.showNotification(data.title || 'KrishiJal Alert', {
      body: data.body || '',
      icon: '/icons/icon-192x192.png',
      badge: '/icons/icon-192x192.png',
      tag: data.tag || 'krishijal-alert',
      renotify: true,
      timestamp: data.timestamp ? Date.parse(data.timestamp) || Date.now() : Date.now(),
      data: {
        url: targetUrl,
        alertId: data.alert_id || null,
        fieldId: data.field_id || null,
      },
    })
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const rawUrl = (event.notification.data && event.notification.data.url) || '/alerts';
  const safePath = typeof rawUrl === 'string' && rawUrl.startsWith('/') ? rawUrl : '/alerts';
  const targetUrl = new URL(safePath, self.location.origin).href;

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(async (clientsArr) => {
      for (const client of clientsArr) {
        if ('focus' in client && client.url && client.url.startsWith(self.location.origin)) {
          if ('navigate' in client) {
            try {
              await client.navigate(targetUrl);
            } catch {
              // ignore navigation restrictions on focused tab
            }
          }
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
      return undefined;
    })
  );
});
