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

/** Coordonnées : seul le membre les modifie, dans l'Espace Membre. */
export interface MemberContact {
  email: string;
  personal_email: string | null;
  phone: string | null;
  address: string | null;
  postal_code: string | null;
  city: string | null;
}

export interface FormerCommission {
  id: string;
  commission_id: string;
  name: string;
  role: MemberCommission["role"];
  joined_at: string;
  left_at: string;
}

export interface Suspension {
  id: string;
  starts_on: string;
  reason: string;
  suspended_by: string;
  created_at: string;
  ended_at: string | null;
  end_reason: string | null;
  ended_by: string | null;
}

export interface MemberDetail extends Member {
  former_commissions: FormerCommission[];
  /** Vide pour qui n'a pas à contacter les membres. */
  contact: MemberContact | null;
  /** Vide pour qui ne peut pas changer le statut. */
  suspensions: Suspension[] | null;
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

export async function fetchMember(id: string): Promise<MemberDetail> {
  return (await apiClient.get<MemberDetail>(`${MEMBERS}/${id}`)).data;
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
