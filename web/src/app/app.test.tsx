import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { NAVIGATION } from "@/app/navigation";
import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { MyNotifications, MyRights } from "@/modules/socle/api";

/** Structure de l'app (EB-014), avec une API simulée. Personnes fictives. */

type Right = MyRights["rights"][number];
const right = (module: string, part: string, level: Right["level"] = "read"): Right => ({
  module,
  part,
  level,
  commission_id: null,
});

// Lecture de base des responsables (décision 0014).
const BASE = [
  right("seances", "seances"),
  right("seances", "commissions"),
  right("secretariat", "membres"),
  right("secretariat", "comptes_rendus_bureau"),
  right("engagement", "indicateurs"),
  right("annonces", "association"),
];
const person = (rights: Right[], navigation: MyRights["navigation"], is_admin = false): MyRights => ({
  user_id: "00000000-0000-4000-8000-00000000000a",
  email: "fictif.a@manssuetude.com",
  is_admin,
  rights,
  navigation,
  // La lecture des séances, commune aux responsables, montre l'onglet Séances.
  settings_tabs: is_admin ? ["general", "seances"] : ["seances"],
});
const TREASURER = person(
  [...BASE, right("tresorerie", "operations", "write")],
  ["accueil", "seances", "membres", "tresorerie", "plus"],
);
const INTEGRATION = person(
  [...BASE, right("integration", "invitations", "write")],
  ["accueil", "seances", "membres", "plus"],
);

const realAdapter = apiClient.defaults.adapter;
let answers: Record<string, unknown>;
let gates: Record<string, Promise<void>>;
let requests: InternalAxiosRequestConfig[];

beforeEach(() => {
  requests = [];
  gates = {};
  answers = { "/api/v1/me/notifications": { items: [], unread_count: 0 } satisfies MyNotifications };
  const adapter: AxiosAdapter = async (config) => {
    requests.push(config);
    await gates[config.url ?? ""];
    const data = answers[config.url ?? ""];
    const response: AxiosResponse = {
      data: data ?? { code: "non_connecte", message: "Connexion requise." },
      status: data ? 200 : 401,
      statusText: "",
      headers: {},
      config,
    };
    return data
      ? Promise.resolve(response)
      : Promise.reject(new AxiosError("refus", "ERR_BAD_REQUEST", config, null, response));
  };
  apiClient.defaults.adapter = adapter;
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
});

function open(path: string, rights?: MyRights) {
  if (rights) {
    answers["/api/v1/me/droits"] = rights;
  }
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Router />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const linksOf = async (name: string) =>
  within(await screen.findByRole("navigation", { name }))
    .getAllByRole("link")
    .map((link) => link.textContent);

test("menu et barre du bas de la trésorerie", async () => {
  open("/", TREASURER);
  expect(await linksOf("Menu principal")).toEqual([
    "Accueil",
    "Séances",
    "Commissions",
    "Membres",
    "Secrétariat",
    "Annonces",
    "Trésorerie",
    "Engagement",
    "Paramètres",
  ]);
  expect(await linksOf("Barre du bas")).toEqual(["Accueil", "Séances", "Membres", "Trésorerie", "Plus"]);
});

test("menu et barre du bas de l'intégration", async () => {
  open("/", INTEGRATION);
  expect(await linksOf("Menu principal")).toEqual([
    "Accueil",
    "Séances",
    "Commissions",
    "Membres",
    "Intégration",
    "Secrétariat",
    "Annonces",
    "Engagement",
    "Paramètres",
  ]);
  expect(await linksOf("Barre du bas")).toEqual(["Accueil", "Séances", "Membres", "Plus"]);
});

test("l'admin voit toutes les entrées", async () => {
  open("/", person([], ["accueil", "seances", "membres", "tresorerie", "plus"], true));
  expect(await linksOf("Menu principal")).toEqual(NAVIGATION.map((entry) => entry.label));
});

test("« Plus » montre les entrées absentes de la barre du bas, et la déconnexion", async () => {
  open("/plus", INTEGRATION);
  const main = within(await screen.findByRole("main"));
  expect(main.getAllByRole("link").map((link) => link.textContent)).toEqual([
    "Commissions",
    "Intégration",
    "Secrétariat",
    "Annonces",
    "Engagement",
    "Paramètres",
  ]);
  expect(main.getByRole("button", { name: "Se déconnecter" })).toBeInTheDocument();
});

test("page d'un module sans le droit : accès refusé", async () => {
  open("/tresorerie", INTEGRATION);
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(screen.queryByText("Bientôt")).not.toBeInTheDocument();
});

test("un droit de niveau « none » n'ouvre pas la page", async () => {
  open("/projets", person([right("projets", "actions", "none")], ["accueil", "plus"]));
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
});

test("module pas encore construit, avec le droit : bientôt", async () => {
  open("/tresorerie", TREASURER);
  expect(await screen.findByRole("heading", { name: "Trésorerie" })).toBeInTheDocument();
  expect(screen.getByText("Bientôt")).toBeInTheDocument();
});

test("sans session : écran de connexion", async () => {
  open("/tresorerie");
  expect(await screen.findByLabelText("Adresse Manssuétude")).toBeInTheDocument();
});

test("un Trésorier ne voit que la Trésorerie", async () => {
  open("/membres", person([right("tresorerie", "operations", "write")], ["accueil", "tresorerie", "plus"]));
  expect(await linksOf("Menu principal")).toEqual(["Accueil", "Trésorerie", "Paramètres"]);
  expect(screen.queryByRole("searchbox", { name: "Rechercher un membre" })).not.toBeInTheDocument();
});

test("simulations et demandes de budget seules : pas de menu Trésorerie", async () => {
  const budget = [right("tresorerie", "simulations", "write"), right("tresorerie", "demandes_budget", "write")];
  open("/tresorerie", person([...BASE, ...budget], ["accueil", "seances", "membres", "plus"]));
  expect(await linksOf("Menu principal")).not.toContain("Trésorerie");
  expect(screen.getByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
});

test("cloche vide, puis avec une notification non lue", async () => {
  open("/", TREASURER);
  await userEvent.click(await screen.findByRole("button", { name: "Notifications" }));
  expect(await screen.findByText("Aucune notification")).toBeInTheDocument();
  await userEvent.keyboard("{Escape}");
  expect(screen.queryByText("Aucune notification")).not.toBeInTheDocument();
});

test("recherche : un seul appel après la frappe, nom et commissions affichés", async () => {
  answers["/api/v1/membres/recherche"] = {
    items: [
      { id: "m1", first_name: "Fictive", last_name: "Éloïse", avatar_url: null, commissions: ["Commission fictive"] },
    ],
  };
  open("/", TREASURER);
  await userEvent.type(await screen.findByRole("searchbox", { name: "Rechercher un membre" }), "elo");
  expect(await screen.findByText("Fictive Éloïse")).toBeInTheDocument();
  expect(screen.getByText("Commission fictive")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Fictive Éloïse/ })).toHaveAttribute("href", "/membres/m1");
  const searches = requests.filter((config) => config.url === "/api/v1/membres/recherche");
  expect(searches.map((config) => config.params)).toEqual([{ q: "elo" }]);
});

