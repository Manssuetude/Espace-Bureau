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

export type MemberFilter = "tous" | "actifs" | "suspendus" | "administrateurs" | "responsables";

/** Critères de la liste (EB-020), communs à l'écran et à l'export. */
export interface MemberCriteria {
  q: string;
  filtre: MemberFilter;
  ordre: "asc" | "desc";
}

export interface MemberCommission {
  id: string;
  name: string;
  role: "leader" | "vice" | "member";
}

export interface Member {
  id: string;
  first_name: string;
  last_name: string;
  avatar_url: string | null;
  status: "active" | "suspended";
  member_since: string | null;
  is_admin: boolean;
  commissions: MemberCommission[];
}

export interface MembersPage {
  items: Member[];
  total: number;
  page: number;
  page_size: number;
}

const MEMBERS = "/api/v1/membres";

export async function fetchMembers(
  criteria: MemberCriteria & { page: number },
  signal?: AbortSignal,
): Promise<MembersPage> {
  return (await apiClient.get<MembersPage>(MEMBERS, { params: criteria, signal })).data;
}

/** Télécharge la liste filtrée entière. */
export async function downloadMembers(criteria: MemberCriteria): Promise<void> {
  const response = await apiClient.get<Blob>(`${MEMBERS}/export`, { params: criteria, responseType: "blob" });
  const header = String(response.headers["content-disposition"] ?? "");
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = /filename="([^"]+)"/.exec(header)?.[1] ?? "membres.xlsx";
  link.click();
  // Laisse au navigateur le temps de lire le fichier.
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
