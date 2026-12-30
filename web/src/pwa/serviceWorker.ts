import { useSyncExternalStore } from "react";

/** Inscription du service worker et nouvelle version (EB-016). Seulement dans un build : sans lui en dev. */

const CHECK_INTERVAL_MS = 60_000;

let updateReady = false;
const listeners = new Set<() => void>();
const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => void listeners.delete(listener);
};

export function startServiceWorker(): void {
  if (!("serviceWorker" in navigator)) return;
  const container = navigator.serviceWorker;
  // Première installation : la page est déjà la dernière version, rien à proposer.
  let controlled = container.controller !== null;
  container.addEventListener("controllerchange", () => {
    if (controlled) {
      updateReady = true;
      listeners.forEach((listener) => listener());
    }
    controlled = true;
  });
  container
    // updateViaCache none : /sw.js est toujours relu sur le réseau.
    .register("/sw.js", { updateViaCache: "none" })
    .then((registration) => {
      let checkedAt = Date.now();
      document.addEventListener("visibilitychange", () => {
        if (document.visibilityState !== "visible" || Date.now() - checkedAt < CHECK_INTERVAL_MS) return;
        checkedAt = Date.now();
        // Hors ligne : la vérification échoue, la suivante réussira.
        registration.update().catch(() => undefined);
      });
    })
    .catch(() => console.warn("Service worker non installé : l'app marche sans mode hors ligne ni notifications."));
}

export const useUpdateReady = () => useSyncExternalStore(subscribe, () => updateReady);

const subscribeOnline = (listener: () => void) => {
  window.addEventListener("online", listener);
  window.addEventListener("offline", listener);
  return () => {
    window.removeEventListener("online", listener);
    window.removeEventListener("offline", listener);
  };
};
export const useOnline = () => useSyncExternalStore(subscribeOnline, () => navigator.onLine);
