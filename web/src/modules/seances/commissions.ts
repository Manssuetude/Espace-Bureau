import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Commissions (EB-010). Les écritures passent par ChangeModal, avec leur raison. */

export interface CommissionPerson {
  user_id: string;
  first_name: string;
  last_name: string;
}

export interface CommissionLeader extends CommissionPerson {
  /** Faux : repris de l'Espace Membre, à confirmer pour lui ouvrir l'Espace Bureau. */
  has_role: boolean;
  /** Faux : ne peut pas ouvrir l'Espace Bureau, par exemple sans adresse reliée. */
  has_access: boolean;
}

export const MAX_LEADERS = 2;

export interface CommissionSummary {
  id: string;
  name: string;
  /** Deux au plus. */
  leaders: CommissionLeader[];
  vice: CommissionPerson | null;
  member_count: number;
  pending_application_count: number;
  is_archived: boolean;
}

export type TeamRole = "leader" | "vice" | "member";

export interface TeamMember extends CommissionPerson {
  id: string;
  role: TeamRole;
  joined_at: string;
  left_at: string | null;
}

export interface CommissionDetail extends CommissionSummary {
  description: string | null;
  applications_open: boolean;
  /** Vide pour une personne qui ne gère ni les commissions ni celle-ci. */
  settings: { whatsapp_url: string | null; drive_url: string | null; google_group_email: string | null } | null;
  archived_at: string | null;
  archived_by_name: string | null;
  archive_reason: string | null;
  team: TeamMember[];
  former_members: TeamMember[];
  /** Texte proposé pour un refus. Vide pour qui ne traite pas les candidatures. */
  rejection_template: string | null;
  permissions: { edit: boolean; manage_team: boolean; follow: boolean; actions: boolean; capabilities: boolean };
}

export interface CommissionApplication extends CommissionPerson {
  id: string;
  reason: string;
  status: string;
  created_at: string;
  reviewed_at: string | null;
  reviewed_by_name: string | null;
  rejection_reason: string | null;
}

export interface CommissionAction {
  id: string;
  title: string;
  owner_name: string | null;
  due_on: string | null;
  status: "todo" | "in_progress" | "in_validation" | "done";
}

export interface CommissionObjective {
  id: string;
  year: number;
  title: string;
  status: "open" | "reached" | "missed" | "dropped";
  review: string | null;
}

export interface ShowcaseMedia {
  title: string;
  url: string;
}

export interface CommissionShowcase {
  /** La présentation, déjà affichée par l'Espace Membre. */
  description: string | null;
  activities: string | null;
  media: ShowcaseMedia[];
}

export interface CommissionCapability {
  capability: string;
  label: string;
  is_active: boolean;
  granted_at: string | null;
  granted_by_name: string | null;
}

function useCommissionsQuery<T>(path: string) {
  return useQuery({
    queryKey: ["commissions", path],
    queryFn: async () => (await apiClient.get<T>(`/api/v1/commissions${path}`)).data,
  });
}

export const useCommissions = () => useCommissionsQuery<CommissionSummary[]>("");
export const useCommission = (id: string) => useCommissionsQuery<CommissionDetail>(`/${id}`);
export const useCommissionApplications = (id: string) =>
  useCommissionsQuery<CommissionApplication[]>(`/${id}/candidatures`);
export const useCommissionActions = (id: string) => useCommissionsQuery<CommissionAction[]>(`/${id}/actions`);
export const useCommissionObjectives = (id: string) => useCommissionsQuery<CommissionObjective[]>(`/${id}/objectifs`);
export const useCommissionShowcase = (id: string) => useCommissionsQuery<CommissionShowcase>(`/${id}/vitrine`);
export const useCommissionCapabilities = (id: string) =>
  useCommissionsQuery<CommissionCapability[]>(`/${id}/capacites`);
