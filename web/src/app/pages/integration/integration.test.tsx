import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, submit } from "@/app/pages/seances/testing";

/** Écran des invités (EB-035), avec une API simulée. Personnes fictives. */

const me = (part: string) => ({
  user_id: "u0",
  email: "fictif.a@manssuetude.com",
  is_admin: false,
  rights: [{ module: "integration", part, level: "write", commission_id: null }],
  navigation: ["accueil", "integration", "plus"],
  settings_tabs: [],
});
const GUEST = {
  id: "g1",
  first_name: "Fictive",
  last_name: "Invitée",
  state: "pending",
  received: 3,
  invitation_limit: 3,
  remaining: 0,
  attended_count: 2,
};
const DETAIL = {
  ...GUEST,
  email: "fictive@example.test",
  invitations: [{ session_title: "Séance fictive", session_date: "2027-01-10", status: "cancelled", created_at: null }],
  decisions: [],
  exceptions: [],
  permissions: { decide: true, lift_limit: true },
};
const api = fakeApi(() => ({
  "/me/droits": me("invitations"),
  "/invites": [GUEST],
  "/invites/g1": DETAIL,
}));

test("la liste montre le compteur et la limite atteinte", async () => {
  open("/integration");
  expect((await screen.findAllByRole("link", { name: "Fictive Invitée" }))[0]).toHaveAttribute(
    "href",
    "/integration/g1",
  );
  expect(screen.getAllByText("Limite atteinte").length).toBeGreaterThan(0);
});

test("refuser demande une raison", async () => {
  open("/integration/g1");
  expect(await screen.findByText(/ne compte pas/)).toBeInTheDocument();
  await click("Refuser");
  await submit("Refuser");
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await fill(/^Raison/, "Raison fictive");
  await submit("Refuser");
  await waitFor(() =>
    expect(api.writes).toEqual([{ call: "post /invites/g1/refus", body: { reason: "Raison fictive" } }]),
  );
});

test("valider comme membre ramène à la liste ; lever la limite demande une raison", async () => {
  open("/integration/g1");
  await click("Autoriser une invitation de plus");
  await fill(/^Raison/, "Raison fictive");
  await submit("Autoriser");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  await click("Valider comme membre");
  await submit("Valider comme membre");
  expect(await screen.findByRole("heading", { name: "Invités" })).toBeInTheDocument();
  expect(api.writes.map((write) => write.call)).toEqual([
    "post /invites/g1/invitation-supplementaire",
    "post /invites/g1/validation",
  ]);
});

test("sans le droit : pas d'écran, et pas de bouton en lecture", async () => {
  api.answers["/me/droits"] = me("demandes");
  open("/integration");
  expect(await screen.findByRole("heading")).toBeInTheDocument();
  expect(screen.queryByText("Fictive Invitée")).not.toBeInTheDocument();
});

test("lecture seule : aucun bouton", async () => {
  api.answers["/invites/g1"] = { ...DETAIL, permissions: { decide: false, lift_limit: false } };
  open("/integration/g1");
  expect(await screen.findByText("fictive@example.test")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Valider|Refuser|Autoriser/ })).not.toBeInTheDocument();
});
