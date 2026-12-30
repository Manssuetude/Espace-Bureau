import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import type { Plugin } from "vite";

const SOURCE = fileURLToPath(new URL("./src/pwa/sw.mjs", import.meta.url));
/** Fichiers de public/ gardés sur l'appareil. */
const PUBLIC_FILES = ["/manifest.webmanifest", "/icons/icon-192.png", "/icons/badge-96.png"];

/**
 * Produit /sw.js au build (EB-016) : la source src/pwa/sw.mjs, précédée de la liste des fichiers du
 * build et d'une version tirée de leur contenu. Tout changement de l'app change donc /sw.js, et le
 * navigateur installe la nouvelle version.
 */
export function serviceWorker(): Plugin {
  return {
    name: "service-worker",
    apply: "build",
    enforce: "post",
    generateBundle: {
      order: "post",
      handler(_options, bundle) {
        const source = readFileSync(SOURCE, "utf8");
        const hash = createHash("sha256").update(source);
        const files: string[] = [];
        for (const [name, file] of Object.entries(bundle).sort(([a], [b]) => a.localeCompare(b))) {
          hash.update(name).update(file.type === "chunk" ? file.code : file.source);
          // Le .ttf des icônes double le .woff2, que tous les navigateurs visés savent lire.
          if (/\.(js|css|woff2)$/.test(name)) files.push(`/${name}`);
        }
        for (const file of PUBLIC_FILES) {
          hash.update(readFileSync(fileURLToPath(new URL(`./public${file}`, import.meta.url))));
        }
        const constants = {
          VERSION: hash.digest("hex").slice(0, 12),
          PRECACHE: ["/", ...PUBLIC_FILES, ...files],
        };
        const header = Object.entries(constants).map(([name, value]) => `const ${name} = ${JSON.stringify(value)};\n`);
        this.emitFile({ type: "asset", fileName: "sw.js", source: header.join("") + source });
      },
    },
  };
}
