import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";
import { downloadFile } from "@/lib/download";

/** Séances (EB-025). Les écritures passent par ChangeModal. Dates et heures à l'heure de Paris. */

export type SessionStatus = "upcoming" | "ongoing" | "completed" | "cancelled";

export interface SessionSummary {
  id: string;
  title: string;
  theme: string | null;
  /** Code du paramètre « Types de séance ». À l'écran : `type_label`. */
  type: string;
  type_label: string;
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

export interface Registrant {
  user_id: string;
  first_name: string;
  last_name: string;
  registered_at: string | null;
  source: "app" | "on_site";
}

export interface SessionForm {
  default_places: number;
  locations: { id: string; name: string }[];
  /** Types proposés, le premier par défaut. */
  types: { value: string; label: string }[];
}

/** Salle (EB-030). `name` vide : ancienne salle connue par sa seule adresse. */
export interface Location {
  id: string;
  name: string | null;
  address: string;
  instructions: string | null;
  /** Plus proposée pour une nouvelle séance, toujours affichée sur les anciennes. */
  is_archived: boolean;
  /** Séances annulées comprises. */
  session_count: number;
  event_count: number;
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
export const useRegistrants = (id: string) =>
  useSeancesQuery<{ members: Registrant[]; guests: Registrant[] }>(`/seances/${id}/inscrits`);
export const downloadRegistrants = (id: string) =>
  downloadFile(`/api/v1/seances/${id}/inscrits/export`, "inscrits.xlsx");
export const useLocations = () => useSeancesQuery<Location[]>("/lieux");
