import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { test } from "vitest";

test("thème clair seulement jusqu'à la refonte (EB-014)", () => {
  const css = readFileSync(new URL("../src/styles/tokens.css", import.meta.url), "utf8");
  assert.match(css, /color-scheme: light;/);
  assert.doesNotMatch(css, /data-theme|prefers-color-scheme/);
});
