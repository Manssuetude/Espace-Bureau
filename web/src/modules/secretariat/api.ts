import { apiClient } from "@/lib/apiClient";

/** Recherche rapide d'un membre (EB-014) : seulement de quoi le reconnaître. */
export interface MemberSearchItem {
  id: string;
  first_name: string;
  last_name: string;
  avatar_url: string | null;
  commissions: string[];
}

export async function searchMembers(query: string, signal?: AbortSignal): Promise<{ items: MemberSearchItem[] }> {
  const response = await apiClient.get<{ items: MemberSearchItem[] }>("/api/v1/membres/recherche", {
    params: { q: query },
    signal,
  });
  return response.data;
}
