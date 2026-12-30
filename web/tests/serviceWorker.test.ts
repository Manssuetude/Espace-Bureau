import { execFile } from "node:child_process";
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { runInNewContext } from "node:vm";
import { afterAll, beforeAll, expect, test } from "vitest";

/** Service worker produit par un vrai build (EB-016), exécuté dans un faux navigateur. */

const web = fileURLToPath(new URL("..", import.meta.url));
const ORIGIN = "https://eb.example.test";
let outDir: string;
let code: string;

beforeAll(async () => {
  outDir = mkdtempSync(join(tmpdir(), "eb-sw-"));
  await promisify(execFile)(
    process.execPath,
    ["node_modules/vite/bin/vite.js", "build", "--outDir", outDir, "--logLevel", "error"],
    { cwd: web, env: { ...process.env, NODE_ENV: "production", VITE_SHOW_DEV_PAGES: "" } },
  );
  code = readFileSync(join(outDir, "sw.js"), "utf8");
}, 60_000);
afterAll(() => rmSync(outDir, { recursive: true, force: true }));

type Listener = (event: Record<string, unknown>) => void;

function boot(source = code) {
  const listeners: Record<string, Listener> = {};
  const stores = new Map<string, Map<string, string>>();
  const state = { online: true, skipped: false, claimed: false };
  const windows: { url: string; messages: unknown[]; focused: boolean }[] = [];
  const opened: string[] = [];
  const shown: { title: string; options: Record<string, unknown> }[] = [];
  class FakeRequest {
    constructor(
      readonly url: string,
      readonly options: { cache?: string } = {},
    ) {}
  }
  const self = {
    location: { origin: ORIGIN },
    addEventListener: (name: string, listener: Listener) => (listeners[name] = listener),
    skipWaiting: async () => void (state.skipped = true),
    registration: {
      showNotification: async (title: string, options: Record<string, unknown>) => void shown.push({ title, options }),
    },
    clients: {
      claim: async () => void (state.claimed = true),
      matchAll: async () =>
        windows.map((window) => ({
          postMessage: (message: unknown) => window.messages.push(message),
          focus: async () => void (window.focused = true),
        })),
      openWindow: async (url: string) => void opened.push(url),
    },
  };
  const caches = {
    open: async (name: string) => {
      const store = stores.get(name) ?? new Map<string, string>();
      stores.set(name, store);
      return {
        addAll: async (requests: FakeRequest[]) => {
          for (const request of requests) {
            expect(request.options.cache).toBe("reload");
            store.set(request.url, `cache ${request.url}`);
          }
        },
      };
    },
    keys: async () => [...stores.keys()],
    delete: async (name: string) => stores.delete(name),
    match: async (path: string, { cacheName }: { cacheName: string }) => stores.get(cacheName)?.get(path),
  };
  const fetch = async (request: { url: string }) => {
    if (!state.online) throw new TypeError("hors ligne");
    return `réseau ${request.url}`;
  };
  runInNewContext(source, { self, caches, fetch, URL, Request: FakeRequest, Response: { error: () => "erreur" } });

  const dispatch = async (name: string, event: Record<string, unknown> = {}) => {
    let wait: unknown;
    listeners[name]({ ...event, waitUntil: (promise: unknown) => (wait = promise) });
    await wait;
  };
  /** undefined : le service worker laisse passer la requête sans y toucher. */
  const request = async (path: string, more: { method?: string; mode?: string } = {}) => {
    let answer: unknown;
    listeners.fetch({
      request: { url: new URL(path, ORIGIN).href, method: "GET", mode: "cors", ...more },
      respondWith: (value: unknown) => (answer = value),
    });
    return answer;
  };
  return { dispatch, request, state, stores, windows, opened, shown };
}

test("liste gardée : les fichiers de l'app, tous présents, et aucune adresse de l'API", () => {
  const list = JSON.parse(/^const PRECACHE = (.*);$/m.exec(code)?.[1] ?? "[]") as string[];
  const scripts = readdirSync(join(outDir, "assets")).filter((name) => /\.(js|css|woff2)$/.test(name));
  expect(scripts.length).toBeGreaterThan(1);
  expect(list).toEqual(expect.arrayContaining(["/", ...scripts.map((name) => `/assets/${name}`)]));
  for (const path of list.filter((item) => item !== "/")) expect(existsSync(join(outDir, path)), path).toBe(true);
  expect(list.some((path) => path.startsWith("/api"))).toBe(false);
});

