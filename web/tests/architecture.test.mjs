import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";
import { test } from "vitest";

const SRC = new URL("../src/", import.meta.url).pathname;

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

const sources = files(SRC).filter((path) => /\.(ts|tsx)$/.test(path));

test("aucun any explicite dans src", () => {
  const offenders = sources.filter((path) => /:\s*any\b|<any>|as any\b/.test(readFileSync(path, "utf8")));
  assert.deepEqual(offenders, []);
});

test("le frontend n'importe jamais Supabase", () => {
  const offenders = sources.filter((path) => /@supabase\//.test(readFileSync(path, "utf8")));
  assert.deepEqual(offenders, []);
});

test("aucune clé secrète côté web (service_role, Stripe, Resend, Google)", () => {
  const pattern = /SERVICE_ROLE|STRIPE_SECRET|STRIPE_WEBHOOK_SECRET|RESEND_API_KEY|GOOGLE_SERVICE_ACCOUNT/;
  const offenders = sources.filter((path) => pattern.test(readFileSync(path, "utf8")));
  assert.deepEqual(offenders, []);
});

test("aucune couleur en dur hors des tokens", () => {
  const css = files(join(SRC, "styles")).filter((path) => path.endsWith(".css") && !path.endsWith("tokens.css"));
  const offenders = css.filter((path) => /#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/.test(readFileSync(path, "utf8")));
  assert.deepEqual(offenders, []);
});
