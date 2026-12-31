import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Invités (EB-035). Les écritures passent par ChangeModal. */

export interface GuestSummary {
  id: string;
  first_name: string;
  last_name: string;
  state: "pending" | "refused";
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

export const useGuests = () => useGuestsQuery<GuestSummary[]>("");
export const useGuest = (id: string) => useGuestsQuery<GuestDetail>(`/${id}`);
