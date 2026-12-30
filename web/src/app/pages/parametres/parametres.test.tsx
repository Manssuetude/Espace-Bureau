import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { parseDraft } from "@/app/pages/parametres/values";
import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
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

const realAdapter = apiClient.defaults.adapter;
let rights: MyRights;
let tabs: SettingsTab[];
let sent: { url?: string; body: unknown }[];
let refusal: { status: number; code: string; message: string } | null;

beforeEach(() => {
  rights = RIGHTS;
  tabs = [{ module: "seances", label: "Séances", settings: [PLACES, MESSAGE] }];
  sent = [];
  refusal = null;
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: {},
      config,
    });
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
