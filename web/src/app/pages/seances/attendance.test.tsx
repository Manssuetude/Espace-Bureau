import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, rightsOn, submit } from "@/app/pages/seances/testing";

/** Présences d'une séance (EB-029), avec une API simulée. Personnes fictives. */

const SESSION = {
  id: "s1",
  title: "Séance fictive",
  theme: null,
  type: "group",
  date: "2027-01-10",
  start_time: "18:30:00",
  end_time: "20:30:00",
  is_online: false,
  location_id: null,
  location_name: null,
  max_participants: 30,
  status: "completed",
  registered_count: 3,
  description: null,
  location_address: null,
  location_instructions: null,
  member_count: 2,
  guest_count: 1,
  cancellation: null,
  permissions: { edit: false },
};
const person = (id: string, last_name: string, more = {}) => ({
  user_id: id,
  first_name: "Fictif",
  last_name,
  is_guest: false,
  source: "app",
  method: null,
  recorded_at: null,
  recorded_by_name: null,
  ...more,
});
const PEOPLE = [
  person("u1", "Alpha"),
  person("u2", "Beta", { is_guest: true }),
  person("u3", "Gamma", { method: "qr", recorded_at: "2027-01-10T18:00:00Z" }),
];
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["seances", "write"]),
  "/seances/s1": SESSION,
  "/seances/s1/presences": { can_record: true, people: PEOPLE },
  "/seances/s1/presences/recherche": {
    items: [{ user_id: "u9", first_name: "Fictive", last_name: "Delta", is_guest: true }],
  },
}));
const URL = "/seances/s1?onglet=presences";

test("cocher plusieurs personnes d'un coup, avec une raison", async () => {
  open(URL);
  expect(await screen.findByRole("button", { name: "Noter présents (0)" })).toBeDisabled();
  expect(within(screen.getByRole("list", { name: "Présents" })).getByText("QR code")).toBeInTheDocument();
  await click("Tout cocher");
  await click("Noter présents (2)");
  await submit("Enregistrer");
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await fill(/^Raison/, "Oubli fictif");
  await submit("Enregistrer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      { call: "post /seances/s1/presences", body: { user_ids: ["u1", "u2"], reason: "Oubli fictif" } },
    ]),
  );
});

test("ajouter une personne venue sans inscription", async () => {
  open(URL);
  await click("Ajouter une personne sur place");
  await submit("Ajouter");
  expect(dialog().getByText("Choisis une personne.")).toBeInTheDocument();
  await fill(/^Personne/, "delta");
  await userEvent.click(await dialog().findByRole("button", { name: "Fictive Delta (invité)" }));
  await submit("Ajouter");
  await waitFor(() =>
    expect(api.writes).toEqual([
      { call: "post /seances/s1/presences/sur-place", body: { user_id: "u9", reason: "Venue sans inscription" } },
    ]),
  );
});

test("retirer une présence, scan compris, avec une raison", async () => {
  const checked = person("u4", "Delta", { method: "manual", recorded_at: "2027-01-10T19:00:00Z" });
  api.answers["/seances/s1/presences"] = { can_record: true, people: [...PEOPLE, checked] };
  open(URL);
  expect(await screen.findByRole("button", { name: "Retirer la présence de Fictif Delta" })).toBeInTheDocument();
  // Gamma a scanné le QR code.
  await click("Retirer la présence de Fictif Gamma");
  await submit("Retirer");
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await fill(/^Raison/, "Erreur fictive");
  await submit("Retirer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      { call: "post /seances/s1/presences/retrait", body: { user_id: "u3", reason: "Erreur fictive" } },
    ]),
  );
});

test("lecture seule : la liste, sans case ni bouton", async () => {
  const checked = person("u4", "Delta", { method: "manual" });
  api.answers["/seances/s1/presences"] = { can_record: false, people: [...PEOPLE, checked] };
  open(URL);
  expect(await screen.findByText("Fictif Alpha")).toBeInTheDocument();
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Noter|Ajouter|Retirer/ })).not.toBeInTheDocument();
});
