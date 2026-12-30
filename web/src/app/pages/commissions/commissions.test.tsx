import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { CommissionDetail, CommissionSummary, TeamMember } from "@/modules/seances/commissions";
import type { MyRights } from "@/modules/socle/api";

/** Écran Commissions (EB-010), avec une API simulée. Personnes et commissions fictives. */

type Right = MyRights["rights"][number];
const me = (is_admin: boolean, ...rights: Right[]): MyRights => ({
  user_id: "u0",
  email: "fictif.a@manssuetude.com",
  is_admin,
  rights,
  navigation: ["accueil", "plus"],
  settings_tabs: [],
});
const right = (part: string, level: Right["level"], commission_id: string | null = null): Right => ({
  module: "seances",
  part,
  level,
  commission_id,
});
const SECRETARY = me(false, right("commissions", "write"));

const named = (user_id: string, last_name: string) => ({ user_id, first_name: "Fictif", last_name });
const member = (id: string, last_name: string, role: TeamMember["role"], left_at: string | null = null) => ({
  ...named(`u-${id}`, last_name),
  id,
  role,
  joined_at: "2026-12-01T10:00:00Z",
  left_at,
});
const SUMMARY: CommissionSummary = {
  id: "c1",
  name: "Fictive",
  leader: { ...named("u-m1", "Responsable"), confirmed: true },
  vice: null,
  member_count: 2,
  pending_application_count: 1,
  is_archived: false,
};
const NOTHING = { edit: false, manage_team: false, follow: false, actions: false, capabilities: false };
const EVERYTHING = { edit: true, manage_team: true, follow: true, actions: true, capabilities: true };
const DETAIL: CommissionDetail = {
  ...SUMMARY,
  description: "Description fictive",
  applications_open: true,
  settings: { whatsapp_url: "https://chat.example.test/x", drive_url: null, google_group_email: null },
  leader_has_access: true,
  archived_at: null,
  archived_by_name: null,
  archive_reason: null,
  team: [member("m1", "Responsable", "leader"), member("m2", "Membre", "member")],
  former_members: [member("m3", "Ancien", "vice", "2026-12-20T10:00:00Z")],
  rejection_template: "Texte de refus fictif",
  permissions: EVERYTHING,
};
const ARCHIVED: CommissionSummary = { ...SUMMARY, id: "c2", name: "Ancienne", is_archived: true };

const realAdapter = apiClient.defaults.adapter;
let answers: Record<string, unknown>;
let writes: { call: string; body: unknown }[];
let reads: string[];
let refusal: { code: string; message: string } | null;

beforeEach(() => {
  writes = [];
  reads = [];
  refusal = null;
  answers = {
    "/me/droits": me(true),
    "/me/notifications": { items: [], unread_count: 0 },
    "/commissions": [SUMMARY, ARCHIVED],
    "/commissions/c1": DETAIL,
    "/membres/recherche": {
      items: [{ id: "u9", first_name: "Fictive", last_name: "Nouvelle", commissions: [], avatar_url: null }],
    },
  };
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const path = (config.url ?? "").replace("/api/v1", "");
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: {},
      config,
    });
    const refuse = (status: number, data: unknown) =>
      new AxiosError("refus", "ERR_BAD_REQUEST", config, null, reply(status, data));
    if (config.method !== "get") {
      writes.push({ call: `${config.method} ${path}`, body: JSON.parse(String(config.data)) });
      if (refusal) throw refuse(409, refusal);
      return path === "/commissions" ? reply(201, { id: "c1" }) : reply(204, "");
    }
    reads.push(path);
    if (path in answers) return reply(200, answers[path]);
    throw refuse(404, { code: "introuvable", message: "Ressource introuvable." });
  };
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
});

