import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, rightsOn, submit } from "@/app/pages/seances/testing";
import type { Theme, ThemePeriod, ThemeVote } from "@/modules/seances/themes";

/** Thèmes (EB-031), avec une API simulée. Données fictives. */

const theme = (id: string, title: string, more: Partial<Theme> = {}): Theme => ({
  id,
  title,
  description: "Description fictive",
  category: null,
  status: "approved",
  submitted_by_name: "Fictif Membre",
  submitted_at: "2026-12-20T10:00:00Z",
  reviewed_by_name: null,
  reviewed_at: null,
  review_notes: null,
  session_count: 0,
  ...more,
});
const WINDOW: ThemePeriod["window"] = {
  id: "w1",
  is_open: true,
  starts_at: "2026-12-20T10:00:00Z",
  ends_at: "2027-01-14T22:59:59Z",
  proposal_count: 3,
};
const VOTE: ThemeVote = {
  poll_id: "p1",
  state: "closed",
  end_date: "2027-01-07",
  respondent_count: 4,
  invited_count: 40,
  options: [
    { theme_id: "t1", title: "Budget", votes: 3 },
    { theme_id: "t2", title: "Sommeil", votes: 1 },
  ],
  winner_ids: ["t1"],
};
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["programme", "write"], ["seances", "write"]),
  "/themes": [
    theme("t1", "Budget"),
    theme("t2", "Sommeil"),
    theme("t3", "Voyage", { status: "pending" }),
    theme("t4", "budget"),
  ],
  "/themes/periode": { window: WINDOW, vote: null },
  "/seances/formulaire": { default_places: 30, locations: [], types: [{ value: "group", label: "Séance de groupe" }] },
}));
const period = (vote: ThemeVote | null, window: ThemePeriod["window"] = WINDOW) => {
  api.answers["/themes/periode"] = { window, vote };
};

test("ouvrir les propositions avec un dernier jour, sans raison", async () => {
  period(null, null);
  open("/seances/themes");
  await click("Ouvrir les propositions");
  await fill(/Dernier jour pour proposer/, "2020-01-01");
  await submit("Ouvrir les propositions");
  expect(dialog().getByText(/Choisis un jour entre aujourd'hui/)).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  // Sans période, rien à soumettre au vote.
  expect(screen.queryByRole("button", { name: "Lancer le vote" })).not.toBeInTheDocument();
});

test("fermer les propositions demande une raison", async () => {
  open("/seances/themes");
  expect(await screen.findByText(/Propositions ouvertes jusqu'au .*14.* inclus. 3 reçues/)).toBeInTheDocument();
  await click("Fermer les propositions");
  await submit("Fermer les propositions");
  expect(api.writes).toEqual([]);
  await fill(/Raison/, "Assez de thèmes");
  await submit("Fermer les propositions");
  await waitFor(() =>
    expect(api.writes).toEqual([{ call: "post /themes/periode/cloture", body: { reason: "Assez de thèmes" } }]),
  );
});

test("accepter sans raison, écarter avec raison", async () => {
  open("/seances/themes");
  const table = within(await screen.findByTestId("themes-table"));
  await userEvent.click(table.getByRole("button", { name: "Accepter Voyage" }));
  await submit("Accepter le thème");
  await waitFor(() =>
    expect(api.writes).toEqual([{ call: "post /themes/t3/decision", body: { decision: "approved" } }]),
  );
  await userEvent.click(table.getByRole("button", { name: "Écarter Voyage" }));
  await submit("Écarter le thème");
  expect(api.writes).toHaveLength(1);
  await fill(/Raison/, "Déjà traité");
  await submit("Écarter le thème");
  await waitFor(() =>
    expect(api.writes[1]).toEqual({
      call: "post /themes/t3/decision",
      body: { decision: "rejected", reason: "Déjà traité" },
    }),
  );
});

test("le vote demande deux thèmes acceptés aux titres différents", async () => {
  open("/seances/themes");
  await screen.findByTestId("themes-table");
  await click("Lancer le vote");
  expect(dialog().queryByLabelText("Voyage")).not.toBeInTheDocument();
  await userEvent.click(dialog().getByLabelText("Budget"));
  await submit("Lancer le vote");
  expect(dialog().getByText(/Choisis de 2 à 20 thèmes/)).toBeInTheDocument();
  await userEvent.click(dialog().getByLabelText("budget"));
  expect(dialog().getByText(/ont le même titre/)).toBeInTheDocument();
  await submit("Lancer le vote");
  expect(api.writes).toEqual([]);
  await userEvent.click(dialog().getByLabelText("budget"));
  await userEvent.click(dialog().getByLabelText("Sommeil"));
  await submit("Lancer le vote");
  await waitFor(() => expect(api.writes).toEqual([{ call: "post /themes/vote", body: { theme_ids: ["t1", "t2"] } }]));
});

test("le thème gagnant devient celui de la séance", async () => {
  period(VOTE);
  open("/seances/themes");
  expect(await screen.findByText("Thème gagnant : « Budget ».")).toBeInTheDocument();
  await click("Créer la séance");
  expect(await dialog().findByLabelText(/Titre/)).toHaveValue("Budget");
  expect(dialog().getByText(/Budget, gagnant du vote/)).toBeInTheDocument();
  expect(dialog().queryByLabelText(/Thème|Description du thème/)).not.toBeInTheDocument();
  await fill(/^Date/, "2099-02-01");
  await fill(/^Début/, "18:30");
  await fill(/^Fin/, "20:00");
  await submit("Créer la séance");
  await waitFor(() => expect(api.writes).toHaveLength(1));
  expect(api.writes[0]).toMatchObject({ call: "post /seances", body: { title: "Budget", winning_theme_id: "t1" } });
});

test("un thème qui a sa séance ne se planifie plus et ne se soumet plus au vote", async () => {
  period(VOTE);
  api.answers["/themes"] = [theme("t1", "Budget", { session_count: 1 }), theme("t2", "Sommeil"), theme("t3", "Voyage")];
  open("/seances/themes");
  expect(await screen.findByText("La séance de ce vote est créée.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Créer la séance/ })).not.toBeInTheDocument();
  await click("Lancer le vote");
  expect(dialog().getByLabelText("Sommeil")).toBeInTheDocument();
  expect(dialog().queryByLabelText("Budget")).not.toBeInTheDocument();
});

test("égalité : le Bureau choisit", async () => {
  period({ ...VOTE, winner_ids: ["t1", "t2"] });
  open("/seances/themes");
  expect(await screen.findByText(/au Bureau de choisir/)).toBeInTheDocument();
  await click("Créer la séance : Sommeil");
  expect(await dialog().findByLabelText(/Titre/)).toHaveValue("Sommeil");
});

test("pendant le vote : thèmes figés, ni second vote ni séance", async () => {
  period({ ...VOTE, state: "open", winner_ids: [] });
  open("/seances/themes");
  const table = within(await screen.findByTestId("themes-table"));
  expect(table.getAllByText("Soumis au vote")).toHaveLength(2);
  expect(screen.queryByRole("button", { name: "Lancer le vote" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Créer la séance/ })).not.toBeInTheDocument();
});

test("lecture seule : aucun bouton ; sans droit sur les séances, pas de création", async () => {
  api.answers["/me/droits"] = rightsOn(["programme", "read"], ["seances", "read"]);
  period(VOTE);
  open("/seances/themes");
  expect(await screen.findByText(/Thème gagnant/)).toBeInTheDocument();
  await screen.findByTestId("themes-table");
  expect(screen.queryByRole("button", { name: /Accepter|Écarter|propositions|vote|Créer/ })).not.toBeInTheDocument();
});
