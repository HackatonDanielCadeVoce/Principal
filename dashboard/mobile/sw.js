/* NEXO Mobile PWA Service Worker — Cache Offline-First */
const CACHE_NAME = "nexo-pelotas-mobile-v1";
const APP_SHELL = [
  "/mobile/",
  "/mobile/index.html",
  "/mobile/mobile.css",
  "/mobile/mobile.js",
  "/mobile/manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // Network-first para /api/bootstrap (guarda último snapshot offline!)
  if (url.pathname === "/api/bootstrap") {
    event.respondWith(
      fetch(req)
        .then((resp) => {
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, clone));
          return resp;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // Cache-first para App Shell do /mobile/
  if (url.pathname.startsWith("/mobile/")) {
    event.respondWith(
      caches.match(req).then((cached) => cached || fetch(req).catch(() => cached))
    );
  }
});
