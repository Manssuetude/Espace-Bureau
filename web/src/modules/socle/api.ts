import { isAxiosError } from "axios";

import { apiClient } from "@/lib/apiClient";

/** Appels de connexion et de session (EB-006). Le cookie eb_session est géré par le navigateur. */

export interface CodeRequestResponse {
  message: string;
  expires_in: number;
}

export interface LoginResponse {
  email: string;
}

export interface MyRights {
  user_id: string;
  email: string;
  is_admin: boolean;
  rights: { module: string; part: string; level: "none" | "read" | "write"; commission_id: string | null }[];
  navigation: ("accueil" | "seances" | "membres" | "tresorerie" | "plus")[];
}

export async function requestLoginCode(email: string): Promise<CodeRequestResponse> {
  const response = await apiClient.post<CodeRequestResponse>("/api/v1/connexion/code", { email });
  return response.data;
}

export async function loginWithCode(email: string, code: string): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>("/api/v1/connexion", { email, code });
  return response.data;
}

export async function logout(): Promise<void> {
  await apiClient.post("/api/v1/deconnexion");
}

export async function fetchMyRights(): Promise<MyRights> {
  const response = await apiClient.get<MyRights>("/api/v1/me/droits");
  return response.data;
}

/** Code d'erreur stable de l'API (`{ code, message }`), ou null (réseau, réponse inattendue). */
export function apiErrorCode(error: unknown): string | null {
  if (!isAxiosError(error)) {
    return null;
  }
  const data: unknown = error.response?.data;
  if (typeof data === "object" && data !== null && "code" in data && typeof data.code === "string") {
    return data.code;
  }
  return null;
}
