import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import { startServiceWorker } from "@/pwa/serviceWorker";
import type { MyRights } from "@/modules/socle/api";

/** Notifications et nouvelle version (EB-016), avec un navigateur et une API simulés. Personnes fictives. */

const ME = "00000000-0000-4000-8000-00000000000a";
const OTHER = "00000000-0000-4000-8000-00000000000b";
const OWNER = "eb.notifications.personne";
const RIGHTS: MyRights = {
  user_id: ME,
  email: "fictif.a@manssuetude.com",
  is_admin: true,
  rights: [],
  navigation: ["accueil", "seances", "membres", "tresorerie", "plus"],
  settings_tabs: [],
};
const KEY = "AQID"; // octets 1, 2, 3

interface FakeSubscription {
  endpoint: string;
  options: { applicationServerKey: ArrayBuffer };
  toJSON: () => object;
  unsubscribe: () => Promise<boolean>;
}

const realAdapter = apiClient.defaults.adapter;
let calls: { method: string; path: string; body: unknown }[];
let refused: Set<string>;
/** Réponses successives de l'API : connaissait-elle déjà cet appareil ? Vrai ensuite. */
let known: boolean[];
let subscription: FakeSubscription | null;
let permission: NotificationPermission;
let answerPermission: NotificationPermission;
let storage: Map<string, string>;
let container: EventTarget & { controller: object | null; register: ReturnType<typeof vi.fn> };
let update: ReturnType<typeof vi.fn>;

function subscriptionWith(key: number[], endpoint = "https://fcm.googleapis.com/fcm/send/fictif"): FakeSubscription {
  return {
    endpoint,
    options: { applicationServerKey: new Uint8Array(key).buffer },
    toJSON: () => ({ endpoint, expirationTime: null, keys: { p256dh: "p", auth: "a" } }),
    unsubscribe: async () => {
      subscription = null;
      return true;
    },
  };
}

function installBrowser() {
  const registration = {
    update: (update = vi.fn(async () => undefined)),
    pushManager: {
      getSubscription: async () => subscription,
      subscribe: async ({ applicationServerKey }: { applicationServerKey: Uint8Array }) =>
        (subscription = subscriptionWith([...applicationServerKey])),
    },
  };
  container = Object.assign(new EventTarget(), {
    controller: {},
    register: vi.fn(async () => registration),
    getRegistration: async () => registration,
  });
  Object.defineProperty(navigator, "serviceWorker", { configurable: true, value: container });
  vi.stubGlobal("PushManager", class {});
  vi.stubGlobal("Notification", {
    get permission() {
      return permission;
    },
    requestPermission: vi.fn(async () => (permission = answerPermission)),
  });
}

beforeEach(() => {
  calls = [];
  refused = new Set();
  known = [];
  subscription = null;
  permission = "default";
  answerPermission = "granted";
  storage = new Map();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => void storage.set(key, value),
    removeItem: (key: string) => void storage.delete(key),
  });
  installBrowser();
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const path = (config.url ?? "").replace("/api/v1", "");
    if (config.method !== "get") {
      calls.push({ method: config.method ?? "", path, body: config.data ? JSON.parse(config.data as string) : null });
    }
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: {},
      config,
    });
    if (refused.has(path)) {
      const data = {
        code: "notifications_indisponibles",
        message: "Les notifications ne sont pas encore configurées.",
      };
      throw new AxiosError("refus", "ERR_BAD_RESPONSE", config, null, reply(503, data));
    }
    if (path === "/me/appareils") return reply(200, { already_known: known.shift() ?? true });
    const answers: Record<string, unknown> = {
      "/me/droits": RIGHTS,
      "/me/notifications": { items: [], unread_count: 0 },
      "/me/appareils/cle": { public_key: KEY },
      "/me/appareils/essai": { sent: 1, failed: 0, removed: 2 },
      "/mails/essai": { result: "ecarte" },
    };
    return reply(200, answers[path] ?? "");
  };
});

