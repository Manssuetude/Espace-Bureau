import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, rightsOn, submit } from "@/app/pages/seances/testing";

/** Vitrine et objectifs d'une commission (EB-024), avec une API simulée. Données fictives. */

const NONE = { edit: false, manage_team: false, follow: true, actions: false, capabilities: false };
const COMMISSION = {
  id: "c1",
  name: "Fictive",
  leader: null,
  vice: null,
  member_count: 0,
  pending_application_count: 0,
  is_archived: false,
  description: "Présentation fictive",
  applications_open: true,
  settings: null,
  leader_has_access: false,
  archived_at: null,
  archived_by_name: null,
  archive_reason: null,
  team: [],
  former_members: [],
  rejection_template: null,
  permissions: { ...NONE, manage_team: true },
};
const DRIVE = "https://drive.google.com/file/fictif";
const YEAR = new Date().getFullYear();
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["commissions", "read"]),
  "/commissions/c1": COMMISSION,
  "/commissions/c1/vitrine": {
    description: "Présentation fictive",
    activities: "Activités fictives",
    media: [{ title: "Photo fictive", url: DRIVE }],
  },
  "/commissions/c1/objectifs": [{ id: "o1", year: YEAR, title: "Objectif fictif", status: "open", review: null }],
}));

test("vitrine : un média sans lien Drive est refusé, puis tout est envoyé", async () => {
  open("/commissions/c1?onglet=vitrine");
  expect(await screen.findByRole("link", { name: "Photo fictive" })).toHaveAttribute("href", DRIVE);
  await click("Modifier la vitrine");
  await fill(/^Raison/, "Raison fictive");
  await submit("Ajouter un média");
  await fill("Titre du média 2", "Affiche");
  await fill("Lien du média 2", "https://example.test/x");
  await submit("Enregistrer");
  expect(dialog().getByText(/Colle un lien Google Drive/)).toBeInTheDocument();
  expect(api.writes).toEqual([]);
  await submit("Retirer le média 2");
  await fill(/^Ce qu'elle fait/, "Autre texte");
  await submit("Enregistrer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      {
        call: "put /commissions/c1/vitrine",
        body: {
          description: "Présentation fictive",
          activities: "Autre texte",
          media: [{ title: "Photo fictive", url: DRIVE }],
          reason: "Raison fictive",
        },
      },
    ]),
  );
});

test("objectifs : ajouter, puis changer l'état", async () => {
  open("/commissions/c1?onglet=objectifs");
  await click("Ajouter un objectif");
  await submit("Ajouter");
  expect(dialog().getByText("L'objectif est obligatoire.")).toBeInTheDocument();
  await fill(/^Objectif/, "Nouvel objectif");
  await fill(/^Raison/, "Raison fictive");
  await submit("Ajouter");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

  await click("Modifier Objectif fictif");
  await userEvent.selectOptions(dialog().getByLabelText(/^État/), "Abandonné");
  await fill(/^Raison/, "Raison fictive");
  await submit("Enregistrer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      {
        call: "post /commissions/c1/objectifs",
        body: { title: "Nouvel objectif", year: YEAR, reason: "Raison fictive" },
      },
      {
        call: "patch /commissions/c1/objectifs/o1",
        body: { title: "Objectif fictif", year: YEAR, status: "dropped", reason: "Raison fictive" },
      },
    ]),
  );
});

test("sans être responsable : lecture seule", async () => {
  api.answers["/commissions/c1"] = { ...COMMISSION, permissions: { ...NONE, edit: true } };
  open("/commissions/c1?onglet=vitrine");
  expect(await screen.findByText("Activités fictives")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Modifier la vitrine" })).not.toBeInTheDocument();
});
