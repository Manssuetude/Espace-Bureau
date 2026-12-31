import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";
import { useNameSearch } from "@/modules/secretariat/hooks";

/** Invités (EB-035, EB-038, EB-113), invitations (EB-037) et demandes des membres (EB-112). Les décisions passent par ChangeModal. */

export interface GuestSummary {
  id: string;
  first_name: string;
  last_name: string;
  /** En attente : pas encore venue. À décider : venue au moins une fois. */
  state: "waiting" | "to_decide" | "refused";
  /** Dernière séance où la personne est inscrite. */
  session_title: string | null;
  session_date: string | null;
  /** Invitations reçues, sans les annulées ni les déclinées. */
  received: number;
  /** 3, plus les levées exceptionnelles. */
  invitation_limit: number;
  remaining: number;
  attended_count: number;
}

export interface Invitation {
  session_title: string;
  session_date: string | null;
  status: "pending" | "used" | "expired" | "cancelled";
  created_at: string | null;
}

export interface GuestDetail extends GuestSummary {
  email: string;
  phone: string | null;
  invitations: Invitation[];
  decisions: {
    decision: "accepted" | "refused";
    reason: string | null;
    decided_by_name: string | null;
    decided_at: string;
  }[];
  exceptions: { reason: string; granted_by_name: string | null; created_at: string }[];
  permissions: { decide: boolean; lift_limit: boolean };
}

function useGuestsQuery<T>(path: string) {
  return useQuery({
    queryKey: ["invites", path],
    queryFn: async () => (await apiClient.get<T>(`/api/v1/invites${path}`)).data,
  });
}

export interface AcceptedGuest {
  id: string;
  first_name: string;
  last_name: string;
  decided_at: string;
  decided_by_name: string | null;
}

/** Lien envoyé et pas encore utilisé. */
export interface UnansweredInvitation {
  id: string;
  email: string;
  session_id: string;
  session_title: string;
  session_date: string | null;
  expires_at: string;
  is_expired: boolean;
  created_at: string | null;
  created_by_name: string | null;
}

export interface OpenSession {
  id: string;
  title: string;
  date: string | null;
  start_time: string | null;
  registered_count: number;
  max_participants: number | null;
}

export interface SentInvitation {
  id: string;
  /** `none` : adresse non autorisée hors production. */
  email_status: "sent" | "none" | "failed";
  remaining: number;
}

/** Recherche rapide (EB-113) : ni mail ni téléphone. */
export interface GuestSearchItem {
  id: string;
  first_name: string;
  last_name: string;
  session_title: string | null;
}

export const useGuests = () => useGuestsQuery<GuestSummary[]>("");
export const useGuest = (id: string) => useGuestsQuery<GuestDetail>(`/${id}`);
export const useAcceptedGuests = () => useGuestsQuery<AcceptedGuest[]>("/valides");

const INVITATIONS = "/api/v1/invitations";
const REQUESTS = "/api/v1/demandes-invitation";

function useInvitationsQuery<T>(path: string) {
  return useQuery({
    queryKey: ["invitations", path],
    queryFn: async () => (await apiClient.get<T>(`${INVITATIONS}${path}`)).data,
  });
}

export const useUnansweredInvitations = () => useInvitationsQuery<UnansweredInvitation[]>("");

/** Le droit de répondre aux demandes ne donne pas celui d'inviter : chacun a sa route. */
export const useOpenSessions = (forRequest: boolean) =>
  useQuery({
    queryKey: ["invitations", "seances", forRequest],
    queryFn: async () => (await apiClient.get<OpenSession[]>(`${forRequest ? REQUESTS : INVITATIONS}/seances`)).data,
  });

type InvitationTarget =
  { email: string; session_id: string } | { siteRequest: string; session_id: string } | { resend: string };

/** Nouvelle invitation, réponse à une demande du site, ou renvoi du même lien. La réponse dit si le mail est parti. */
export function useSendInvitation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (target: InvitationTarget) => {
      if ("resend" in target) {
        return (await apiClient.post<SentInvitation>(`${INVITATIONS}/${target.resend}/renvoi`, {})).data;
      }
      if ("siteRequest" in target) {
        const { siteRequest, session_id } = target;
        return (await apiClient.post<SentInvitation>(`${REQUESTS}/site/${siteRequest}/acceptation`, { session_id }))
          .data;
      }
      return (await apiClient.post<SentInvitation>(INVITATIONS, target)).data;
    },
    onSuccess: () => void queryClient.invalidateQueries(),
  });
}

/** Demande faite par un membre dans l'Espace Membre (EB-112), ou venue du formulaire du site (EB-044). */
export interface InvitationRequest {
  id: string;
  email: string;
  full_name: string;
  origin: "member" | "site";
  phone: string | null;
  participation_reason: string | null;
  reason: string | null;
  status: "pending" | "approved" | "rejected";
  /** Site : vide jusqu'à l'invitation. */
  session_title: string | null;
  session_date: string | null;
  is_session_open: boolean | null;
  requested_by_name: string | null;
  created_at: string | null;
  reviewed_at: string | null;
  reviewed_by_name: string | null;
  refusal_reason: string | null;
}

export const useInvitationRequests = () =>
  useQuery({
    queryKey: ["demandes-invitation"],
    queryFn: async () => (await apiClient.get<InvitationRequest[]>(REQUESTS)).data,
  });

/** Crée et envoie l'invitation. Un refus de l'API laisse la demande en attente. */
export function useAcceptRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => (await apiClient.post<SentInvitation>(`${REQUESTS}/${id}/acceptation`, {})).data,
    onSuccess: () => void queryClient.invalidateQueries(),
  });
}

const searchGuests = async (query: string, signal?: AbortSignal) =>
  (await apiClient.get<{ items: GuestSearchItem[] }>("/api/v1/invites/recherche", { params: { q: query }, signal }))
    .data;

export const useGuestSearch = (text: string, enabled: boolean) =>
  useNameSearch(["invites", "recherche"], searchGuests, enabled ? text : "");
