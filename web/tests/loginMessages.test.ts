import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";

import { apiErrorCode } from "@/modules/socle/api";
import { DEFAULT_LOGIN_MESSAGE, loginErrorMessage } from "@/modules/socle/messages";

function apiError(status: number, data: unknown): AxiosError {
  const headers = new AxiosHeaders();
  return new AxiosError("erreur", "ERR", undefined, undefined, {
    status,
    statusText: "",
    headers,
    config: { headers },
    data,
  });
}

describe("messages de connexion", () => {
  it("affiche les refus décidés le 28/12", () => {
    expect(loginErrorMessage("adresse_non_manssuetude")).toBe("Utilise ton adresse Manssuétude.");
    expect(loginErrorMessage("acces_refuse")).toBe("Pas d'accès à l'Espace Bureau.");
    expect(loginErrorMessage("code_invalide")).toBe("Code incorrect.");
    expect(loginErrorMessage("code_expire")).toBe("Ce code a expiré. Demande un nouveau code.");
    expect(loginErrorMessage("trop_essais")).toBe("Trop d'essais. Réessaie dans 15 minutes.");
  });

  it("garde un message neutre pour une erreur inconnue", () => {
    expect(loginErrorMessage(null)).toBe(DEFAULT_LOGIN_MESSAGE);
    expect(loginErrorMessage("autre_code")).toBe(DEFAULT_LOGIN_MESSAGE);
  });

  it("lit le code d'erreur de l'API", () => {
    expect(apiErrorCode(apiError(403, { code: "acces_refuse", message: "Pas d'accès" }))).toBe("acces_refuse");
    expect(apiErrorCode(apiError(500, "texte"))).toBeNull();
    expect(apiErrorCode(new Error("réseau"))).toBeNull();
  });
});
