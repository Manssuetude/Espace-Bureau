import type { CommissionDetail, CommissionSummary, TeamMember } from "@/modules/seances/commissions";
import type { MyRights } from "@/modules/socle/api";

/** Personnes, droits et commissions fictifs des tests de l'écran Commissions. */

type Right = MyRights["rights"][number];
export const me = (is_admin: boolean, ...rights: Right[]): MyRights => ({
  user_id: "u0",
  email: "fictif.a@manssuetude.com",
  is_admin,
  rights,
  navigation: ["accueil", "plus"],
  settings_tabs: [],
});
export const right = (part: string, level: Right["level"], commission_id: string | null = null): Right => ({
  module: "seances",
  part,
  level,
  commission_id,
});
export const SECRETARY = me(false, right("commissions", "write"));

export const named = (user_id: string, last_name: string) => ({ user_id, first_name: "Fictif", last_name });
const member = (id: string, last_name: string, role: TeamMember["role"], left_at: string | null = null) => ({
  ...named(`u-${id}`, last_name),
  id,
  role,
  joined_at: "2026-12-01T10:00:00Z",
  left_at,
});
export const SUMMARY: CommissionSummary = {
  id: "c1",
  name: "Fictive",
  leader: { ...named("u-m1", "Responsable"), confirmed: true },
  vice: null,
  member_count: 2,
  pending_application_count: 1,
  is_archived: false,
};
export const NOTHING = { edit: false, manage_team: false, follow: false, actions: false, capabilities: false };
const EVERYTHING = { edit: true, manage_team: true, follow: true, actions: true, capabilities: true };
export const DETAIL: CommissionDetail = {
  ...SUMMARY,
  description: "Description fictive",
  applications_open: true,
  settings: { whatsapp_url: "https://chat.example.test/x", drive_url: null, google_group_email: null },
  leader_has_access: true,
  archived_at: null,
  archived_by_name: null,
  archive_reason: null,
  team: [member("m1", "Responsable", "leader"), member("m2", "Membre", "member")],
  former_members: [member("m3", "Ancien", "vice", "2026-12-20T10:00:00Z")],
  rejection_template: "Texte de refus fictif",
  permissions: EVERYTHING,
};
export const ARCHIVED: CommissionSummary = { ...SUMMARY, id: "c2", name: "Ancienne", is_archived: true };
