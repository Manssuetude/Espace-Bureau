import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, rightsOn, submit } from "@/app/pages/seances/testing";
import type { Opinions, QuestionnaireDetail, QuestionResult, RatedSession } from "@/modules/seances/apresSeance";

/** Avis et questionnaires (EB-033), avec une API simulée. Données fictives. */

const SESSION: RatedSession = {
  id: "s1",
  title: "Séance fictive",
  date: "2026-12-10",
  registered_count: 12,
  rating_count: 4,
  average_rating: 3.25,
};
const OPINIONS: Opinions = {
  ...SESSION,
  ratings: [5, 4, 3, 2, 1].map((rating) => ({ rating, count: rating === 5 ? 4 : 0 })),
  comments: [{ rating: 5, comment: "Très utile" }],
};
const QUESTIONNAIRE: QuestionnaireDetail = {
  id: "q1",
  title: "Questionnaire fictif",
  description: null,
  state: "open",
  start_date: "2026-12-31",
  end_date: null,
  is_anonymous: true,
  response_count: 2,
  invited_count: 40,
  questions: [
    {
      id: "a",
      question: "Reviendras-tu ?",
      description: null,
      type: "single_choice",
      required: true,
      options: [{ id: "o1", label: "Oui" }],
    },
    { id: "b", question: "Une idée ?", description: null, type: "text", required: false, options: [] },
    { id: "c", question: "Ta note ?", description: null, type: "rating", required: false, options: [] },
  ],
  permissions: { close: true },
};
const RESULTS: QuestionResult[] = [
  {
    question_id: "a",
    answer_count: 2,
    choices: [{ label: "Oui", count: 2 }],
    average: null,
    values: [],
    named_answers: null,
  },
  { question_id: "b", answer_count: 1, choices: [], average: null, values: ["Plus de pauses"], named_answers: null },
  {
    question_id: "c",
    answer_count: 2,
    choices: [{ label: "5", count: 1 }],
    average: 4.5,
    values: [],
    named_answers: null,
  },
];
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["apres_seance", "write"]),
  "/avis": [SESSION],
  "/seances/s1/avis": OPINIONS,
  "/questionnaires": [QUESTIONNAIRE],
  "/questionnaires/q1": QUESTIONNAIRE,
  "/questionnaires/q1/reponses": RESULTS,
}));

test("avis : moyenne, notes et commentaires, sans charger les inscrits", async () => {
  open("/seances");
  const table = within(await screen.findByTestId("avis-table"));
  expect(table.getByText("3,25 sur 5")).toBeInTheDocument();
  await userEvent.click(table.getByRole("link", { name: "Séance fictive" }));
  expect(await screen.findByText("3,25 sur 5, 4 avis")).toBeInTheDocument();
  expect(within(screen.getByRole("list", { name: "Commentaires" })).getByText("Très utile")).toBeInTheDocument();
  expect(api.reads.filter((path) => path.includes("inscrits") || path === "/seances")).toEqual([]);
});

test("séance sans avis", async () => {
  api.answers["/seances/s1/avis"] = { ...OPINIONS, rating_count: 0, average_rating: null, comments: [] };
  open("/seances/avis/s1");
  expect(await screen.findByText("Aucun avis pour cette séance.")).toBeInTheDocument();
});

test("sans le droit « après la séance », rien n'est chargé", async () => {
  api.answers["/me/droits"] = rightsOn(["seances", "write"], ["programme", "write"]);
  open("/seances/avis/s1");
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(api.reads.some((path) => path.includes("avis"))).toBe(false);
});

test("questionnaire : réponses réunies par question", async () => {
  open("/seances/questionnaires/q1");
  expect(await screen.findByText(/2 \(100 %\)/)).toBeInTheDocument();
  expect(screen.getByText("Plus de pauses")).toBeInTheDocument();
  expect(screen.getByText("Moyenne : 4,5")).toBeInTheDocument();
  expect(screen.getByText(/Sans date de fin/)).toBeInTheDocument();
  expect(screen.getByText(/Réponses anonymes/)).toBeInTheDocument();
  expect(screen.queryByRole("list", { name: /Réponses par nom/ })).not.toBeInTheDocument();
});

