import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Séances (EB-025). Les écritures passent par ChangeModal. Dates et heures à l'heure de Paris. */

export type SessionType = "workshop" | "conference" | "group" | "individual";
export type SessionStatus = "upcoming" | "ongoing" | "completed" | "cancelled";

export interface SessionSummary {
  id: string;
  title: string;
  theme: string | null;
  type: SessionType;
  /** AAAA-MM-JJ. Vide pour une ancienne séance sans date. */
  date: string | null;
  /** HH:MM:SS */
  start_time: string | null;
  end_time: string | null;
  is_online: boolean;
  location_id: string | null;
  location_name: string | null;
  max_participants: number;
  status: SessionStatus;
  registered_count: number;
}

export interface SessionDetail extends SessionSummary {
  description: string | null;
  location_address: string | null;
  location_instructions: string | null;
  member_count: number;
  guest_count: number;
  cancellation: {
    /** Vides pour une séance annulée depuis l'ancien admin de l'Espace Membre. */
    cancelled_at: string | null;
    cancelled_by_name: string | null;
    reason: string | null;
    /** Personnes inscrites dont le mail n'est pas parti. */
    not_mailed: string[];
  } | null;
  permissions: { edit: boolean };
}

export interface SessionForm {
  default_places: number;
  locations: { id: string; name: string }[];
  themes: string[];
}

export function useSeancesQuery<T>(path: string) {
  return useQuery({
    queryKey: ["seances", path],
    queryFn: async () => (await apiClient.get<T>(`/api/v1${path}`)).data,
  });
}

export const useSessions = () => useSeancesQuery<SessionSummary[]>("/seances");
export const useSession = (id: string) => useSeancesQuery<SessionDetail>(`/seances/${id}`);
export const useSessionForm = () => useSeancesQuery<SessionForm>("/seances/formulaire");
