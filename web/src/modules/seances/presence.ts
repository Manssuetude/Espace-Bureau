import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** QR de présence (EB-028). Le code change tout seul : l'écran le relit au rythme donné par l'API. */

export interface QrWindow {
  opened_at: string;
  closes_at: string;
  remaining_seconds: number;
  /** Page de scan de l'Espace Membre, avec le code du moment. */
  url: string;
  refresh_in_seconds: number;
}

export interface PresenceQr {
  duration_minutes: number;
  window: QrWindow | null;
}

export function usePresenceQr(sessionId: string) {
  return useQuery({
    queryKey: ["seances", `/seances/${sessionId}/qr`],
    queryFn: async () => (await apiClient.get<PresenceQr>(`/api/v1/seances/${sessionId}/qr`)).data,
    refetchInterval: (query) => (query.state.data?.window ? query.state.data.window.refresh_in_seconds * 1000 : false),
    // Projeté sur un second écran, l'onglet n'est pas toujours au premier plan.
    refetchIntervalInBackground: true,
    staleTime: 0,
    gcTime: 0,
  });
}
