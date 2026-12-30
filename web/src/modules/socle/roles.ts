import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";
import { MY_RIGHTS_KEY } from "@/modules/socle/hooks";

/** Rôles et droits (EB-009). Toutes ces routes sont réservées à l'admin, côté API. */

export type Level = "none" | "read" | "write";

export interface CatalogPart {
  module: string;
  part: string;
  label: string;
  kind: "part" | "special";
  commission_scope: boolean;
  admin_only: boolean;
}

export interface Commission {
  id: string;
  name: string;
}

export interface Catalog {
  parts: CatalogPart[];
  commissions: Commission[];
}

export interface RoleSummary {
  id: string;
  code: string;
  name: string;
  description: string | null;
  public_title: string | null;
  is_admin: boolean;
  scope: "global" | "commission";
  archived_at: string | null;
  archive_reason: string | null;
  holder_count: number;
}

export interface RoleRight {
  module: string;
  part: string;
  level: Level;
}

export interface RoleDetail extends RoleSummary {
  rights: RoleRight[];
  holders: {
    assignment_id: string;
    user_id: string;
    first_name: string;
    last_name: string;
    commission_name: string | null;
    starts_on: string;
    ends_on: string | null;
  }[];
}

export interface PersonSummary {
  user_id: string;
  first_name: string;
  last_name: string;
  workspace_email: string | null;
  is_admin: boolean;
  has_access: boolean;
  refusal: string | null;
  roles: string[];
  one_off_count: number;
}

export interface People {
  items: PersonSummary[];
  mismatches: {
    problem: "attribution_sans_leader" | "leader_sans_attribution";
    commission_name: string;
    user_id: string;
    first_name: string;
    last_name: string;
  }[];
}

export interface Assignment {
  id: string;
  role_id: string;
  role_name: string;
  role_is_admin: boolean;
  commission_name: string | null;
  starts_on: string;
  ends_on: string | null;
  reason: string | null;
  assigned_by_name: string;
  created_at: string;
  ended_at: string | null;
  ended_by_name: string | null;
  end_reason: string | null;
  state: "a_venir" | "en_cours" | "termine";
}

export interface OneOffRight {
  id: string;
  module: string;
  part: string;
  label: string;
  level: "read" | "write";
  commission_name: string | null;
  reason: string;
  granted_by_name: string;
  starts_at: string;
  expires_at: string | null;
  revoked_at: string | null;
  revoked_by_name: string | null;
  revoke_reason: string | null;
  state: "en_cours" | "termine";
}

export interface PersonDetail {
  user_id: string;
  first_name: string;
  last_name: string;
  is_active_member: boolean;
  workspace_email: string | null;
  is_admin: boolean;
  has_access: boolean;
  refusal: string | null;
  assignments: Assignment[];
  one_off_rights: OneOffRight[];
  effective_rights: { module: string; part: string; level: Level; commission_name: string | null }[];
  led_commissions: Commission[];
}

const BASE = "/api/v1";
const ROLES_KEY = "roles-et-droits";

function useRolesQuery<T>(path: string, enabled = true) {
  return useQuery({
    queryKey: [ROLES_KEY, path],
    queryFn: async () => (await apiClient.get<T>(`${BASE}${path}`)).data,
    enabled,
  });
}

export const useCatalog = () => useRolesQuery<Catalog>("/droits/catalogue");
export const useRoles = (enabled = true) => useRolesQuery<RoleSummary[]>("/roles", enabled);
export const useRole = (id: string) => useRolesQuery<RoleDetail>(`/roles/${id}`);
export const usePeople = () => useRolesQuery<People>("/acces");
export const usePerson = (id: string) => useRolesQuery<PersonDetail>(`/acces/${id}`);

export interface Change {
  method: "post" | "put" | "patch";
  /** Sans le préfixe /api/v1. */
  path: string;
  body: Record<string, unknown> & { reason: string };
}

/** Une écriture, puis relecture des écrans de rôles et de ses propres droits. */
export function useRolesChange() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ method, path, body }: Change) =>
      (await apiClient.request<{ id: string } | "">({ method, url: `${BASE}${path}`, data: body })).data,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: [ROLES_KEY] });
      void queryClient.invalidateQueries({ queryKey: MY_RIGHTS_KEY });
    },
  });
}
