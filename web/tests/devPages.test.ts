import { execFile } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { expect, test } from "vitest";

/** Vrais builds : les outils de dev (EB-019) et la démonstration (EB-013) ne partent jamais en production. */

const web = fileURLToPath(new URL("..", import.meta.url));
const run = promisify(execFile);
const MARKERS = ["Outils de dev", "/dev/outils", "/cron/run", "/dev/composants", "/essai"];

async function markersInBuild(env: Record<string, string>): Promise<string[]> {
  const outDir = mkdtempSync(join(tmpdir(), "eb-build-"));
  try {
    await run(process.execPath, ["node_modules/vite/bin/vite.js", "build", "--outDir", outDir, "--logLevel", "error"], {
      cwd: web,
      env: { ...process.env, NODE_ENV: "production", VERCEL_ENV: "", VITE_SHOW_DEV_PAGES: "", ...env },
    });
    const code = readdirSync(join(outDir, "assets"))
      .filter((name) => name.endsWith(".js"))
      .map((name) => readFileSync(join(outDir, "assets", name), "utf8"))
      .join("\n");
    expect(code).toContain("Espace Bureau");
    return MARKERS.filter((marker) => code.includes(marker));
  } finally {
    rmSync(outDir, { recursive: true, force: true });
  }
}

test("pages de dev : absentes en production, même avec la variable posée par erreur ; présentes en Preview", async () => {
  const [byDefault, production, preview] = await Promise.all([
    markersInBuild({}),
    markersInBuild({ VERCEL_ENV: "production", VITE_SHOW_DEV_PAGES: "true" }),
    markersInBuild({ VERCEL_ENV: "preview", VITE_SHOW_DEV_PAGES: "true" }),
  ]);
  expect(byDefault).toEqual([]);
  expect(production).toEqual([]);
  expect(preview).toEqual(MARKERS);
}, 60_000);
