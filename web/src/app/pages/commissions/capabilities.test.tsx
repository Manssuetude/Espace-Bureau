import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, submit } from "@/app/pages/seances/testing";

/** Onglet Capacités (EB-034), avec une API simulée. Données fictives. */

const COMMISSION = {
  id: "c1",
  name: "Fictive",
  leader: null,
  vice: null,
  member_count: 0,
  pending_application_count: 0,
  is_archived: false,
  description: null,
  applications_open: true,
  settings: null,
  leader_has_access: false,
  archived_at: null,
  archived_by_name: null,
  archive_reason: null,
  team: [],
  former_members: [],
  rejection_template: null,
  permissions: { edit: true, manage_team: true, follow: true, actions: true, capabilities: true },
};
const capability = (code: string, label: string, is_active: boolean) => ({
  capability: code,
  label,
  is_active,
  granted_at: is_active ? "2026-12-30T10:00:00Z" : null,
  granted_by_name: is_active ? "Fictif Admin" : null,
});
const api = fakeApi(() => ({
  "/me/droits": {
    user_id: "u0",
    email: "fictif.a@manssuetude.com",
    is_admin: true,
    rights: [],
    navigation: ["accueil", "plus"],
    settings_tabs: [],
  },
  "/commissions/c1": COMMISSION,
  "/commissions/c1/capacites": [
    capability("manage_session_plan", "Activités", false),
    capability("manage_awards", "Gestion des Awards", true),
  ],
}));
const URL = "/commissions/c1?onglet=capacites";

test("donner une capacité demande une raison", async () => {
  open(URL);
  await click("Donner Activités");
  await submit("Donner");
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await fill(/^Raison/, "Raison fictive");
  await submit("Donner");
  await waitFor(() =>
    expect(api.writes).toEqual([
      { call: "post /commissions/c1/capacites/manage_session_plan", body: { reason: "Raison fictive" } },
    ]),
  );
});

test("retirer une capacité, et montrer un refus de l'API", async () => {
  open(URL);
  api.refusal = { code: "capacite_non_donnee", message: "Cette commission n'a pas cette capacité." };
  await click("Retirer Gestion des Awards");
  await fill(/^Raison/, "Raison fictive");
  await submit("Retirer");
  expect(await dialog().findByText("Cette commission n'a pas cette capacité.")).toBeInTheDocument();
  expect(api.writes[0].call).toBe("post /commissions/c1/capacites/manage_awards/retrait");
});

test("commission archivée : lecture seule", async () => {
  api.answers["/commissions/c1"] = { ...COMMISSION, is_archived: true };
  open(URL);
  expect(await screen.findByText("Gestion des Awards")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^(Donner|Retirer)/ })).not.toBeInTheDocument();
});
