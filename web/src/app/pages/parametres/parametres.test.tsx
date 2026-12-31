import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { parseDraft } from "@/app/pages/parametres/values";
import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { Location } from "@/modules/seances/seances";
import type { MyRights } from "@/modules/socle/api";
import type { Setting, SettingsTab } from "@/modules/socle/parametres";

/** Paramètres par module (EB-015), avec une API simulée. Personnes fictives. */

const RIGHTS: MyRights = {
  user_id: "00000000-0000-4000-8000-00000000000a",
  email: "fictif.a@manssuetude.com",
  is_admin: false,
  rights: [{ module: "seances", part: "seances", level: "write", commission_id: null }],
  navigation: ["accueil", "seances", "plus"],
  settings_tabs: ["seances"],
};
const PLACES: Setting = {
  key: "places_par_defaut",
  label: "Nombre de places par défaut",
  help: "Proposé à la création.",
  pending: "Sans effet pour l'instant.",
  type: "integer",
  min: 1,
  max: 200,
  max_length: null,
  options: null,
  value: 30,
  default: 30,
  can_edit: true,
  updated_at: null,
  updated_by_name: null,
};
const MESSAGE: Setting = {
  ...PLACES,
  key: "message_seance_complete",
  label: "Message de séance complète",
  type: "text",
  min: null,
  max: null,
  max_length: 500,
  value: "Complet, désolé.",
  default: "Cette séance est complète.",
  updated_at: "2026-12-30T09:00:00Z",
  updated_by_name: "Fictif Admin",
};
const FLAG: Setting = { ...PLACES, key: "essai", label: "Essai", type: "flag", value: true, default: true };

const LOCATION: Location = {
  id: "l1",
  name: "Salle fictive",
  address: "1 rue Fictive",
  instructions: null,
  is_archived: false,
  session_count: 0,
  event_count: 0,
};

const realAdapter = apiClient.defaults.adapter;
let rights: MyRights;
let tabs: SettingsTab[];
let locations: Location[];
let sent: { url?: string; body: unknown }[];
let refusal: { status: number; code: string; message: string } | null;

beforeEach(() => {
  rights = RIGHTS;
  tabs = [{ module: "seances", label: "Séances", settings: [PLACES, MESSAGE] }];
  sent = [];
  refusal = null;
  locations = [LOCATION];
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: {},
      config,
    });
    if (config.url?.startsWith("/api/v1/lieux") && config.method !== "get") {
      sent.push({ url: `${config.method} ${config.url}`, body: JSON.parse(config.data as string) });
      return config.method === "post" ? reply(201, { id: "l2" }) : reply(204, "");
    }
    if (config.url === "/api/v1/mails-accueil/apercu") {
      sent.push({ url: config.url, body: JSON.parse(config.data as string) });
      return reply(200, { subject: "Bienvenue, Camille", html: "<p>Aperçu fictif</p>" });
    }
    if (config.method === "patch") {
      const body = JSON.parse(config.data as string) as { values: Record<string, Setting["value"]> };
      sent.push({ url: config.url, body });
      if (refusal) {
        throw new AxiosError("refus", "ERR_BAD_REQUEST", config, null, reply(refusal.status, refusal));
      }
      tabs = tabs.map((tab) => ({
        ...tab,
        settings: tab.settings.map((item) => ({ ...item, value: body.values[item.key] ?? item.value })),
      }));
      return reply(204, "");
    }
    const answers: Record<string, unknown> = {
      "/api/v1/me/droits": rights,
      "/api/v1/me/notifications": { items: [], unread_count: 0 },
      "/api/v1/parametres": tabs,
      "/api/v1/lieux": locations,
    };
    return reply(200, answers[config.url ?? ""]);
  };
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
});