test("l'API n'est jamais lue ni gardée par le service worker, même hors ligne", async () => {
  const worker = boot();
  await worker.dispatch("install");
  worker.state.online = false;
  for (const path of ["/api", "/api/v1/me/droits", "/api/v1/membres/recherche?q=x"]) {
    expect(await worker.request(path)).toBeUndefined();
    expect(await worker.request(path, { mode: "navigate" })).toBeUndefined();
  }
  expect(await worker.request("/connexion", { method: "POST" })).toBeUndefined();
  expect(await worker.request("https://autre.example.test/x.js")).toBeUndefined();
  const kept = [...worker.stores.values()].flatMap((store) => [...store.keys()]);
  expect(kept.some((path) => path.includes("/api"))).toBe(false);
});

test("page : réseau d'abord, copie gardée seulement hors ligne", async () => {
  const worker = boot();
  await worker.dispatch("install");
  expect(await worker.request("/roles", { mode: "navigate" })).toBe(`réseau ${ORIGIN}/roles`);
  worker.state.online = false;
  expect(await worker.request("/roles", { mode: "navigate" })).toBe("cache /");
  expect(await worker.request("/manifest.webmanifest")).toBe("cache /manifest.webmanifest");
  expect(await worker.request("/assets/inconnu.js")).toBeUndefined();
});

test("nouvelle version : active tout de suite, l'ancien cache disparaît", async () => {
  const worker = boot();
  worker.stores.set("eb-app-ancienne", new Map([["/", "vieille page"]]));
  worker.stores.set("autre-cache", new Map());
  await worker.dispatch("install");
  await worker.dispatch("activate");
  const version = /^const VERSION = "(\w{12})";$/m.exec(code)?.[1];
  expect([...worker.stores.keys()].sort()).toEqual(["autre-cache", `eb-app-${version}`]);
  expect([worker.state.skipped, worker.state.claimed]).toEqual([true, true]);
});

test("notification reçue : toujours montrée, même illisible, et jamais vers un autre site", async () => {
  const worker = boot();
  const push = (json: () => unknown) => worker.dispatch("push", { data: { json } });
  await push(() => ({ title: "Séance demain", body: "Voir l'app", url: "/seances?x=1", tag: "s" }));
  await push(() => ({ title: "Piège", url: "https://autre.example.test/x" }));
  await push(() => {
    throw new SyntaxError("illisible");
  });
  expect(worker.shown.map(({ title, options }) => [title, (options.data as { url: string }).url])).toEqual([
    ["Séance demain", "/seances?x=1"],
    ["Piège", "/"],
    ["Espace Bureau", "/"],
  ]);
});

test("notification touchée : ouvre l'app, ou change d'écran sans la recharger", async () => {
  const worker = boot();
  const click = () => worker.dispatch("notificationclick", { notification: { close() {}, data: { url: "/seances" } } });
  await click();
  expect(worker.opened).toEqual(["/seances"]);
  worker.windows.push({ url: "/", messages: [], focused: false });
  await click();
  expect(worker.opened).toHaveLength(1);
  expect(worker.windows[0]).toMatchObject({ messages: [{ type: "ouvrir", url: "/seances" }], focused: true });
});

test("manifeste : installable, icônes présentes à la bonne taille", () => {
  const manifest = JSON.parse(readFileSync(join(outDir, "manifest.webmanifest"), "utf8")) as {
    name: string;
    display: string;
    start_url: string;
    icons: { src: string; sizes: string; purpose: string }[];
  };
  expect(manifest).toMatchObject({ name: "Espace Bureau", display: "standalone", start_url: "/" });
  expect(manifest.icons.map((icon) => icon.purpose)).toEqual(["any", "any", "maskable"]);
  const page = readFileSync(join(outDir, "index.html"), "utf8");
  const linked = [
    ["/icons/apple-touch-icon.png", "180x180"],
    ["/icons/favicon-48.png", "48x48"],
  ];
  for (const [src] of linked) expect(page).toContain(src);
  for (const [src, sizes] of [...linked, ...manifest.icons.map((icon) => [icon.src, icon.sizes])]) {
    const png = readFileSync(join(outDir, src));
    expect(`${png.readUInt32BE(16)}x${png.readUInt32BE(20)}`, src).toBe(sizes);
  }
});
