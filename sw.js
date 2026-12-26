/* 해볼락 업무 포털 서비스워커 — 네트워크 우선(network-first), 오프라인일 때만 캐시 사용.
 * 같은 출처(same-origin) GET만 다룬다. 외부 링크는 건드리지 않는다.
 * apps.json을 고치면 네트워크 우선이라 다음 방문에 바로 반영된다. */
const CACHE = 'haebollag-work-v11';
const SHELL = ['/', '/index.html', '/apps.json', '/manifest.json?v=2', '/icon-192.png?v=2', '/icon-512.png?v=2', '/icon-maskable-512.png?v=2', '/apple-touch-icon.png?v=2', '/favicon-32.png?v=2', '/favicon-16.png?v=2', '/favicon.ico?v=2',
  '/assets/logo-work.webp',
  '/assets/paper-homepage.webp', '/assets/paper-approval.webp', '/assets/paper-stock.webp', '/assets/paper-monday-memo.webp',
  '/assets/paper-monday.webp', '/assets/paper-drive.webp', '/assets/paper-finance.webp', '/assets/paper-hr.webp',
  '/assets/clay-portal.webp', '/assets/clay-bus.webp', '/assets/clay-calendar.webp', '/assets/clay-apply.webp', '/assets/clay-issue.webp', '/assets/clay-pay.webp'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {}).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (req.method !== 'GET') return;
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req).then((hit) => hit || (req.mode === 'navigate' ? caches.match('/index.html') : undefined)))
  );
});
