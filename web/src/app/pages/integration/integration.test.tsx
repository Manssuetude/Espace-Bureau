import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
  state: "to_decide",
  session_title: "Séance fictive",
  session_date: "2027-01-10",
  received: 3,
  invitation_limit: 3,
  remaining: 0,
  attended_count: 2,
};
const DETAIL = {
  ...GUEST,
  email: "fictive@example.test",
  phone: null,
  invitations: [{ session_title: "Séance fictive", session_date: "2027-01-10", status: "cancelled", created_at: null }],
  decisions: [],
  exceptions: [],
  permissions: { decide: true, lift_limit: true },
};
const LINK = {
  id: "i1",
  email: "sans.reponse@example.test",
  session_id: "s1",
  session_title: "Séance pleine",
  session_date: "2027-02-01",
  expires_at: "2027-01-20T10:00:00Z",
  is_expired: false,
  created_at: null,
  created_by_name: "Fictif A",
};
const api = fakeApi(() => ({
  "/me/droits": me("invitations"),
  "/invites": [GUEST],
  "/invites/g1": DETAIL,
  "/invites/valides": [
    { id: "m1", first_name: "Fictif", last_name: "Validé", decided_at: "2026-12-30T10:00:00Z", decided_by_name: null },
  ],
  "/invitations": [LINK, { ...LINK, id: "i2", email: "expiree@example.test", is_expired: true }],
  "/invitations/seances": [
    {
      id: "s1",
      title: "Séance pleine",
      date: "2027-02-01",
      start_time: "18:30",
      registered_count: 30,
      max_participants: 30,
    },
  ],
}));

test("la liste montre le compteur et la limite atteinte", async () => {
  open("/integration/a-valider");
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
  expect(await screen.findByRole("heading", { name: "Intégration" })).toBeInTheDocument();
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

test("chaque rubrique montre ses invités", async () => {
  api.answers["/invites"] = [
    GUEST,
    { ...GUEST, id: "g2", last_name: "Attendue", state: "waiting" },
    { ...GUEST, id: "g3", last_name: "Refusée", state: "refused" },
  ];
  open("/integration");
  expect((await screen.findAllByRole("link", { name: "Fictive Attendue" })).length).toBeGreaterThan(0);
  expect(screen.queryByRole("link", { name: "Fictive Refusée" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("link", { name: "Refusés" }));
  expect((await screen.findAllByRole("link", { name: "Fictive Refusée" })).length).toBeGreaterThan(0);
  expect(screen.queryByRole("link", { name: "Fictive Attendue" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("link", { name: "Validés" }));
  expect((await screen.findAllByText("Fictif Validé")).length).toBeGreaterThan(0);
  // Sans lecture des membres, pas de lien vers une page refusée.
  expect(screen.queryByRole("link", { name: "Fictif Validé" })).not.toBeInTheDocument();
});

test("inviter : adresse et séance obligatoires, mail non parti et dernière invitation signalés", async () => {
  api.reply = { id: "i9", email_status: "failed", remaining: 0 };
  open("/integration");
  await click("Inviter à une séance");
  await submit("Envoyer l'invitation");
  expect(dialog().getByText("Écris l'adresse de la personne.")).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await fill(/^Adresse mail/, "nouvelle@example.test");
  await userEvent.selectOptions(dialog().getByLabelText(/^Séance/), await dialog().findByText(/complète$/));
  await submit("Envoyer l'invitation");
  expect(await screen.findByText("Mail non envoyé")).toBeInTheDocument();
  expect(screen.getByText("Dernière invitation")).toBeInTheDocument();
  expect(api.writes).toEqual([
    { call: "post /invitations", body: { email: "nouvelle@example.test", session_id: "s1" } },
  ]);
});

test("un refus de l'API reste dans la fenêtre", async () => {
  open("/integration");
  await click("Inviter à une séance");
  await fill(/^Adresse mail/, "nouvelle@example.test");
  await userEvent.selectOptions(dialog().getByLabelText(/^Séance/), await dialog().findByText(/complète$/));
  api.refusal = { code: "limite_atteinte", message: "Limite atteinte fictive." };
  await submit("Envoyer l'invitation");
  expect(await dialog().findByText("Limite atteinte fictive.")).toBeInTheDocument();
});

test("renvoyer le mail, sauf pour un lien expiré", async () => {
  api.reply = { id: "i1", email_status: "sent", remaining: 2 };
  open("/integration");
  await userEvent.click((await screen.findAllByRole("button", { name: /^Renvoyer le mail à sans/ }))[0]);
  expect(await screen.findByText("Invitation envoyée à sans.reponse@example.test")).toBeInTheDocument();
  expect(api.writes[0].call).toBe("post /invitations/i1/renvoi");
  expect(screen.queryByRole("button", { name: /expiree/ })).not.toBeInTheDocument();
});

test("recherche rapide d'un invité, par le nom ou la séance", async () => {
  api.answers["/invites/recherche"] = {
    items: [{ id: "g1", first_name: "Fictive", last_name: "Invitée", session_title: "Séance fictive" }],
  };
  open("/");
  await userEvent.type(await screen.findByRole("searchbox", { name: "Rechercher un invité" }), "séance");
  expect(await screen.findByRole("link", { name: /Fictive Invitée.*Invité : Séance fictive/ })).toHaveAttribute(
    "href",
    "/integration/g1",
  );
  expect(api.reads).not.toContain("/membres/recherche");
});
