// 沂恩對比圖管理器：離線快取。網路正常時永遠先抓新檔，沒網路才用快取，所以更新不會被舊檔卡住。
const V = 'en-compare-v7.0';
const FILES = ['./', './index.html', './studio.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './vendor/heic-decoder.html', './vendor/vector-worker.js'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => Promise.all(FILES.map(f => c.add(f).catch(() => null)))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith(fetch(req).then(res => {
    if (res && res.ok) { const copy = res.clone(); caches.open(V).then(c => c.put(req, copy)).catch(() => {}); }
    return res;
  }).catch(() => caches.match(req).then(m => m || (req.mode === 'navigate' ? caches.match('./index.html') : Response.error()))));
});
