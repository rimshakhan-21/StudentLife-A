const CACHE_NAME = "studentlife-static-v1";
const STATIC_ASSETS = [
  "/static/css/style.css",
  "/static/js/script.js",
  "/static/images/app-icon-192.png",
  "/static/images/app-icon-512.png"
];
self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(STATIC_ASSETS)));
  self.skipWaiting();
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key)))
  ));
  self.clients.claim();
});
self.addEventListener("fetch", event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  // Never cache private pages, API responses, uploads, or student records.
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/uploads/")) return;
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(caches.match(req).then(cached => cached || fetch(req).then(response => {
      if (response.ok) {
        const copy = response.clone();
        caches.open(CACHE_NAME).then(cache => cache.put(req, copy));
      }
      return response;
    })));
  }
});
