import { useMutation } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Appareils abonnés aux notifications (EB-016). Chacun ne gère que les siens. */

const BASE = "/api/v1/me/appareils";

export async function fetchPushKey(): Promise<string> {
  return (await apiClient.get<{ public_key: string }>(`${BASE}/cle`)).data.public_key;
}

/** Faux si l'API ne connaissait pas cet appareil : nouveau, ou retiré parce qu'il avait expiré. */
export async function saveDevice(subscription: PushSubscriptionJSON): Promise<boolean> {
  const body = { endpoint: subscription.endpoint, keys: subscription.keys };
  return (await apiClient.put<{ already_known: boolean }>(BASE, body)).data.already_known;
}

export async function removeDevice(endpoint: string): Promise<void> {
  // Appelé avant la déconnexion : ne la retarde pas si l'API ne répond pas.
  await apiClient.post(`${BASE}/retrait`, { endpoint }, { timeout: 5000 });
}

export interface PushReport {
  sent: number;
  failed: number;
  removed: number;
}

/** Notification de test : admin seulement, 404 hors dev. */
export function useSendTestPush() {
  return useMutation({ mutationFn: async () => (await apiClient.post<PushReport>(`${BASE}/essai`)).data });
}