function open(path = "/parametres") {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Router />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("modifie deux paramètres avec une seule raison, obligatoire", async () => {
  const user = userEvent.setup();
  open();
  const places = await screen.findByLabelText("Nombre de places par défaut");
  await user.clear(places);
  await user.type(places, "25");
  await user.click(screen.getByRole("button", { name: "Valeur par défaut : Message de séance complète" }));
  expect(screen.getByText("2 paramètres modifiés, pas encore enregistrés")).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Enregistrer" }));
  const dialog = within(await screen.findByRole("dialog"));
  expect(dialog.getByText("Avant : 30")).toBeInTheDocument();
  expect(dialog.getByText("Après : 25")).toBeInTheDocument();
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  expect(dialog.getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(sent).toEqual([]);

  await user.type(dialog.getByLabelText(/^Raison/), "Salle plus petite");
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(sent).toEqual([
    {
      url: "/api/v1/parametres/seances",
      body: {
        values: { places_par_defaut: 25, message_seance_complete: "Cette séance est complète." },
        reason: "Salle plus petite",
      },
    },
  ]);
  await waitFor(() => expect(screen.queryByText(/pas encore enregistré/)).not.toBeInTheDocument());
  expect(screen.getByLabelText("Nombre de places par défaut")).toHaveValue("25");
});

test("une valeur hors bornes bloque l'enregistrement", async () => {
  const user = userEvent.setup();
  open();
  const places = await screen.findByLabelText("Nombre de places par défaut");
  await user.type(places, "0");
  expect(screen.getByText("Indique un nombre entier de 1 à 200.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Annuler" }));
  expect(places).toHaveValue("30");
});

test("un refus de l'API s'affiche et garde la saisie", async () => {
  const user = userEvent.setup();
  refusal = { status: 403, code: "droit_insuffisant", message: "Ton rôle ne donne pas ce droit." };
  open();
  await user.type(await screen.findByLabelText("Message de séance complète"), " Merci");
  await user.click(screen.getByRole("button", { name: "Enregistrer" }));
  const dialog = within(await screen.findByRole("dialog"));
  await user.type(dialog.getByLabelText(/^Raison/), "Test");
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  expect(await dialog.findByText("Ton rôle ne donne pas ce droit.")).toBeInTheDocument();
  await user.click(dialog.getByRole("button", { name: "Annuler" }));
  expect(screen.getByLabelText("Message de séance complète")).toHaveValue("Complet, désolé. Merci");
});

test("sans le droit de modification, l'onglet est en lecture", async () => {
  tabs = [{ ...tabs[0], settings: tabs[0].settings.map((item) => ({ ...item, can_edit: false })) }];
  open();
  expect(await screen.findByText("Tu peux lire ces paramètres, pas les modifier.")).toBeInTheDocument();
  expect(screen.getByText("Complet, désolé.")).toBeInTheDocument();
  expect(screen.getByText(/^Modifié le .* par Fictif Admin$/)).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Valeur par défaut|Enregistrer/ })).not.toBeInTheDocument();
});

test("sans aucun onglet, ni menu ni page", async () => {
  rights = { ...RIGHTS, settings_tabs: [] };
  open();
  const menu = within(await screen.findByRole("navigation", { name: "Menu principal" }));
  expect(menu.queryByRole("link", { name: "Paramètres" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Paramètres" })).not.toBeInTheDocument();
});

test("l'admin a l'onglet Général, vide, et changer d'onglet garde la saisie", async () => {
  const user = userEvent.setup();
  rights = { ...RIGHTS, is_admin: true, settings_tabs: ["general", "seances"] };
  tabs = [{ module: "general", label: "Général", settings: [] }, ...tabs];
  open();
  await user.type(await screen.findByLabelText("Message de séance complète"), " Merci");
  expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["Général", "Séances"]);
  await user.click(screen.getByRole("tab", { name: "Général" }));
  expect(screen.getByText("Aucun paramètre pour l'instant")).toBeInTheDocument();
  await user.click(screen.getByRole("tab", { name: "Séances" }));
  expect(screen.getByLabelText("Message de séance complète")).toHaveValue("Complet, désolé. Merci");
});

test("une case à cocher s'enregistre comme oui ou non", async () => {
  const user = userEvent.setup();
  tabs = [{ module: "seances", label: "Séances", settings: [FLAG] }];
  open();
  await user.click(await screen.findByRole("checkbox", { name: "Essai" }));
  await user.click(screen.getByRole("button", { name: "Enregistrer" }));
  const dialog = within(await screen.findByRole("dialog"));
  expect(dialog.getByText("Après : Non")).toBeInTheDocument();
  await user.type(dialog.getByLabelText(/^Raison/), "Test");
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0].body).toEqual({ values: { essai: false }, reason: "Test" });
});

test("contrôle des saisies", () => {
  expect(parseDraft(PLACES, " 200 ")).toEqual({ value: 200 });
  for (const draft of ["", "201", "-1", "1.5", "1e2", "abc"]) {
    expect(parseDraft(PLACES, draft)).toHaveProperty("error");
  }
  expect(parseDraft(MESSAGE, "  a\r\nb ")).toEqual({ value: "a\nb" });
  expect(parseDraft(MESSAGE, "😀".repeat(500))).toHaveProperty("value");
  expect(parseDraft(MESSAGE, "a".repeat(501))).toHaveProperty("error");
  expect(parseDraft(MESSAGE, "  ")).toHaveProperty("error");
});

const RENT: Setting = {
  ...PLACES,
  key: "loyer_habituel_centimes",
  label: "Loyer habituel d'une salle",
  type: "amount",
  min: 0,
  max: 100_000,
  value: 12_000,
  default: 12_000,
};

