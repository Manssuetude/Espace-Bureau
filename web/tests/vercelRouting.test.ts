import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

/**
 * Routage du vercel.json de la racine (décision 0013) : /api vers l'API, les adresses du front
 * sans extension vers index.html (repli SPA), les fichiers réels servis tels quels.
 */

type Rewrite = { source: string; destination: { service: string; path?: string } };

const config = JSON.parse(readFileSync(fileURLToPath(new URL("../../vercel.json", import.meta.url)), "utf8")) as {
  rewrites: Rewrite[];
};

// Même traduction que Vercel : « /(...) » devient « ^(?:/(...))$ ».
function route(path: string): Rewrite["destination"] | undefined {
  return config.rewrites.find((rule) => new RegExp(`^(?:${rule.source})$`).test(path))?.destination;
}

describe("vercel.json, rewrites de la racine", () => {
  it("envoie /api à l'API", () => {
    expect(route("/api/health")).toEqual({ service: "api" });
    expect(route("/api/v1/cron/tick")).toEqual({ service: "api" });
  });

  it("renvoie les adresses du front vers index.html", () => {
    for (const path of ["/", "/une/adresse/inconnue", "/membres/12"]) {
      expect(route(path)).toEqual({ service: "web", path: "/index.html" });
    }
  });

  it("sert les fichiers réels tels quels", () => {
    for (const path of ["/assets/index-abc123.js", "/assets/index-abc123.css", "/favicon.ico"]) {
      expect(route(path)).toEqual({ service: "web" });
    }
  });
});

describe("vercel.json, réglages interdits avec services", () => {
  it("ne contient aucun ignoreCommand (refusé à la racine avec services, sans effet dans un service)", () => {
    const raw = readFileSync(fileURLToPath(new URL("../../vercel.json", import.meta.url)), "utf8");
    expect(raw).not.toContain("ignoreCommand");
  });
});

describe("vercel.json, service web", () => {
  it("n'a pas de réécriture propre : le repli SPA est fait par la racine", () => {
    const raw = JSON.parse(readFileSync(fileURLToPath(new URL("../../vercel.json", import.meta.url)), "utf8")) as {
      services: { web: { rewrites?: unknown } };
    };
    expect(raw.services.web.rewrites).toBeUndefined();
  });
});
