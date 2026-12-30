/*
 * Service worker de l'Espace Bureau (EB-016, décision 0018). VERSION et PRECACHE sont ajoutées au
 * build par serviceWorkerPlugin.ts.
 *
 * Gardé sur l'appareil : seulement les fichiers de l'app listés dans PRECACHE. Jamais une réponse de
 * /api, donc aucune donnée personnelle. Rien d'autre n'est ajouté au cache pendant l'utilisation.
 */
const CACHE_PREFIX = "eb-app-";
const CACHE = CACHE_PREFIX + VERSION;

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      // reload : jamais une copie périmée du cache du navigateur.
      .then((cache) => cache.addAll(PRECACHE.map((path) => new Request(path, { cache: "reload" }))))
      // Remplace l'ancienne version sans attendre la fermeture de l'app. La page propose alors de
      // recharger, elle ne le fait jamais seule.
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(
          names.filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE).map((name) => caches.delete(name)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  // Sans respondWith, le navigateur fait la requête comme s'il n'y avait pas de service worker.
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return;
  if (request.mode === "navigate") {
    // Réseau d'abord : en ligne, une page rechargée est toujours la dernière version.
    event.respondWith(
      fetch(request).catch(async () => (await caches.match("/", { cacheName: CACHE })) ?? Response.error()),
    );
    return;
  }
  if (PRECACHE.includes(url.pathname)) {
    event.respondWith(caches.match(url.pathname, { cacheName: CACHE }).then((cached) => cached ?? fetch(request)));
  }
});

/** Page de l'EB seulement : jamais une adresse d'un autre site. */
function pageOf(value) {
  if (typeof value !== "string") return "/";
  try {
    const url = new URL(value, self.location.origin);
    return url.origin === self.location.origin ? url.pathname + url.search : "/";
  } catch {
    return "/";
  }
}

self.addEventListener("push", (event) => {
  let message = {};
  try {
    message = event.data?.json() ?? {};
  } catch {
    // Contenu illisible : une notification est montrée quand même, l'iPhone l'exige à chaque envoi.
  }
  event.waitUntil(
    self.registration.showNotification(message.title || "Espace Bureau", {
      body: message.body || "",
      icon: "/icons/icon-192.png",
      badge: "/icons/badge-96.png",
      lang: "fr",
      tag: message.tag,
      data: { url: pageOf(message.url) },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = pageOf(event.notification.data?.url);
  event.waitUntil(
    self.clients.matchAll({ type: "window" }).then(async (windows) => {
      const [open] = windows;
      if (!open) return self.clients.openWindow(url);
      // App déjà ouverte : elle change d'écran sans se recharger.
      open.postMessage({ type: "ouvrir", url });
      return open.focus();
    }),
  );
});