test("le trésorier a le menu du pilotage, sans les membres ni les séances", async () => {
  const treasurer = person(
    [
      right("tresorerie", "operations", "write"),
      right("pilotage", "sante_em"),
      right("pilotage", "bilan_mensuel"),
      right("engagement", "indicateurs"),
    ],
    ["accueil", "tresorerie", "plus"],
  );
  open("/pilotage", { ...treasurer, settings_tabs: [] });
  expect(await linksOf("Menu principal")).toEqual(["Accueil", "Trésorerie", "Pilotage", "Engagement"]);
  expect(screen.getByRole("heading", { name: "Pilotage" })).toBeInTheDocument();
});

test("sans lecture des membres, pas de champ de recherche", async () => {
  open("/", person([right("tresorerie", "operations")], ["accueil", "tresorerie", "plus"]));
  await screen.findByRole("navigation", { name: "Menu principal" });
  expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
});

test("la déconnexion ramène à l'écran de connexion", async () => {
  answers["/api/v1/deconnexion"] = "ok";
  open("/", TREASURER);
  const header = within(await screen.findByRole("banner"));
  await userEvent.click(header.getByRole("button", { name: "Se déconnecter" }));
  await waitFor(() => expect(screen.getByLabelText("Adresse Manssuétude")).toBeInTheDocument());
});

// -- Outils de dev (EB-019) ---------------------------------------------------------------------------

const ADMIN = person([], ["accueil", "seances", "membres", "tresorerie", "plus"], true);
const RUN_BUTTON = { name: "Lancer les tâches du jour" };

test("outils de dev : absents pour un non-admin, page refusée", async () => {
  open("/dev/outils", TREASURER);
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(screen.queryByRole("button", RUN_BUTTON)).not.toBeInTheDocument();
  expect(await linksOf("Menu principal")).not.toContain("Outils de dev");
});

test("outils de dev : bouton désactivé pendant l'appel, puis résultat affiché", async () => {
  let release = () => {};
  gates["/api/v1/cron/run"] = new Promise((resolve) => (release = resolve));
  answers["/api/v1/cron/run"] = {
    run_id: "r1",
    trigger: "manuel",
    run_day: "2026-12-30",
    tasks: [
      { name: "test_journal", status: "succeeded", result: { lignes: 1 }, error_type: null },
      { name: "sessions_expirees", status: "failed", result: null, error_type: "OperationalError" },
    ],
  };
  open("/dev/outils", ADMIN);
  const button = await screen.findByRole("button", RUN_BUTTON);
  await userEvent.click(button);
  expect(button).toBeDisabled();
  expect(screen.getByText("Tâches en cours…")).toBeInTheDocument();
  await userEvent.click(button);
  release();
  expect(await screen.findByRole("alert")).toHaveTextContent(
    /Lancées : 2\. Réussies : 1\. En erreur : 1\. Durée : \d+,\d s\./,
  );
  const tasks = within(screen.getByRole("list", { name: "Détail des tâches" }));
  expect(tasks.getByText("lignes : 1")).toBeInTheDocument();
  expect(tasks.getByText("OperationalError")).toBeInTheDocument();
  expect(button).toBeEnabled();
  expect(requests.filter((config) => config.url === "/api/v1/cron/run")).toHaveLength(1);
});

test("outils de dev : erreur affichée si l'API échoue", async () => {
  open("/dev/outils", ADMIN);
  await userEvent.click(await screen.findByRole("button", RUN_BUTTON));
  expect(await screen.findByRole("alert")).toHaveTextContent("Les tâches n'ont pas pu être lancées");
  expect(screen.getByRole("button", RUN_BUTTON)).toBeEnabled();
});