test("questionnaire nominatif : qui a répondu quoi", async () => {
  api.answers["/questionnaires/q1"] = { ...QUESTIONNAIRE, is_anonymous: false };
  api.answers["/questionnaires/q1/reponses"] = [
    { ...RESULTS[0], named_answers: [{ name: "Alix Fictif", values: ["Oui"] }] },
    { ...RESULTS[1], named_answers: [{ name: "Alix Fictif", values: ["Plus de pauses"] }] },
    { ...RESULTS[2], named_answers: [{ name: "Alix Fictif", values: ["5"] }] },
  ];
  open("/seances/questionnaires/q1");
  const named = async (question: string) =>
    within(await screen.findByRole("list", { name: `Réponses par nom : ${question}` }));
  expect((await named("Reviendras-tu ?")).getByRole("listitem")).toHaveTextContent("Alix Fictif : Oui");
  expect((await named("Une idée ?")).getByRole("listitem")).toHaveTextContent("Alix Fictif : Plus de pauses");
  expect((await named("Ta note ?")).getByRole("listitem")).toHaveTextContent("Alix Fictif : 5 sur 5");
  expect(screen.getAllByText(/Plus de pauses/)).toHaveLength(1);
  expect(screen.getByText(/Réponses nominatives/)).toBeInTheDocument();
});

test("publier un questionnaire nominatif", async () => {
  open("/seances/questionnaires");
  await click("Nouveau questionnaire");
  await fill(/^Titre/, "Bilan fictif");
  await fill("Texte de la question 1", "Une idée ?");
  await userEvent.selectOptions(dialog().getByLabelText("Type de la question 1"), "text");
  await userEvent.selectOptions(dialog().getByLabelText(/^Réponses/), "named");
  await submit("Voir l'aperçu");
  expect(dialog().getByText(/le Bureau voit qui a répondu quoi/)).toBeInTheDocument();
  await submit("Publier");
  await waitFor(() => expect(api.writes).toHaveLength(1));
  expect(api.writes[0]).toMatchObject({ body: { is_anonymous: false } });
});

test("publier passe par un aperçu", async () => {
  open("/seances/questionnaires");
  await click("Nouveau questionnaire");
  await submit("Voir l'aperçu");
  expect(dialog().getByText("Le titre est obligatoire.")).toBeInTheDocument();
  await fill(/^Titre/, "Bilan fictif");
  await fill("Texte de la question 1", "Une idée ?");
  await userEvent.selectOptions(dialog().getByLabelText("Type de la question 1"), "text");
  await submit("Voir l'aperçu");
  expect(within(dialog().getByRole("region", { name: "Aperçu" })).getByText("Une idée ?")).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await submit("Corriger");
  await fill(/^Titre/, "Bilan corrigé");
  await submit("Voir l'aperçu");
  await submit("Publier");
  await waitFor(() => expect(api.writes).toHaveLength(1));
  expect(api.writes[0]).toMatchObject({
    call: "post /questionnaires",
    body: {
      title: "Bilan corrigé",
      is_anonymous: true,
      questions: [{ question: "Une idée ?", type: "text", required: false, options: [] }],
    },
  });
});

test("clore un questionnaire demande une raison", async () => {
  open("/seances/questionnaires/q1");
  await click("Clore le questionnaire");
  await submit("Clore le questionnaire");
  expect(api.writes).toEqual([]);
  await fill(/Raison/, "Assez de réponses");
  await submit("Clore le questionnaire");
  await waitFor(() =>
    expect(api.writes).toEqual([{ call: "post /questionnaires/q1/cloture", body: { reason: "Assez de réponses" } }]),
  );
});

test("en lecture seule, on ne publie pas", async () => {
  api.answers["/me/droits"] = rightsOn(["apres_seance", "read"]);
  open("/seances/questionnaires");
  await screen.findByTestId("questionnaires-table");
  expect(screen.queryByRole("button", { name: "Nouveau questionnaire" })).not.toBeInTheDocument();
});
