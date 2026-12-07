const shell = [
  "./", "./app.css", "./app.js",
  "./manifest.webmanifest", "./icon.svg"
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open("expenses-web-v1").then(cache => cache.addAll(shell)));
});

self.addEventListener("fetch", event => {
  if (new URL(event.request.url).pathname.endsWith("/api/dashboard")) return;
  event.respondWith(
    caches.match(event.request).then(cached => cached || fetch(event.request))
  );
});