function open(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Router />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
const click = async (name: string | RegExp) => userEvent.click(await screen.findByRole("button", { name }));
const openTab = async (name: string | RegExp) => userEvent.click(await screen.findByRole("tab", { name }));
const dialog = () => within(screen.getByRole("dialog"));
const submit = (name: string) => userEvent.click(dialog().getByRole("button", { name }));
const giveReason = () => userEvent.type(dialog().getByLabelText(/^Raison/), "Raison fictive");
const pickMember = async () => {
  await userEvent.type(dialog().getByLabelText(/^Responsable/), "nouv");
  await userEvent.click(await dialog().findByRole("button", { name: "Fictive Nouvelle" }));
};

test("sans droit sur les commissions : page refusée, sans appel à l'API", async () => {
  answers["/me/droits"] = me(false, right("seances", "read"));
  open("/commissions");
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(reads.filter((read) => read.startsWith("/commissions"))).toEqual([]);
});

test("un droit sur sa seule commission ouvre l'écran, sans le bouton de création", async () => {
  answers["/me/droits"] = me(false, right("ma_commission", "write", "c1"));
  open("/commissions");
  expect(await screen.findByTestId("commissions-table")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Nouvelle commission" })).not.toBeInTheDocument();
});

test("liste : archivées masquées par défaut", async () => {
  open("/commissions");
  const names = () =>
    within(screen.getByTestId("commissions-table"))
      .getAllByRole("link")
      .map((link) => link.textContent);
  await screen.findByTestId("commissions-table");
  expect(names()).toEqual(["Fictive"]);
  await userEvent.click(screen.getByLabelText("Afficher les archivées"));
  expect(names()).toEqual(["Fictive", "Ancienne"]);
});

test("créer : nom, description, responsable et raison obligatoires, puis la fiche s'ouvre", async () => {
  answers["/me/droits"] = SECRETARY;
  open("/commissions");
  await click("Nouvelle commission");
  await submit("Créer la commission");
  for (const message of [
    "Le nom est obligatoire.",
    "La description est obligatoire.",
    "Choisis le responsable.",
    "Indique la raison de ce changement.",
  ]) {
    expect(dialog().getByText(message)).toBeInTheDocument();
  }
  expect(writes).toEqual([]);

  await userEvent.type(dialog().getByLabelText(/^Nom/), "Fictive");
  await userEvent.type(dialog().getByLabelText(/^Description/), "Texte");
  await pickMember();
  await giveReason();
  await submit("Créer la commission");
  expect(await screen.findByRole("heading", { name: "Fictive" })).toBeInTheDocument();
  expect(writes).toEqual([
    {
      call: "post /commissions",
      body: { name: "Fictive", description: "Texte", leader_id: "u9", reason: "Raison fictive" },
    },
  ]);
});

test("un refus de l'API reste affiché dans la fenêtre", async () => {
  refusal = { code: "nom_deja_pris", message: "Une commission porte déjà ce nom, peut-être archivée." };
  open("/commissions/c1?onglet=reglages");
  await click("Modifier");
  await giveReason();
  await submit("Enregistrer");
  expect(await dialog().findByText(refusal.message)).toBeInTheDocument();
});

test("onglets et boutons de l'admin", async () => {
  open("/commissions/c1");
  await screen.findByRole("heading", { name: "Fictive" });
  expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
    "Équipe et historique",
    "Candidatures (1)",
    "Actions",
    "Objectifs",
    "Vitrine",
    "Réglages",
    "Capacités",
  ]);
  // Le responsable se remplace, il ne se retire pas.
  expect(screen.getAllByRole("button", { name: /^Retirer/ }).map((button) => button.textContent)).toEqual(["Retirer"]);
  expect(within(screen.getByRole("list", { name: "Historique" })).getByText("Fictif Ancien")).toBeInTheDocument();
});

test("simple lecture : ni boutons, ni candidatures, ni réglages", async () => {
  answers["/commissions/c1"] = { ...DETAIL, settings: null, permissions: NOTHING };
  open("/commissions/c1?onglet=reglages");
  await screen.findByRole("heading", { name: "Fictive" });
  expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["Équipe et historique", "Vitrine"]);
  expect(screen.queryByRole("button", { name: /Nommer|Retirer/ })).not.toBeInTheDocument();
});

