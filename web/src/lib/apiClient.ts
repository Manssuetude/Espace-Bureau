import axios from "axios";

/**
 * Client HTTP vers l'API FastAPI de l'Espace Bureau.
 * Le frontend ne lit et n'écrit jamais directement dans Supabase : tout passe par ici.
 */

const baseURL = import.meta.env.VITE_API_BASE_URL as string | undefined;
if (!baseURL) {
  throw new Error("VITE_API_BASE_URL est obligatoire");
}

export const apiClient = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
});

export function setAuthToken(token: string | null): void {
  if (token) {
    apiClient.defaults.headers.common.Authorization = `Bearer ${token}`;
  } else {
    delete apiClient.defaults.headers.common.Authorization;
  }
}
