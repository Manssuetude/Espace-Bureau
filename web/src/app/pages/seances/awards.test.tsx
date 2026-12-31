import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { toParisInput } from "@/app/pages/seances/awardLabels";
import { click, dialog, fakeApi, fill, open, rightsOn, submit } from "@/app/pages/seances/testing";

/** Écrans des Awards (EB-036), avec une API simulée. Données fictives. */

const CATEGORY = {
  id: "a1",
  name: "Prix fictif",
  description: "Pour rire",
  icon: "🏅",
  target_type: "member",
  status: "curation",
  reveal_at: null,
  nomination_count: 4,
  nominator_count: 3,
  finalist_count: 0,
  voter_count: 0,
};
const AWARDS = {
  edition_year: 2027,
  phase: "selection",
  teasing_start_at: null,
  nomination_start_at: "2027-07-01T18:00:00Z",
  nomination_end_at: "2027-07-10T18:00:00Z",
  vote_start_at: null,
  vote_end_at: null,
  ceremony_session_id: null,
  sessions: [{ id: "s1", title: "Séance fictive", date: "2027-08-01" }],
  nominator_count: 3,
  voter_count: 0,
  active_member_count: 10,
  categories: [CATEGORY],
  can_manage: true,
};
const NOMINEES = ["Un", "Deux", "Trois", "Quatre"].map((name, index) => ({
  user_id: `u${index + 1}`,
  name: `Fictif ${name}`,
  count: 4 - index,
  is_finalist: false,
}));
const CEREMONY = [
  {
    ...CATEGORY,
    finalists: [
      { id: "k1", name: "Fictif Un", votes: 3 },
      { id: "k2", name: "Fictif Deux", votes: 3 },
    ],
    tied_ids: ["k1", "k2"],
    winner_ids: [],
  },
  {
    ...CATEGORY,
    id: "a2",
    name: "Autre prix",
    finalists: [{ id: "k3", name: "Fictif Trois", votes: 2 }],
    tied_ids: [],
    winner_ids: ["k3"],
  },
];
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["awards", "write"]),
  "/awards": AWARDS,
  "/awards/prix/a1": { ...CATEGORY, nominees: NOMINEES, finalists: [], can_manage: true },
  "/awards/ceremonie": CEREMONY,
}));

test("les dates se règlent à l'heure de Paris", async () => {
  expect(toParisInput("2027-01-01T18:00:00Z")).toBe("2027-01-01T19:00");
  open("/seances/awards");
  await click("Régler le calendrier");
  expect(dialog().getByLabelText("Début des nominations")).toHaveValue("2027-07-01T20:00");
  await fill(/^Raison/, "Raison fictive");
  await submit("Enregistrer");
  await waitFor(() => expect(api.writes).toHaveLength(1));
  expect(api.writes[0].call).toBe("put /awards/calendrier");
  expect(api.writes[0].body).toMatchObject({
    edition_year: 2027,
    nomination_end_at: "2027-07-10T20:00",
    vote_start_at: null,
    ceremony_session_id: null,
    reason: "Raison fictive",
  });
});

test("la phase en cours est montrée, et la lecture seule n'a aucun bouton", async () => {
  api.answers["/awards"] = { ...AWARDS, can_manage: false };
  open("/seances/awards");
  expect((await screen.findByText("Sélection")).closest("li")).toHaveAttribute("aria-current", "step");
  expect(screen.queryByRole("button", { name: /calendrier|Nouveau prix|Rouvrir/ })).not.toBeInTheDocument();
});

test("les trois plus cités sont proposés comme finalistes, avec une raison", async () => {
  open("/seances/awards/a1");
  await click("Choisir les finalistes");
  expect(dialog().getByLabelText("Fictif Quatre (1)")).not.toBeChecked();
  await submit("Enregistrer les finalistes");
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  await fill(/^Raison/, "Raison fictive");
  await submit("Enregistrer les finalistes");
  await waitFor(() =>
    expect(api.writes).toEqual([
      {
        call: "post /awards/prix/a1/finalistes",
        body: { user_ids: ["u1", "u2", "u3"], reason: "Raison fictive" },
      },
    ]),
  );
});

test("une égalité se tranche avant de projeter", async () => {
  open("/seances/awards/ceremonie");
  expect(await screen.findByRole("button", { name: "Lancer la projection" })).toBeDisabled();
  await userEvent.selectOptions(screen.getByLabelText("Égalité pour Prix fictif"), "Tous co-lauréats");
  await click("Descendre Prix fictif");
  await click("Enregistrer la préparation");
  await fill(/^Raison/, "Raison fictive");
  await submit("Enregistrer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      {
        call: "put /awards/ceremonie",
        body: { order: ["a2", "a1"], choices: { a1: ["k1", "k2"] }, reason: "Raison fictive" },
      },
    ]),
  );
});

test("la projection garde le lauréat pour la fin, au clavier aussi", async () => {
  api.answers["/awards/ceremonie"] = CEREMONY.slice(1);
  open("/seances/awards/ceremonie");
  await click("Lancer la projection");
  const show = within(screen.getByRole("region", { name: "Projection de la cérémonie" }));
  expect(show.queryByText("Fictif Trois")).not.toBeInTheDocument();
  await userEvent.keyboard("{ArrowRight}");
  expect(show.getByRole("list", { name: "Finalistes" })).toHaveTextContent("Fictif Trois");
  await userEvent.keyboard("{ArrowRight}");
  expect(show.getByRole("heading", { name: "Fictif Trois" })).toBeInTheDocument();
  await userEvent.keyboard("{Escape}");
  expect(await screen.findByRole("button", { name: "Lancer la projection" })).toBeInTheDocument();
});

test("sans le droit, l'écran est refusé", async () => {
  api.answers["/me/droits"] = rightsOn(["seances", "read"]);
  open("/seances/awards");
  expect(await screen.findByRole("heading")).toBeInTheDocument();
  expect(api.reads).not.toContain("/awards");
});
