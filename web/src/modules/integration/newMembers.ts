import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Suivi des nouveaux membres (EB-042). Les étapes sont calculées, jamais cochées à la main. */
export interface NewMember {
  id: string;
  first_name: string;
  last_name: string;
  member_since: string;
  first_login: boolean;
  profile: boolean;
  /** Champs du profil à remplir, jamais leur contenu. */
  missing_fields: ("telephone" | "date_naissance" | "contact_urgence" | "photo" | "bio")[];
  first_session: boolean;
  commission: boolean;
  last_progress_on: string;
  is_stalled: boolean;
}

export interface NewMembers {
  months: number;
  alert_days: number;
  items: NewMember[];
}

export function useNewMembers() {
  return useQuery({
    queryKey: ["nouveaux-membres"],
    queryFn: async () => (await apiClient.get<NewMembers>("/api/v1/nouveaux-membres")).data,
  });
}
