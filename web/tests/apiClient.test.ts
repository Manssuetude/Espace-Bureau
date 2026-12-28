import { describe, expect, it } from "vitest";

import { resolveApiBaseURL } from "@/lib/apiClient";

describe("resolveApiBaseURL", () => {
  it("reste relatif, sur la même adresse, sans VITE_API_BASE_URL", () => {
    expect(resolveApiBaseURL(undefined)).toBe("");
    expect(resolveApiBaseURL("")).toBe("");
    expect(resolveApiBaseURL("  ")).toBe("");
  });

  it("prend l'adresse de l'API locale sans barre finale", () => {
    expect(resolveApiBaseURL("http://127.0.0.1:8000")).toBe("http://127.0.0.1:8000");
    expect(resolveApiBaseURL("http://127.0.0.1:8000/")).toBe("http://127.0.0.1:8000");
  });
});