test("le secrétaire nomme le responsable, mais ni le vice ni un retrait", async () => {
  answers["/commissions/c1"] = { ...DETAIL, permissions: { ...NOTHING, edit: true, follow: true } };
  open("/commissions/c1");
  expect(await screen.findByRole("button", { name: "Nommer le responsable" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /vice|Retirer/ })).not.toBeInTheDocument();
});

test("nommer le responsable", async () => {
  open("/commissions/c1");
  await click("Nommer le responsable");
  await pickMember();
  await giveReason();
  await submit("Nommer");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(writes).toEqual([
    { call: "post /commissions/c1/responsable", body: { user_id: "u9", reason: "Raison fictive" } },
  ]);
});

test("nommer le vice parmi l'équipe, sans le responsable", async () => {
  open("/commissions/c1");
  await click("Nommer le vice-responsable");
  const select = dialog().getByLabelText(/^Vice-responsable/);
  expect(
    within(select)
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["Choisir", "Fictif Membre"]);
  await userEvent.selectOptions(select, "u-m2");
  await giveReason();
  await submit("Enregistrer");
  await waitFor(() =>
    expect(writes).toEqual([
      { call: "post /commissions/c1/vice", body: { user_id: "u-m2", reason: "Raison fictive" } },
    ]),
  );
});

test("retirer un membre : raison obligatoire", async () => {
  open("/commissions/c1");
  await click("Retirer Fictif Membre");
  await submit("Retirer");
  expect(writes).toEqual([]);
  await giveReason();
  await submit("Retirer");
  await waitFor(() =>
    expect(writes).toEqual([{ call: "post /commissions/c1/membres/m2/retrait", body: { reason: "Raison fictive" } }]),
  );
});

test("responsable repris de l'Espace Membre, puis sans accès", async () => {
  answers["/commissions/c1"] = { ...DETAIL, leader: { ...DETAIL.leader, confirmed: false } };
  open("/commissions/c1");
  expect(await screen.findByText("Responsable à confirmer")).toBeInTheDocument();
  await click("Nommer le responsable");
  // Déjà proposé : il suffit de confirmer.
  expect(dialog().getByText("Fictif Responsable")).toBeInTheDocument();
});

test("responsable sans accès à l'Espace Bureau : l'écran prévient", async () => {
  answers["/commissions/c1"] = { ...DETAIL, leader_has_access: false };
  open("/commissions/c1");
  expect(await screen.findByText("Responsable sans accès")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Voir ses accès" })).toHaveAttribute("href", "/roles/personnes/u-m1");
});

test("réglages : lien https exigé, tous les champs envoyés", async () => {
  open("/commissions/c1");
  await openTab("Réglages");
  expect(screen.getByRole("link", { name: "https://chat.example.test/x" })).toBeInTheDocument();
  await click("Modifier");
  const drive = dialog().getByLabelText("Lien Drive");
  await userEvent.type(drive, "http://drive.example.test");
  await userEvent.click(dialog().getByLabelText("Candidatures ouvertes"));
  await giveReason();
  await submit("Enregistrer");
  expect(dialog().getByText("Le lien doit commencer par https://.")).toBeInTheDocument();
  expect(writes).toEqual([]);
  await userEvent.clear(drive);
  await submit("Enregistrer");
  await waitFor(() =>
    expect(writes).toEqual([
      {
        call: "patch /commissions/c1",
        body: {
          name: "Fictive",
          description: "Description fictive",
          applications_open: false,
          whatsapp_url: "https://chat.example.test/x",
          drive_url: "",
          google_group_email: "",
          reason: "Raison fictive",
        },
      },
    ]),
  );
});

test("commission archivée : raison affichée, plus aucun changement", async () => {
  answers["/commissions/c1"] = {
    ...DETAIL,
    is_archived: true,
    archived_at: "2026-12-30T10:00:00Z",
    archived_by_name: "Fictif Admin",
    archive_reason: "Fin fictive",
  };
  open("/commissions/c1");
  expect(await screen.findByText(/par Fictif Admin\. Raison : Fin fictive/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Nommer|Retirer/ })).not.toBeInTheDocument();
  await openTab("Réglages");
  expect(screen.queryByRole("button", { name: /Modifier|Archiver/ })).not.toBeInTheDocument();
});

