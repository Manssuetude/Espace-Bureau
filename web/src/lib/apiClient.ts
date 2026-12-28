import axios from "axios";

/**
 * Client HTTP vers l'API FastAPI de l'Espace Bureau.
 * Le frontend ne lit et n'écrit jamais directement dans Supabase : tout passe par ici.
 *
 * Les chemins commencent par /api (par exemple /api/v1/health).
 * - Sur Vercel, front et API sont deux services du même projet : les appels restent relatifs,
 *   sur la même adresse, et VITE_API_BASE_URL n'est pas définie.
 * - En local avec npm run dev, VITE_API_BASE_URL donne l'adresse d'uvicorn
 *   (http://127.0.0.1:8000), sans /api ni barre finale.
 */

export function resolveApiBaseURL(value: string | undefined): string {
  return (value ?? "").trim().replace(/\/+$/, "");
}

export const apiClient = axios.create({
  baseURL: resolveApiBaseURL(import.meta.env.VITE_API_BASE_URL as string | undefined),
  headers: { "Content-Type": "application/json" },
});

export function setAuthToken(token: string | null): void {
  if (token) {
    apiClient.defaults.headers.common.Authorization = `Bearer ${token}`;
  } else {
    delete apiClient.defaults.headers.common.Authorization;
  }
}
