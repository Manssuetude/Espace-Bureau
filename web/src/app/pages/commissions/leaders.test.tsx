import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { click, dialog, fakeApi, fill, open, submit } from "@/app/pages/seances/testing";
import { DETAIL, me, named, NOTHING } from "./commissions.fixtures";

/** Un ou deux responsables par commission (EB-116), avec une API simulée. Personnes fictives. */

const api = fakeApi(() => ({
  "/me/droits": me(true),
  "/commissions/c1": DETAIL,
  "/membres/recherche": {
    items: [{ id: "u9", first_name: "Fictive", last_name: "Nouvelle", commissions: [], avatar_url: null }],
  },
}));
const pickMember = async (label: RegExp) => {
  await fill(label, "nouv");
  await userEvent.click(await dialog().findByRole("button", { name: "Fictive Nouvelle" }));
};

const SECOND = { ...named("u-m4", "Second"), has_role: true, has_access: true };
const PAIR = { ...DETAIL, leaders: [...DETAIL.leaders, SECOND] };

test("ajouter un second responsable", async () => {
  open("/commissions/c1");
  expect(await screen.findByRole("heading", { name: "Responsables (1 sur 2)" })).toBeInTheDocument();
  await click("Ajouter un responsable");
  await submit("Ajouter");
  expect(dialog().getByText("Choisis le responsable.")).toBeInTheDocument();
  await pickMember(/^Responsable/);
  await fill(/^Raison/, "Raison fictive");
  await submit("Ajouter");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(api.writes).toEqual([
    { call: "post /commissions/c1/responsables", body: { user_id: "u9", reason: "Raison fictive" } },
  ]);
});

test("deux responsables : complet, chacun se remplace ou se retire", async () => {
  api.answers["/commissions/c1"] = PAIR;
  open("/commissions/c1");
  expect(await screen.findByRole("heading", { name: "Responsables (2 sur 2)" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Ajouter un responsable" })).not.toBeInTheDocument();
  await click("Retirer Fictif Second des responsables");
  expect(dialog().getByText(/redevient membre et perd son rôle/)).toBeInTheDocument();
  await fill(/^Raison/, "Raison fictive");
  await submit("Retirer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      { call: "post /commissions/c1/responsables/u-m4/retrait", body: { reason: "Raison fictive" } },
    ]),
  );
});

test("remplacer le seul responsable", async () => {
  open("/commissions/c1");
  await click("Remplacer Fictif Responsable");
  await pickMember(/^Nouveau responsable/);
  await fill(/^Raison/, "Raison fictive");
  await submit("Remplacer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      {
        call: "post /commissions/c1/responsables/u-m1/remplacement",
        body: { user_id: "u9", reason: "Raison fictive" },
      },
    ]),
  );
});

test("un responsable gère son équipe, sans toucher aux responsables", async () => {
  api.answers["/commissions/c1"] = { ...PAIR, permissions: { ...NOTHING, manage_team: true, follow: true } };
  open("/commissions/c1");
  expect(await screen.findByRole("button", { name: "Nommer un vice-responsable" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /responsables$|^Remplacer|un responsable$/ })).not.toBeInTheDocument();
});

test("responsable repris de l'Espace Membre : à confirmer", async () => {
  const [leader] = DETAIL.leaders;
  api.answers["/commissions/c1"] = { ...DETAIL, leaders: [{ ...leader, has_role: false, has_access: false }] };
  open("/commissions/c1");
  expect(await screen.findByText("Accès EB à ouvrir")).toBeInTheDocument();
  await click("Confirmer Fictif Responsable");
  await fill(/^Raison/, "Raison fictive");
  await submit("Confirmer");
  await waitFor(() =>
    expect(api.writes).toEqual([
      { call: "post /commissions/c1/responsables/u-m1/confirmation", body: { reason: "Raison fictive" } },
    ]),
  );
});

test("responsable sans accès à l'Espace Bureau : l'écran prévient", async () => {
  const [leader] = DETAIL.leaders;
  api.answers["/commissions/c1"] = { ...DETAIL, leaders: [{ ...leader, has_access: false }] };
  open("/commissions/c1");
  expect(await screen.findByText("Sans accès à l'EB")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Voir ses accès" })).toHaveAttribute("href", "/roles/personnes/u-m1");
});
