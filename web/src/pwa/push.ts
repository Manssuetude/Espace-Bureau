import { fetchPushKey, removeDevice, saveDevice } from "@/modules/socle/appareils";

/** Notifications sur cet appareil (EB-016) : le navigateur garde l'abonnement, l'API son adresse. */

export type PushState = "on" | "off" | "denied" | "install_ios" | "unavailable";

/** Personne qui a activé les notifications ici : un appareil partagé ne sert qu'à elle. */
const OWNER_KEY = "eb.notifications.personne";

function readOwner(): string | null {
  try {
    return localStorage.getItem(OWNER_KEY);
  } catch {
    return null;
  }
}

function writeOwner(userId: string | null): void {
  try {
    if (userId === null) localStorage.removeItem(OWNER_KEY);
    else localStorage.setItem(OWNER_KEY, userId);
  } catch {
    // Stockage refusé par le navigateur : `enablePush` le constate et n'active rien.
  }
}

/** iPhone et iPad. Un iPad récent se présente comme un Mac, mais avec un écran tactile. */
const isIos = () =>
  /iPhone|iPad|iPod/.test(navigator.userAgent) ||
  (navigator.userAgent.includes("Macintosh") && navigator.maxTouchPoints > 1);
const isInstalled = () =>
  window.matchMedia?.("(display-mode: standalone)").matches || ("standalone" in navigator && !!navigator.standalone);

async function getRegistration(): Promise<ServiceWorkerRegistration | undefined> {
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) return undefined;
  return navigator.serviceWorker.getRegistration();
}

export async function readPushState(userId: string): Promise<PushState> {
  if (isIos() && !isInstalled()) return "install_ios";
  const registration = await getRegistration();
  if (!registration) return "unavailable";
  if (Notification.permission === "denied") return "denied";
  const subscription = await registration.pushManager.getSubscription();
  return subscription && Notification.permission === "granted" && readOwner() === userId ? "on" : "off";
}

function toBytes(key: string): Uint8Array<ArrayBuffer> {
  const text = atob(key.replace(/-/g, "+").replace(/_/g, "/"));
  const bytes = new Uint8Array(text.length);
  for (let index = 0; index < text.length; index++) bytes[index] = text.charCodeAt(index);
  return bytes;
}

const sameKey = (current: ArrayBuffer | null | undefined, wanted: Uint8Array) => {
  const bytes = new Uint8Array(current ?? new ArrayBuffer(0));
  return bytes.length === wanted.length && bytes.every((byte, index) => byte === wanted[index]);
};

/** Abonne l'appareil et l'enregistre. Répond faux si l'API ne le connaissait pas encore. */
async function subscribeDevice(registration: ServiceWorkerRegistration): Promise<boolean> {
  const key = toBytes(await fetchPushKey());
  let subscription = await registration.pushManager.getSubscription();
  if (subscription && !sameKey(subscription.options.applicationServerKey, key)) {
    // Clé du serveur changée : l'ancien abonnement ne reçoit plus rien.
    await subscription.unsubscribe();
    subscription = null;
  }
  subscription ??= await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  return saveDevice(subscription.toJSON());
}

/** À appeler dans le clic : l'iPhone refuse de demander l'autorisation autrement. */
export async function enablePush(userId: string): Promise<void> {
  const permission = await Notification.requestPermission();
  if (permission !== "granted") return;
  const registration = await getRegistration();
  if (!registration) throw new Error("Service worker absent");
  writeOwner(userId);
  // Sans ce repère, l'appareil resterait abonné au nom de la personne après son départ.
  if (readOwner() !== userId) throw new Error("Stockage refusé par le navigateur");
  try {
    await subscribeDevice(registration);
  } catch (error) {
    writeOwner(null);
    throw error;
  }
}

/**
 * Désactivation et déconnexion. Si l'API confirme le retrait, le navigateur garde son abonnement,
 * qui ne reçoit plus rien et resservira : en recréer un aussitôt en donne parfois un déjà expiré
 * chez Google. Si l'API ne répond pas, il est annulé ici, et l'API le retire à l'envoi suivant.
 */
export async function disablePush(): Promise<void> {
  writeOwner(null);
  const registration = await getRegistration();
  const subscription = await registration?.pushManager.getSubscription();
  if (!subscription) return;
  try {
    await removeDevice(subscription.endpoint);
  } catch {
    await subscription.unsubscribe();
  }
}

/**
 * À l'ouverture de l'app : redonne à l'API l'abonnement, que le navigateur renouvelle parfois. Si
 * l'API l'avait retiré car expiré, en prend un neuf. Si une autre personne s'est connectée sur cet
 * appareil, l'abonnement de la précédente est annulé.
 */
export async function syncPush(userId: string): Promise<void> {
  const owner = readOwner();
  const registration = await getRegistration();
  if (!registration || owner === null) return;
  const { pushManager } = registration;
  if (owner !== userId) {
    writeOwner(null);
    await (await pushManager.getSubscription())?.unsubscribe();
  } else if (Notification.permission === "granted" && !(await subscribeDevice(registration))) {
    await (await pushManager.getSubscription())?.unsubscribe();
    await subscribeDevice(registration);
  }
}
