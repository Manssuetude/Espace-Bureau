import type { MyRights } from "@/modules/socle/api";
import type { Catalog, PersonDetail, RoleDetail, RoleSummary } from "@/modules/socle/roles";

/** Personnes, rôles et droits fictifs des tests de l'écran Rôles. */

export const ME = "00000000-0000-4000-8000-00000000000a";
export const PERSON = "00000000-0000-4000-8000-00000000000b";
export const ADMIN: MyRights = {
  user_id: ME,
  email: "fictif.a@manssuetude.com",
  is_admin: true,
  rights: [],
  navigation: ["accueil", "seances", "membres", "tresorerie", "plus"],
  settings_tabs: ["general", "seances"],
};
// `socle.roles` ne suffit pas : l'écran est réservé au rôle admin.
export const NOT_ADMIN: MyRights = {
  ...ADMIN,
  is_admin: false,
  rights: [{ module: "socle", part: "roles", level: "write", commission_id: null }],
};

const summary = (id: string, name: string, more: Partial<RoleSummary> = {}): RoleSummary => ({
  id,
  code: id,
  name,
  description: null,
  public_title: null,
  is_admin: false,
  scope: "global",
  archived_at: null,
  archive_reason: null,
  holder_count: 0,
  ...more,
});
export const ROLE: RoleDetail = {
  ...summary("r1", "Test projets"),
  rights: [{ module: "projets", part: "actions", level: "read" }],
  holders: [],
};
export const ADMIN_ROLE = summary("r0", "Admin", { is_admin: true, holder_count: 1 });
export const OLD_ROLE = summary("r2", "Ancien rôle", {
  archived_at: "2026-12-29T10:00:00Z",
  archive_reason: "Plus utilisé",
});

const part = (module: string, name: string, label: string, more: Partial<Catalog["parts"][number]> = {}) => ({
  module,
  part: name,
  label,
  kind: "part" as const,
  commission_scope: false,
  admin_only: false,
  ...more,
});
export const CATALOG: Catalog = {
  parts: [
    part("projets", "actions", "Actions", { commission_scope: true }),
    part("projets", "projets", "Projets"),
    part("seances", "noter_seances", "Noter les séances", { kind: "special" }),
    part("socle", "roles", "Comptes, rôles et droits ponctuels", { admin_only: true }),
  ],
  commissions: [{ id: "c1", name: "Commission fictive" }],
};

export const NOBODY: PersonDetail = {
  user_id: PERSON,
  first_name: "Fictive",
  last_name: "Éloïse",
  is_active_member: true,
  workspace_email: "fictif.b@manssuetude.com",
  is_admin: false,
  has_access: false,
  refusal: "aucun_role",
  assignments: [],
  one_off_rights: [],
  effective_rights: [],
  led_commissions: [],
};
export const ASSIGNMENT: PersonDetail["assignments"][number] = {
  id: "a1",
  role_id: "r1",
  role_name: "Test projets",
  role_is_admin: false,
  commission_name: null,
  starts_on: "2026-12-30",
  ends_on: null,
  reason: "Prise de fonction",
  assigned_by_name: "Fictif Admin",
  created_at: "2026-12-30T09:00:00Z",
  ended_at: null,
  ended_by_name: null,
  end_reason: null,
  state: "en_cours",
};
