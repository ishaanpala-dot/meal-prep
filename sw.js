const CACHE_NAME = "mealprep-v10";
const ASSETS = ["./", "index.html", "prices.json", "refresh-status.json", "manifest.json", "icon-180.png", "icon-192.png", "icon-512.png"];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key))))
  );
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  const isAppDocument = event.request.mode === "navigate" || url.pathname.endsWith("/index.html") || url.pathname.endsWith("/meal-prep/");
  const isLiveData = url.pathname.endsWith("/prices.json") || url.pathname.endsWith("/refresh-status.json");

  if (isAppDocument || isLiveData) {
    event.respondWith(
      fetch(event.request, { cache: "no-store" }).then(response => {
        if (response.ok && event.request.method === "GET") {
          const copy = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, copy));
        }
        return response;
      }).catch(() => caches.match(event.request).then(cached => cached || caches.match(isAppDocument ? "index.html" : event.request.url)))
    );
    return;
  }

  event.respondWith(caches.match(event.request).then(cached => cached || fetch(event.request)));
});
