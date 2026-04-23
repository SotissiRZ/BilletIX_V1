/* ================================================================
   BilletiX Scanner PWA — Service Worker
   Enables offline-first QR scanning for access control agents
   ================================================================ */

const CACHE_VERSION = 'billetix-scanner-v1.2';
const STATIC_CACHE = `${CACHE_VERSION}-static`;
const API_CACHE = `${CACHE_VERSION}-api`;

// Assets to cache on install
const PRECACHE_ASSETS = [
  '/static/css/billetix.css',
  '/static/js/billetix.js',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
];

// ─── Install ──────────────────────────────────────────────────
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then(cache => {
      return cache.addAll(PRECACHE_ASSETS.map(url => new Request(url, { cache: 'reload' })));
    }).then(() => self.skipWaiting())
  );
});

// ─── Activate ────────────────────────────────────────────────
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(cacheNames =>
      Promise.all(
        cacheNames
          .filter(name => name.startsWith('billetix-') && name !== STATIC_CACHE && name !== API_CACHE)
          .map(name => caches.delete(name))
      )
    ).then(() => self.clients.claim())
  );
});

// ─── Fetch Strategy ─────────────────────────────────────────
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);

  // Scanner pages — Network First, fallback to cache
  if (url.pathname.startsWith('/scanner/')) {
    event.respondWith(networkFirst(request));
    return;
  }

  // Static assets — Cache First
  if (url.pathname.startsWith('/static/')) {
    event.respondWith(cacheFirst(request));
    return;
  }

  // Scanner API — background sync if offline
  if (url.pathname === '/scanner/api/scan/') {
    event.respondWith(scanWithOfflineSupport(request));
    return;
  }

  // Default — Network with cache fallback
  event.respondWith(networkFirst(request));
});

// ─── Strategies ──────────────────────────────────────────────

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(STATIC_CACHE);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    return new Response('Offline', { status: 503 });
  }
}

async function networkFirst(request) {
  try {
    const response = await fetch(request);
    if (response.ok && request.method === 'GET') {
      const cache = await caches.open(STATIC_CACHE);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    if (cached) return cached;
    // Return offline scanner page
    return caches.match('/scanner/offline/') || new Response(
      offlineScannerHTML(),
      { headers: { 'Content-Type': 'text/html; charset=utf-8' } }
    );
  }
}

async function scanWithOfflineSupport(request) {
  try {
    return await fetch(request);
  } catch {
    // Queue for background sync when back online
    const body = await request.clone().json().catch(() => ({}));
    await queueOfflineScan(body);
    return new Response(JSON.stringify({
      result: 'queued',
      message: 'Scan enregistré hors-ligne. Sera synchronisé au retour de la connexion.',
      offline: true,
    }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  }
}

// ─── Offline Scan Queue ──────────────────────────────────────

const DB_NAME = 'billetix-offline';
const STORE = 'pending-scans';

function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = e => {
      e.target.result.createObjectStore(STORE, { keyPath: 'id', autoIncrement: true });
    };
    req.onsuccess = e => resolve(e.target.result);
    req.onerror = e => reject(e.target.error);
  });
}

async function queueOfflineScan(scanData) {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).add({ ...scanData, queued_at: new Date().toISOString() });
    tx.oncomplete = resolve;
    tx.onerror = reject;
  });
}

async function getPendingScans() {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readonly');
    const req = tx.objectStore(STORE).getAll();
    req.onsuccess = e => resolve(e.result);
    req.onerror = e => reject(e.error);
  });
}

async function clearScan(id) {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).delete(id);
    tx.oncomplete = resolve;
    tx.onerror = reject;
  });
}

// ─── Background Sync ────────────────────────────────────────
self.addEventListener('sync', event => {
  if (event.tag === 'sync-offline-scans') {
    event.waitUntil(syncOfflineScans());
  }
});

async function syncOfflineScans() {
  const pending = await getPendingScans();
  const results = await Promise.allSettled(
    pending.map(async scan => {
      const response = await fetch('/scanner/api/scan/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': scan.csrf_token || '',
        },
        body: JSON.stringify(scan),
      });
      if (response.ok) await clearScan(scan.id);
      return response;
    })
  );
  // Notify clients of sync completion
  const clients = await self.clients.matchAll();
  clients.forEach(client => client.postMessage({
    type: 'SYNC_COMPLETE',
    synced: results.filter(r => r.status === 'fulfilled').length,
    total: pending.length,
  }));
}

// ─── Push Notifications ──────────────────────────────────────
self.addEventListener('push', event => {
  if (!event.data) return;
  const data = event.data.json();
  event.waitUntil(
    self.registration.showNotification(data.title || 'BilletiX', {
      body: data.body || '',
      icon: '/static/icons/icon-192.png',
      badge: '/static/icons/badge-72.png',
      data: { url: data.url || '/' },
      actions: data.actions || [],
    })
  );
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  const url = event.notification.data?.url || '/';
  event.waitUntil(clients.openWindow(url));
});

// ─── Offline Scanner Fallback HTML ──────────────────────────
function offlineScannerHTML() {
  return `<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BilletiX Scanner — Hors ligne</title>
<style>
body{font-family:system-ui,sans-serif;background:#000;color:#f0efec;min-height:100vh;display:flex;align-items:center;justify-content:center;text-align:center;padding:2rem;margin:0}
h1{font-size:1.5rem;margin-bottom:.75rem}
p{color:rgba(240,239,236,.5);margin-bottom:2rem;line-height:1.6}
.btn{background:#7c6aff;color:#fff;border:none;border-radius:999px;padding:.85rem 2rem;font-size:1rem;cursor:pointer}
.badge{background:rgba(255,167,38,.15);border:1px solid rgba(255,167,38,.3);color:#ffa726;border-radius:999px;padding:.3rem .8rem;font-size:.75rem;font-weight:700;display:inline-block;margin-bottom:1.5rem}
</style>
</head>
<body>
<div>
<div class="badge">⚠ Mode hors-ligne</div>
<h1>BilletiX Scanner</h1>
<p>Vous êtes actuellement hors ligne.<br>Les scans seront synchronisés automatiquement<br>au retour de la connexion internet.</p>
<button class="btn" onclick="location.reload()">Réessayer la connexion</button>
</div>
</body>
</html>`;
}