afterEach(() => {
  onlineManager.setOnline(true);
  apiClient.defaults.adapter = realAdapter;
  Reflect.deleteProperty(navigator, "serviceWorker");
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function open(path = "/") {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Router />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function openBell() {
  await userEvent.click(await screen.findByRole("button", { name: "Notifications" }));
  return within(screen.getByRole("region", { name: "Notifications" }));
}

test("rien n'est demandé à l'ouverture ; un clic active, un autre désactive", async () => {
  open();
  const bell = await openBell();
  expect(Notification.requestPermission).not.toHaveBeenCalled();
  await userEvent.click(await bell.findByRole("button", { name: "Activer les notifications" }));
  expect(await bell.findByText("Notifications activées sur cet appareil.")).toBeInTheDocument();
  expect(calls).toEqual([
    {
      method: "put",
      path: "/me/appareils",
      body: { endpoint: "https://fcm.googleapis.com/fcm/send/fictif", keys: { p256dh: "p", auth: "a" } },
    },
  ]);
  expect(new Uint8Array(subscription!.options.applicationServerKey)).toEqual(new Uint8Array([1, 2, 3]));
  await userEvent.click(bell.getByRole("button", { name: "Désactiver" }));
  expect(await bell.findByRole("button", { name: "Activer les notifications" })).toBeInTheDocument();
  expect(calls[1]).toMatchObject({ method: "post", path: "/me/appareils/retrait" });
  // Gardé par le navigateur pour resservir : en recréer un aussitôt en donne parfois un déjà expiré.
  const kept = subscription;
  expect(kept).not.toBeNull();
  await userEvent.click(bell.getByRole("button", { name: "Activer les notifications" }));
  expect(await bell.findByText("Notifications activées sur cet appareil.")).toBeInTheDocument();
  expect(subscription).toBe(kept);
});

test("retrait refusé par l'API : l'abonnement est annulé dans le navigateur", async () => {
  subscription = subscriptionWith([1, 2, 3]);
  permission = "granted";
  storage.set(OWNER, ME);
  refused.add("/me/appareils/retrait");
  open();
  const bell = await openBell();
  await userEvent.click(await bell.findByRole("button", { name: "Désactiver" }));
  await waitFor(() => expect(subscription).toBeNull());
  expect(storage.size).toBe(0);
});

test("appareil retiré par l'API car expiré : un abonnement neuf est pris à l'ouverture", async () => {
  const expired = (subscription = subscriptionWith([1, 2, 3], "https://fcm.googleapis.com/fcm/send/expire"));
  permission = "granted";
  storage.set(OWNER, ME);
  known = [false, false];
  open();
  await waitFor(() => expect(calls).toHaveLength(2));
  expect(subscription).not.toBe(expired);
  expect(calls[1].body).toMatchObject({ endpoint: "https://fcm.googleapis.com/fcm/send/fictif" });
});

test("autorisation refusée : aucun abonnement, et la marche à suivre", async () => {
  answerPermission = "denied";
  open();
  const bell = await openBell();
  await userEvent.click(await bell.findByRole("button", { name: "Activer les notifications" }));
  expect(await bell.findByText(/^Notifications bloquées/)).toBeInTheDocument();
  expect(bell.queryByRole("button")).not.toBeInTheDocument();
  expect(calls).toEqual([]);
});

test("API sans clé : le message s'affiche et rien n'est activé", async () => {
  refused.add("/me/appareils/cle");
  open();
  const bell = await openBell();
  await userEvent.click(await bell.findByRole("button", { name: "Activer les notifications" }));
  expect(await bell.findByRole("alert")).toHaveTextContent("Les notifications ne sont pas encore configurées.");
  expect(subscription).toBeNull();
});

test("iPhone hors de l'écran d'accueil : explique l'installation", async () => {
  vi.spyOn(navigator, "userAgent", "get").mockReturnValue("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)");
  open();
  const bell = await openBell();
  expect(await bell.findByText(/Sur l'écran d'accueil/)).toBeInTheDocument();
  expect(bell.queryByRole("button")).not.toBeInTheDocument();
});

test("navigateur sans notifications : le dit", async () => {
  Reflect.deleteProperty(navigator, "serviceWorker");
  open();
  const bell = await openBell();
  expect(await bell.findByText("Ce navigateur ne reçoit pas les notifications.")).toBeInTheDocument();
});

test("se déconnecter retire l'appareil avant de fermer la session", async () => {
  subscription = subscriptionWith([1, 2, 3]);
  permission = "granted";
  storage.set(OWNER, ME);
  open();
  const header = within(await screen.findByRole("banner"));
  await waitFor(() => expect(calls).toHaveLength(1));
  await userEvent.click(header.getByRole("button", { name: "Se déconnecter" }));
  await waitFor(() => expect(calls.map((call) => call.path)).toContain("/deconnexion"));
  expect(calls.map((call) => call.path)).toEqual(["/me/appareils", "/me/appareils/retrait", "/deconnexion"]);
  expect(storage.size).toBe(0);
});

test("autre personne sur le même appareil : l'abonnement précédent est annulé", async () => {
  subscription = subscriptionWith([1, 2, 3]);
  permission = "granted";
  storage.set(OWNER, OTHER);
  open();
  await waitFor(() => expect(subscription).toBeNull());
  expect(storage.size).toBe(0);
  expect(calls.some((call) => call.method === "put")).toBe(false);
});

test("clé du serveur changée : l'appareil se réabonne à l'ouverture", async () => {
  subscription = subscriptionWith([9, 9, 9], "https://fcm.googleapis.com/fcm/send/ancien");
  permission = "granted";
  storage.set(OWNER, ME);
  open();
  await waitFor(() => expect(calls).toHaveLength(1));
  expect(new Uint8Array(subscription!.options.applicationServerKey)).toEqual(new Uint8Array([1, 2, 3]));
});

test("notification touchée : l'app ouverte change d'écran", async () => {
  open();
  await screen.findByRole("banner");
  act(() => {
    container.dispatchEvent(new MessageEvent("message", { data: { type: "ouvrir", url: "/projets" } }));
  });
  expect(await screen.findByRole("heading", { name: "Projets" })).toBeInTheDocument();
});

test("outils de dev : envoi de test et son résultat", async () => {
  open("/dev/outils");
  await userEvent.click(await screen.findByRole("button", { name: "M'envoyer une notification" }));
  expect(await screen.findByText("Envoi réussi")).toBeInTheDocument();
  expect(screen.getByText(/Appareils prévenus : 1\. En échec : 0\. Expirés et retirés : 2\./)).toBeInTheDocument();
});

test("outils de dev : mail de test et son résultat", async () => {
  open("/dev/outils");
  await userEvent.click(await screen.findByRole("button", { name: "M'envoyer un mail" }));
  expect(await screen.findByText("Mail écarté")).toBeInTheDocument();
});

test("hors ligne à l'ouverture : le dit, et reprend seul au retour du réseau", async () => {
  onlineManager.setOnline(false);
  open();
  expect(await screen.findByText("Tu es hors ligne")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Réessayer" })).toBeInTheDocument();
  act(() => onlineManager.setOnline(true));
  expect(await screen.findByRole("navigation", { name: "Menu principal" })).toBeInTheDocument();
});

test("connexion perdue pendant l'utilisation : bandeau, puis plus rien au retour", async () => {
  open();
  await screen.findByRole("banner");
  const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
  act(() => void window.dispatchEvent(new Event("offline")));
  expect(screen.getByRole("alert")).toHaveTextContent("Tu es hors ligne");
  online.mockReturnValue(true);
  act(() => void window.dispatchEvent(new Event("online")));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("nouvelle version : rien à la première installation, puis proposée sans recharger", async () => {
  container.controller = null;
  startServiceWorker();
  open();
  await screen.findByRole("banner");
  act(() => void container.dispatchEvent(new Event("controllerchange")));
  expect(screen.queryByText("Nouvelle version disponible")).not.toBeInTheDocument();

  // Retour au premier plan après plus d'une minute : l'app cherche une nouvelle version.
  vi.spyOn(Date, "now").mockReturnValue(Date.now() + 120_000);
  document.dispatchEvent(new Event("visibilitychange"));
  expect(update).toHaveBeenCalledTimes(1);

  act(() => void container.dispatchEvent(new Event("controllerchange")));
  expect(screen.getByText("Nouvelle version disponible")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Recharger" })).toBeInTheDocument();
});