const APPLICATION = {
  ...named("u7", "Candidat"),
  id: "p1",
  reason: "Motif fictif",
  status: "pending",
  created_at: "2026-12-28T10:00:00Z",
  reviewed_at: null,
  reviewed_by_name: null,
  rejection_reason: null,
};

test("refuser une candidature : texte proposé, modifiable, jamais vide", async () => {
  answers["/commissions/c1/candidatures"] = [APPLICATION];
  open("/commissions/c1?onglet=candidatures");
  await click("Refuser Fictif Candidat");
  const reason = dialog().getByLabelText(/^Raison/);
  expect(reason).toHaveValue("Texte de refus fictif");
  await userEvent.clear(reason);
  await submit("Refuser");
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(writes).toEqual([]);
  await userEvent.type(reason, "Autre raison");
  await submit("Refuser");
  await waitFor(() =>
    expect(writes).toEqual([{ call: "post /commissions/c1/candidatures/p1/refus", body: { reason: "Autre raison" } }]),
  );
});

test("accepter une candidature : une confirmation, sans raison", async () => {
  answers["/commissions/c1/candidatures"] = [APPLICATION, { ...APPLICATION, id: "p2", status: "approved" }];
  open("/commissions/c1?onglet=candidatures");
  await click("Accepter Fictif Candidat");
  expect(dialog().queryByLabelText(/^Raison/)).not.toBeInTheDocument();
  await submit("Accepter");
  await waitFor(() => expect(writes).toEqual([{ call: "post /commissions/c1/candidatures/p1/acceptation", body: {} }]));
});

test("suivre les candidatures sans être responsable : aucun bouton de décision", async () => {
  answers["/commissions/c1"] = { ...DETAIL, permissions: { ...NOTHING, edit: true, follow: true } };
  answers["/commissions/c1/candidatures"] = [APPLICATION];
  open("/commissions/c1?onglet=candidatures");
  expect(await screen.findByText("Motif fictif")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^(Accepter|Refuser)/ })).not.toBeInTheDocument();
});

test("ajouter un membre : choix et raison obligatoires", async () => {
  open("/commissions/c1");
  await click("Ajouter un membre");
  await submit("Ajouter");
  expect(dialog().getByText("Choisis un membre.")).toBeInTheDocument();
  await userEvent.type(dialog().getByLabelText(/^Membre/), "nouv");
  await userEvent.click(await dialog().findByRole("button", { name: "Fictive Nouvelle" }));
  await giveReason();
  await submit("Ajouter");
  await waitFor(() =>
    expect(writes).toEqual([
      { call: "post /commissions/c1/membres", body: { user_id: "u9", reason: "Raison fictive" } },
    ]),
  );
});

test("onglets en lecture : candidatures, actions, objectifs, capacités", async () => {
  answers["/commissions/c1/candidatures"] = [APPLICATION];
  answers["/commissions/c1/actions"] = [
    { id: "t1", title: "Action fictive", owner_name: null, due_on: "2027-01-15", status: "todo" },
  ];
  answers["/commissions/c1/objectifs"] = [];
  answers["/commissions/c1/capacites"] = [
    {
      capability: "manage_awards",
      label: "Gestion des Awards",
      is_active: true,
      granted_at: "2026-12-30T10:00:00Z",
      granted_by_name: "Fictif Admin",
    },
  ];
  open("/commissions/c1");
  await openTab(/Candidatures/);
  expect(await screen.findByText("Motif fictif")).toBeInTheDocument();
  await openTab("Actions");
  expect(await screen.findByText(/Sans responsable, pour le 15 janv\. 2027/)).toBeInTheDocument();
  await openTab("Objectifs");
  expect(await screen.findByText("Aucun objectif")).toBeInTheDocument();
  await openTab("Capacités");
  expect(await screen.findByText("Gestion des Awards")).toBeInTheDocument();
  expect(screen.getByText("Donnée")).toBeInTheDocument();
});
