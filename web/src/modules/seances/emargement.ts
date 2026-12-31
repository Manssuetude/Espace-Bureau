import { apiClient } from "@/lib/apiClient";
import { useSeancesQuery } from "@/modules/seances/seances";
import { useNameSearch } from "@/modules/secretariat/hooks";

/** Présences d'une séance (EB-029). Les écritures passent par ChangeModal. */

export interface Person {
  user_id: string;
  first_name: string;
  last_name: string;
  is_guest: boolean;
}

export interface Attendee extends Person {
  source: "app" | "on_site" | null;
  /** Vide : pas encore présente. */
  method: "qr" | "manual" | "on_site" | null;
  recorded_at: string | null;
  recorded_by_name: string | null;
}

export const useAttendance = (sessionId: string) =>
  useSeancesQuery<{ can_record: boolean; people: Attendee[] }>(`/seances/${sessionId}/presences`);

/** Membres et invités actifs, pas encore inscrits. */
export const useUnregisteredSearch = (sessionId: string, text: string) =>
  useNameSearch(
    ["seances", sessionId, "sur-place"],
    async (q, signal) =>
      (
        await apiClient.get<{ items: Person[] }>(`/api/v1/seances/${sessionId}/presences/recherche`, {
          params: { q },
          signal,
        })
      ).data,
    text,
  );
