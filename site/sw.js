// Service worker (SPECS §6):
// - Estructura de la app: cache-first. En segundo plano se revalida, así que
//   un despliegue nuevo se ve en la siguiente visita.
// - data/agenda.json: network-first; si no hay red, la última copia guardada,
//   marcada con la cabecera X-Agenda-Origen: cache.
// - Teselas de OSM y otros orígenes: no pasan por aquí.
// Sube VERSION al cambiar la lista SHELL.

const VERSION = 'v2';
const SHELL_CACHE = `agenda-shell-${VERSION}`;
const DATA_CACHE = 'agenda-data';
const DATA_PATH = 'data/agenda.json';

const SHELL = [
  './',
  'index.html',
  'manifest.webmanifest',
  'css/main.css',
  'js/theme-init.js',
  'js/app.js',
  'js/dates.js',
  'js/detail.js',
  'js/dom.js',
  'js/filters.js',
  'js/i18n.js',
  'js/ics.js',
  'js/map.js',
  'js/render.js',
  'js/state.js',
  'i18n/es.json',
  'i18n/eu.json',
  'icons/sprite.svg',
  'fonts/big-shoulders-display-800-latin.woff2',
  'icons/favicon.svg',
  'icons/icon-192.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k.startsWith('agenda-shell-') && k !== SHELL_CACHE).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

async function networkFirstData(request) {
  const cache = await caches.open(DATA_CACHE);
  try {
    const response = await fetch(request, { cache: 'no-cache' });
    if (response.ok) {
      await cache.put(DATA_PATH, response.clone());
      return response;
    }
    throw new Error(`HTTP ${response.status}`);
  } catch (error) {
    const cached = await cache.match(DATA_PATH);
    if (!cached) throw error;
    const headers = new Headers(cached.headers);
    headers.set('X-Agenda-Origen', 'cache');
    return new Response(cached.body, { status: 200, statusText: 'OK', headers });
  }
}

async function cacheFirst(event, request, cacheKey = request) {
  const cache = await caches.open(SHELL_CACHE);
  const cached = await cache.match(cacheKey, { ignoreSearch: request.mode === 'navigate' });
  const refresh = fetch(request).then((response) => {
    if (response.ok && response.type === 'basic') cache.put(cacheKey, response.clone());
    return response;
  });
  if (cached) {
    event.waitUntil(refresh.catch(() => {}));
    return cached;
  }
  return refresh;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname.endsWith(`/${DATA_PATH}`)) {
    event.respondWith(networkFirstData(request));
  } else if (request.mode === 'navigate') {
    event.respondWith(cacheFirst(event, request, new URL('index.html', self.registration.scope).href));
  } else {
    event.respondWith(cacheFirst(event, request));
  }
});
