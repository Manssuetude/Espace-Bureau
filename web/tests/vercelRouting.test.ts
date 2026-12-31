import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

/**
 * Routage du vercel.json de la racine (décision 0013) : la racine choisit le service (/api vers
 * l'API, le reste vers le front), puis le service web applique son propre repli SPA. Vercel sert
 * d'abord les fichiers réels : le repli ne joue que pour une adresse sans fichier.
 */

type RootRewrite = { source: string; destination: { service: string; path?: string } };
type ServiceRewrite = { source: string; destination: string };

const config = JSON.parse(readFileSync(fileURLToPath(new URL("../../vercel.json", import.meta.url)), "utf8")) as {
  git: { deploymentEnabled: Record<string, boolean> };
  services: { web: { rewrites: ServiceRewrite[] } };
  rewrites: RootRewrite[];
};

// Même traduction que Vercel : « /(...) » devient « ^(?:/(...))$ ».
function match<Rule extends { source: string }>(rules: Rule[], path: string): Rule | undefined {
  return rules.find((rule) => new RegExp(`^(?:${rule.source})$`).test(path));
}

describe("vercel.json, déploiements", () => {
  it("ne déploie tout seul que main : la dev passe par le Deploy Hook", () => {
    expect(config.git.deploymentEnabled).toEqual({ "**": false, develop: false, main: true });
  });
});

describe("vercel.json, rewrites de la racine", () => {
  it("envoie /api à l'API et tout le reste au front, sans choisir de fichier", () => {
    expect(match(config.rewrites, "/api/health")?.destination).toEqual({ service: "api" });
    expect(match(config.rewrites, "/api/v1/cron/tick")?.destination).toEqual({ service: "api" });
    for (const path of ["/", "/connexion", "/assets/index-abc123.js"]) {
      expect(match(config.rewrites, path)?.destination).toEqual({ service: "web" });
    }
  });
});

describe("vercel.json, repli SPA du service web", () => {
  it("renvoie les adresses sans extension vers index.html", () => {
    for (const path of ["/connexion", "/dev/composants", "/membres/12", "/une.version/page"]) {
      expect(match(config.services.web.rewrites, path)?.destination).toBe("/index.html");
    }
  });

  it("ne touche pas aux fichiers : un fichier absent reste un vrai 404", () => {
    for (const path of [
      "/assets/inexistant.js",
      "/logo.png",
      "/favicon.ico",
      "/sw.js",
      "/manifest.webmanifest",
      "/icons/icon-192.png",
    ]) {
      expect(match(config.services.web.rewrites, path)).toBeUndefined();
    }
  });
});

describe("vercel.json, réglages interdits avec services", () => {
  it("ne contient aucun ignoreCommand (refusé à la racine avec services, sans effet dans un service)", () => {
    const raw = readFileSync(fileURLToPath(new URL("../../vercel.json", import.meta.url)), "utf8");
    expect(raw).not.toContain("ignoreCommand");
  });
});
