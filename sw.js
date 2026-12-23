// Service worker: app shell cached on install, data refreshed network-first (weekly updates), maps cached as viewed.
const VERSION = 'v202612230136';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/favicon.svg', './icons/wordmark-white.svg'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  // the page itself is network-first, so a new version shows up at the first opening (cache only when offline)
  if (/\/(index\.html)?$/.test(url.pathname)) {
    e.respondWith(fetch(e.request, { cache: 'no-cache' }).then(r => { const cp = r.clone(); caches.open(VERSION).then(c => c.put('./index.html', cp)); return r; })
      .catch(() => caches.match('./index.html').then(h => h || caches.match('./'))));
    return;
  }
  if (/widget\.html$/.test(url.pathname)) return;   // the embeddable widget: always from the network
  if (/\.json$/.test(url.pathname)) {
    e.respondWith(fetch(e.request).then(r => { const cp = r.clone(); caches.open(VERSION).then(c => c.put(e.request, cp)); return r; })
      .catch(() => caches.match(e.request)));
    return;
  }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => {
    const cp = r.clone(); caches.open(VERSION).then(c => c.put(e.request, cp)); return r;
  })));
});

// ---- notifications: weekly update and big scenario changes (Android periodic sync; also checked on message) ----
const META = 'sw-meta';
async function getMeta() { const c = await caches.open(META); const r = await c.match('meta'); return r ? r.json() : {}; }
async function setMeta(m) { const c = await caches.open(META); await c.put('meta', new Response(JSON.stringify(m))); }
async function checkUpdate() {
  const m = await getMeta(); if (!m.on) return;
  try {
    const d = await fetch('./data/data.json', { cache: 'no-store' }).then(r => r.json());
    if (d.updated && d.updated !== m.seen) {
      const pb = (d.probs && d.probs.B) || [], old = m.pb || [], big = pb.slice(0, 4).some((v, i) => old[i] != null && Math.abs(v - old[i]) >= 0.15);
      if (d.run === 'midweek' && !big) { m.seen = d.updated; m.pb = pb; await setMeta(m); return; }
      await self.registration.showNotification('Foreclime', { body: big ? `Novità dal fronte freddo: lo scenario è cambiato parecchio, ora al ${Math.round(pb[1] * 100)}% tra due settimane. Sciarpa a portata di mano?` : 'Fresche di giornata: sono arrivate le nuove tendenze della settimana. Ti va di dare un\'occhiata?', icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', tag: 'update' });
      m.seen = d.updated; m.pb = pb; await setMeta(m);
    }
  } catch (e) {}
}
self.addEventListener('periodicsync', e => { if (e.tag === 'sw-update') e.waitUntil(checkUpdate()); });
self.addEventListener('message', e => { if (e.data && e.data.type === 'notify') e.waitUntil(getMeta().then(m => setMeta(Object.assign(m, { on: e.data.on }, e.data.seen ? { seen: e.data.seen, pb: e.data.pb } : {})))); });
self.addEventListener('notificationclick', e => { e.notification.close(); e.waitUntil(clients.openWindow('./index.html#cambiato')); });

// ---- push alerts sent by the "Avvisi push" workflow (works with the app closed)
self.addEventListener('push', e => {
  let d = {}; try { d = e.data ? e.data.json() : {}; } catch (x) { d = { title: 'Foreclime', body: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.title || 'Foreclime', { body: d.body || '', icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', tag: d.tag || 'alert', data: { url: d.url || './' } }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => { for (const c of cs) if ('focus' in c) return c.focus(); return self.clients.openWindow((e.notification.data && e.notification.data.url) || './'); }));
});