test("montant : saisi en euros, envoyé en centimes", async () => {
  const user = userEvent.setup();
  tabs = [{ ...tabs[0], settings: [RENT] }];
  open();
  const rent = await screen.findByLabelText("Loyer habituel d'une salle (€)");
  expect(rent).toHaveValue("120,00");
  await user.clear(rent);
  await user.type(rent, "135,5");
  await user.click(screen.getByRole("button", { name: "Enregistrer" }));
  const dialog = within(await screen.findByRole("dialog"));
  expect(dialog.getByText(/^Après : 135,50/)).toBeInTheDocument();
  await user.type(dialog.getByLabelText(/^Raison/), "Nouveau tarif");
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  await waitFor(() =>
    expect(sent[0]?.body).toEqual({ values: { loyer_habituel_centimes: 13_550 }, reason: "Nouveau tarif" }),
  );
});

test("montant refusé : texte, trois décimales, négatif ou hors bornes", () => {
  for (const text of ["", "abc", "12,345", "-1", "1000,01"]) expect(parseDraft(RENT, text)).toHaveProperty("error");
  expect(parseDraft(RENT, "1 000 €")).toEqual({ value: 100_000 });
});

test("salles : ajouter sans raison, modifier avec une raison", async () => {
  const user = userEvent.setup();
  open();
  await user.click(await screen.findByRole("button", { name: "Ajouter une salle" }));
  let dialog = within(await screen.findByRole("dialog"));
  await user.click(dialog.getByRole("button", { name: "Ajouter la salle" }));
  expect(dialog.getByText("L'adresse est obligatoire.")).toBeInTheDocument();
  await user.type(dialog.getByLabelText(/^Nom/), "Nouvelle salle");
  await user.type(dialog.getByLabelText(/^Adresse/), "2 rue Fictive");
  await user.click(dialog.getByRole("button", { name: "Ajouter la salle" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

  await user.click(screen.getByRole("button", { name: "Modifier Salle fictive" }));
  dialog = within(await screen.findByRole("dialog"));
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  expect(dialog.getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  await user.type(dialog.getByLabelText(/^Raison/), "Raison fictive");
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  await waitFor(() =>
    expect(sent).toEqual([
      {
        url: "post /api/v1/lieux",
        body: { name: "Nouvelle salle", address: "2 rue Fictive", instructions: "" },
      },
      {
        url: "patch /api/v1/lieux/l1",
        body: { name: "Salle fictive", address: "1 rue Fictive", instructions: "", reason: "Raison fictive" },
      },
    ]),
  );
});

test("salles : supprimer si inutilisée, archiver ou remettre en service sinon", async () => {
  locations = [
    LOCATION,
    { ...LOCATION, id: "l2", name: "Utilisée", session_count: 3, event_count: 1 },
    { ...LOCATION, id: "l3", name: "Ancienne", session_count: 1, is_archived: true },
  ];
  const user = userEvent.setup();
  open();
  const act = async (button: string, submit: string, text: RegExp) => {
    await user.click(await screen.findByRole("button", { name: button }));
    const dialog = within(await screen.findByRole("dialog"));
    expect(dialog.getByText(text)).toBeInTheDocument();
    await user.type(dialog.getByLabelText(/^Raison/), "Raison fictive");
    await user.click(dialog.getByRole("button", { name: submit }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  };
  await act("Supprimer Salle fictive", "Supprimer", /définitive/);
  expect(screen.queryByRole("button", { name: "Supprimer Utilisée" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Supprimer Ancienne" })).not.toBeInTheDocument();
  expect(screen.getByText("Archivée")).toBeInTheDocument();
  await act("Archiver Utilisée", "Archiver", /utilisée par : 3 séances et 1 événement\./);
  await act("Remettre en service Ancienne", "Remettre en service", /de nouveau proposée/);
  expect(sent).toEqual([
    { url: "post /api/v1/lieux/l1/suppression", body: { reason: "Raison fictive" } },
    { url: "post /api/v1/lieux/l2/archivage", body: { archived: true, reason: "Raison fictive" } },
    { url: "post /api/v1/lieux/l3/archivage", body: { archived: false, reason: "Raison fictive" } },
  ]);
});

test("salles : lecture sans bouton, et rien sans droit sur les séances", async () => {
  rights = { ...RIGHTS, rights: [{ ...RIGHTS.rights[0], level: "read" }] };
  open();
  expect(await screen.findByText("Salle fictive")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /salle/i })).not.toBeInTheDocument();
});

test("un droit sur les commissions seulement ne montre pas les salles", async () => {
  rights = { ...RIGHTS, rights: [{ ...RIGHTS.rights[0], part: "commissions" }] };
  open();
  await screen.findByLabelText("Nombre de places par défaut");
  expect(screen.queryByRole("heading", { name: "Salles" })).not.toBeInTheDocument();
});

test("types de séance : renommer, désactiver et ajouter ; un type utilisé ne se supprime pas", async () => {
  const user = userEvent.setup();
  const value = [
    { value: "group", label: "Groupe fictif", active: true },
    { value: "conference", label: "Conférence fictive", active: true },
  ];
  const TYPES: Setting = {
    ...PLACES,
    key: "types_seance",
    label: "Types de séance",
    type: "list",
    max_length: 50,
    value,
    default: value,
  };
  tabs = [{ module: "seances", label: "Séances", settings: [TYPES] }];
  open();
  await user.click(await screen.findByRole("button", { name: "Ajouter" }));
  expect(screen.getByText("Chaque nom a de 1 à 50 caractères.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  await user.type(screen.getByLabelText("Nom 3"), "groupe FICTIF");
  expect(screen.getByText("Deux noms sont identiques.")).toBeInTheDocument();
  await user.clear(screen.getByLabelText("Nom 3"));
  await user.type(screen.getByLabelText("Nom 3"), "Débat fictif");
  await user.clear(screen.getByLabelText("Nom 1"));
  await user.type(screen.getByLabelText("Nom 1"), "Cercle fictif");
  await user.click(screen.getByLabelText("Proposé : Conférence fictive"));
  await user.click(screen.getByRole("button", { name: "Enregistrer" }));
  const dialog = within(await screen.findByRole("dialog"));
  expect(dialog.getByText("Avant : Groupe fictif, Conférence fictive")).toBeInTheDocument();
  expect(dialog.getByText("Après : Cercle fictif, Conférence fictive (désactivé), Débat fictif")).toBeInTheDocument();
  await user.type(dialog.getByLabelText(/Raison/), "Liste revue");
  refusal = { status: 409, code: "type_utilise", message: "Déjà utilisé : « X » (2 séances)." };
  await user.click(dialog.getByRole("button", { name: "Enregistrer" }));
  expect(await dialog.findByText(/Déjà utilisé : « X »/)).toBeInTheDocument();
  expect(sent[0]?.body).toEqual({
    values: {
      types_seance: [
        { value: "group", label: "Cercle fictif", active: true },
        { value: "conference", label: "Conférence fictive", active: false },
        { value: null, label: "Débat fictif", active: true },
      ],
    },
    reason: "Liste revue",
  });
});

test("mails d'accueil : documents en liens Drive et aperçu de la saisie en cours", async () => {
  const user = userEvent.setup();
  const mail = (key: string, change: Partial<Setting>): Setting => ({ ...MESSAGE, key, label: key, ...change });
  tabs = [
    {
      module: "integration",
      label: "Intégration",
      settings: [
        mail("mail_validation_objet", { value: "Bienvenue, [prénom]" }),
        mail("mail_validation_texte", { value: "Bonjour [prénom]", max_length: 5000 }),
        mail("mail_validation_documents", { type: "links", max_length: 100, value: [], default: [] }),
      ],
    },
  ];
  open();
  await user.click(await screen.findByRole("button", { name: /^Ajouter un document/ }));
  await user.type(screen.getByLabelText("Titre du document 1"), "Charte fictive");
  await user.type(screen.getByLabelText("Lien du document 1"), "https://example.test/charte");
  expect(screen.getByText("Chaque lien est un lien Google Drive, en https://.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Aperçu du mail de validation" })).not.toBeInTheDocument();
  await user.clear(screen.getByLabelText("Lien du document 1"));
  await user.type(screen.getByLabelText("Lien du document 1"), "https://drive.google.com/file/d/fictif");
  await user.click(screen.getByRole("button", { name: "Aperçu du mail de validation" }));
  const dialog = within(await screen.findByRole("dialog"));
  expect(dialog.getByText("Objet : Bienvenue, Camille")).toBeInTheDocument();
  expect(dialog.getByTitle("Aperçu du mail")).toHaveAttribute("sandbox", "");
  expect(sent).toEqual([
    {
      url: "/api/v1/mails-accueil/apercu",
      body: {
        subject: "Bienvenue, [prénom]",
        body: "Bonjour [prénom]",
        documents: [{ title: "Charte fictive", url: "https://drive.google.com/file/d/fictif" }],
      },
    },
  ]);
  // Le mail n°2 n'est pas dans cet onglet : pas de bouton.
  expect(screen.queryByRole("button", { name: "Aperçu du mail des premiers pas" })).not.toBeInTheDocument();
});
