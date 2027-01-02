// Service worker: app shell cached on install, data refreshed network-first (weekly updates), maps cached as viewed.
const VERSION = 'v202701021616';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/favicon.svg', './icons/wordmark-white.svg'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).then(() => langFiles(c))).then(() => self.skipWaiting()));
});
// the language in use (dictionary and rules) goes along into the new version, so that the app stays translated without network too
const langFiles = c => caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.open(k).then(o => o.keys())))).then(A => Promise.all([...new Set(A.flat().map(q => q.url).filter(u => /\/data\/i18n\/[a-z]{2}\.json$|\/lingua\.js\?/.test(u)))].map(u => c.add(u).catch(() => {})))).catch(() => {});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => ![VERSION, 'sw-meta', 'geo', 'maps'].includes(k)).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  // map images of the runs: the address carries the run (?r= or ?v=), so a picture already seen comes from the device
  if (url.hostname === 'raw.githubusercontent.com' && /\.(png|jpg|webp)$/.test(url.pathname) && /[?&][rv]=/.test(url.search) && !e.request.headers.has('range')) { e.respondWith(mapImg(e.request)); return; }
  if (url.origin !== location.origin) return;
  // the page itself is network-first, so a new version shows up at the first opening; on a line that does not answer it opens from the copy on the phone, and the new one is there next time
  if (/\/(index\.html)?$/.test(url.pathname)) { e.respondWith(soon(e, fetch(e.request, { cache: 'no-cache' }), './index.html', 2500, 336)); return; }
  // the words of the app: they change only with a new version
  if (/\/data\/i18n\/[a-z]{2}\.json$/.test(url.pathname)) { e.respondWith(soon(e, fetch(e.request), e.request, 1500, 336)); return; }
  if (/widget\.html$/.test(url.pathname)) return;   // the embeddable widget: always from the network
  // borders, towns and other files that hardly ever change: at once from the device, refreshed behind
  if (/\/data\/(geo\/.+|comuni|mondo|citta_eu|coast)\.json$|\/grid\/[a-z]+_region\.json$/.test(url.pathname)) {
    e.respondWith(caches.open('geo').then(c => c.match(e.request).then(hit => { const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()).catch(() => {}); return r; });
      if (hit) { e.waitUntil(net.catch(() => {})); return hit; } return net.catch(() => caches.match(e.request)); })));   // offline and never seen here: the copy of the old cache, if any
    return;
  }
  if (/\.json$/.test(url.pathname)) {
    e.respondWith(soon(e, fetch(e.request), e.request, 3000, 18)); return;
  }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => {
    if (r.ok) { const cp = r.clone(); caches.open(VERSION).then(c => c.put(e.request, cp)); } return r;
  })));
});

// the network, but not for ever: after ms the copy of the device is used, if it is not older than some hours; the download goes on behind it and renews the copy. Without network, any copy will do
let LATE = 0;      // the line did not answer a moment ago: the next files wait less
function soon(e, net, key, ms, hours) {
  if (Date.now() - LATE < 3e4) ms = 400;
  const copy = () => caches.match(key).then(h => h || (key === './index.html' ? caches.match('./') : h));
  const got = net.then(r => { if (r.ok) { const cp = r.clone(); e.waitUntil(caches.open(VERSION).then(c => c.put(key, cp)).catch(() => {})); } return r; }); e.waitUntil(got.catch(() => {}));
  return new Promise((ok, ko) => {
    const t = setTimeout(() => (LATE = Date.now()) && copy().then(h => { if (h && Date.now() - Date.parse(h.headers.get('date') || 0) < hours * 36e5) ok(h); }).catch(() => {}), ms);
    got.then(r => { clearTimeout(t); if (r.status >= 500) copy().then(h => ok(h || r), () => ok(r)); else ok(r); }, x => { clearTimeout(t); copy().then(h => h ? ok(h) : ko(x), ko); });
  });
}

// up to 3 hours old, at most 300 pictures; asked with CORS so that they do not count as opaque (heavy) entries
async function mapImg(q) {
  const c = await caches.open('maps'), hit = await c.match(q.url); if (hit && Date.now() - +hit.headers.get('x-t') < 108e5) return hit;
  try { const r = await fetch(q.url, { mode: 'cors', credentials: 'omit' }); if (!r.ok) return r; const b = await r.blob(), h = { 'Content-Type': r.headers.get('Content-Type') || 'image/png', 'x-t': String(Date.now()), 'Access-Control-Allow-Origin': '*' };
    await c.put(q.url, new Response(b, { headers: h })).catch(() => {}); if (Math.random() < 0.05) c.keys().then(k => k.slice(0, Math.max(0, k.length - 300)).forEach(x => c.delete(x))); return new Response(b, { headers: h }); }
  catch (e) { if (hit) return hit; throw e; }
}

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
self.addEventListener('notificationclick', e => { if (e.notification.tag !== 'update') return; e.notification.close(); e.waitUntil(clients.openWindow('./index.html#cambiato')); });

// ---- push alerts sent by the "Avvisi push" workflow (works with the app closed)
self.addEventListener('push', e => {
  let d = {}; try { d = e.data ? e.data.json() : {}; } catch (x) { d = { title: 'Foreclime', body: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.title || 'Foreclime', { body: d.body || '', icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', tag: d.tag || 'alert', renotify: !!d.walk, ...(d.walk ? { vibrate: [200, 100, 200] } : {}), data: { url: d.url || './' } })
    .then(() => d.walk && self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => cs.forEach(c => c.postMessage({ type: 'walk', k: d.walk })))));
});
self.addEventListener('notificationclick', e => {
  if (e.notification.tag === 'update') return;
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => { for (const c of cs) if ('focus' in c) return c.focus(); return self.clients.openWindow((e.notification.data && e.notification.data.url) || './'); }));
});
