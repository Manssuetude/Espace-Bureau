import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, rightsOn, submit } from "@/app/pages/seances/testing";
import type { PollDetail, PollSummary } from "@/modules/seances/sondages";

/** Sondages (EB-032), avec une API simulée. Données fictives. */

const SUMMARY: PollSummary = {
  id: "p1",
  title: "Sondage fictif",
  state: "open",
  start_date: "2026-12-31",
  end_date: "2027-01-07",
  session_id: null,
  session_title: null,
  is_theme_vote: false,
  respondent_count: 3,
  invited_count: 40,
};
const DETAIL: PollDetail = {
  ...SUMMARY,
  description: null,
  live_results: true,
  questions: [
    {
      id: "q1",
      question: "Quel jour ?",
      description: null,
      single_response: false,
      respondent_count: 3,
      options: [
        { id: "o1", label: "Lundi", votes: 1 },
        { id: "o2", label: "Mardi", votes: 3 },
      ],
    },
  ],
  permissions: { close: true },
};
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["programme", "write"]),
  "/sondages": [SUMMARY, { ...SUMMARY, id: "p2", title: "Vote fictif", is_theme_vote: true, state: "closed" }],
  "/sondages/p1": DETAIL,
}));

test("un droit sur le programme seulement ouvre les sondages, pas les séances", async () => {
  open("/seances/sondages");
  const table = within(await screen.findByTestId("sondages-table"));
  expect(table.getAllByText("3 sur 40")).toHaveLength(2);
  expect(table.getByText("Vote de thèmes")).toBeInTheDocument();
  expect(api.reads).not.toContain("/seances");
  const sections = within(screen.getByRole("navigation", { name: "Rubriques des séances" }));
  expect(sections.getAllByRole("link").map((link) => link.textContent)).toEqual(["Thèmes", "Sondages"]);
});

test("un droit sur les séances seulement refuse les sondages", async () => {
  api.answers["/me/droits"] = rightsOn(["seances", "write"]);
  open("/seances/sondages");
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(api.reads).not.toContain("/sondages");
});

test("les deux droits : liens entre les rubriques ; en lecture, pas de création", async () => {
  api.answers["/me/droits"] = rightsOn(["seances", "read"], ["programme", "read"]);
  api.answers["/seances"] = [];
  open("/seances");
  const nav = within(await screen.findByRole("navigation", { name: "Rubriques des séances" }));
  await userEvent.click(nav.getByRole("link", { name: "Sondages" }));
  expect(await screen.findByTestId("sondages-table")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Nouveau sondage" })).not.toBeInTheDocument();
});

test("création : anonyme, sans mail, choix vides ou en double refusés", async () => {
  open("/seances/sondages");
  await click("Nouveau sondage");
  expect(dialog().getByText(/toujours anonymes/)).toBeInTheDocument();
  expect(dialog().getByText(/Aucun mail n'est envoyé/)).toBeInTheDocument();
  await fill(/^Titre/, "Nouveau");
  await fill("Texte de la question 1", "Quel lieu ?");
  await fill("Choix 1 de la question 1", "Paris");
  await fill("Choix 2 de la question 1", " paris");
  await submit("Ouvrir le sondage");
  expect(dialog().getByText("Ce choix est déjà dans la liste.")).toBeInTheDocument();
  expect(api.writes).toEqual([]);

  await fill("Choix 2 de la question 1", "Lyon");
  await userEvent.click(dialog().getByLabelText("Plusieurs réponses possibles"));
  await submit("Ajouter un choix de la question 1");
  expect(dialog().getByLabelText("Choix 3 de la question 1")).toBeInTheDocument();
  await submit("Retirer le choix 3 de la question 1");
  await submit("Ouvrir le sondage");
  await waitFor(() =>
    expect(api.writes).toEqual([
      {
        call: "post /sondages",
        body: {
          title: "Nouveau",
          description: "",
          session_id: null,
          live_results: true,
          questions: [{ question: "Quel lieu ?", single_response: false, options: ["Paris", "Lyon"] }],
        },
      },
    ]),
  );
});

test("résultats : totaux et part des personnes, clôture avec raison", async () => {
  open("/seances/sondages/p1");
  const results = within(await screen.findByRole("list", { name: "Résultats : Quel jour ?" }));
  expect(results.getByText("1 (33 %)")).toBeInTheDocument();
  expect(results.getByText("3 (100 %)")).toBeInTheDocument();
  await click("Clore le sondage");
  await submit("Clore le sondage");
  expect(api.writes).toEqual([]);
  await fill(/^Raison/, "Assez de réponses");
  await submit("Clore le sondage");
  await waitFor(() =>
    expect(api.writes).toEqual([{ call: "post /sondages/p1/cloture", body: { reason: "Assez de réponses" } }]),
  );
});
