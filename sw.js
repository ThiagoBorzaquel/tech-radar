const CACHE_NAME = "tech-radar-v2"; // bump para invalidar shells de deploys anteriores
// ponytail: incremento manual por release; automatizar com hash do build se releases frequentes.
const BASE_PATH = self.location.pathname.startsWith("/tech-radar/") ? "/tech-radar" : "";
const APP_SHELL = [BASE_PATH + "/", BASE_PATH + "/manifest.webmanifest", BASE_PATH + "/assets/pwa-icon.svg"];
const DATA_CACHE_KEY = "/__tech-radar-last-good-data";

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys.filter(key => key.startsWith("tech-radar-") && key !== CACHE_NAME)
        .map(key => caches.delete(key))
    ))
  );
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) return;

  const isData = new URL(request.url).pathname === "/api/data" ||
    new URL(request.url).pathname.endsWith(".json");
  if (isData) {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response.ok && response.headers.get("content-type")?.includes("json")) {
          const copy = response.clone();
          const data = await copy.json();
          if (Array.isArray(data.quotes) && Array.isArray(data.news)) {
            await (await caches.open(CACHE_NAME)).put(DATA_CACHE_KEY, response.clone());
          }
        }
        return response;
      } catch (error) {
        const cached = await caches.match(DATA_CACHE_KEY);
        if (cached) return cached;
        throw error;
      }
    })());
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response.ok) await (await caches.open(CACHE_NAME)).put(request, response.clone());
        return response;
      } catch (error) {
        return await caches.match(request) || await caches.match(BASE_PATH + "/");
      }
    })());
  }
});
