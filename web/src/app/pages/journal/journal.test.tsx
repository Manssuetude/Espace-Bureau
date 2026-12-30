import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { MyRights } from "@/modules/socle/api";
import type { JournalDetail, JournalLine, JournalOptions } from "@/modules/socle/journal";

/** Journal d'audit (EB-012), avec une API simulée. Personnes fictives. */

const PERSON = "00000000-0000-4000-8000-00000000000b";
const ADMIN: MyRights = {
  user_id: "00000000-0000-4000-8000-00000000000a",
  email: "fictif.a@manssuetude.com",
  is_admin: true,
  rights: [],
  navigation: ["accueil", "seances", "membres", "tresorerie", "plus"],
  settings_tabs: ["general", "seances"],
};
const NOT_ADMIN: MyRights = {
  ...ADMIN,
  is_admin: false,
  rights: [{ module: "socle", part: "roles", level: "write", commission_id: null }],
};
const ASSIGNED: JournalLine = {
  id: 12,
  at: "2026-12-30T09:00:00Z",
  author: { user_id: ADMIN.user_id, name: "Fictif Admin" },
  app: "eb",
  action: "insert",
  module: "Rôles et accès",
  table: "Attributions de rôles",
  title: "Rôle attribué",
  subject: "Trésorier",
  target: { user_id: PERSON, name: "Fictive Éloïse" },
  reason: "Prise de fonction",
};
const BY_EM: JournalLine = {
  ...ASSIGNED,
  id: 11,
  author: null,
  app: null,
  action: "update",
  module: "Membres",
  table: "Fiches des membres",
  title: "Fiche modifiée",
  subject: null,
  reason: null,
};
const OPTIONS: JournalOptions = {
  modules: [
    { value: "roles", label: "Rôles et accès" },
    { value: "membres", label: "Membres" },
  ],
  tables: [
    { value: "bureau.roles", label: "Rôles", module: "roles" },
    { value: "public.users", label: "Fiches des membres", module: "membres" },
  ],
  actions: [{ value: "update", label: "Modification" }],
};
const DETAIL: JournalDetail = {
  ...BY_EM,
  fields: [
    { label: "Nom", before: "Ancien", after: "Nouveau", masked: false },
    { label: "Téléphone", before: "Renseigné", after: "Modifié", masked: true },
  ],
};

const realAdapter = apiClient.defaults.adapter;
let rights: MyRights;
let lists: Record<string, unknown>[];
let paths: string[];
let failing: Set<string>;

beforeEach(() => {
  rights = ADMIN;
  lists = [];
  paths = [];
  failing = new Set();
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const path = (config.url ?? "").replace("/api/v1", "");
    const params = Object.fromEntries(
      Object.entries((config.params ?? {}) as Record<string, unknown>).filter(([, value]) => value !== undefined),
    );
    paths.push(path);
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: {},
      config,
    });
    if (failing.has(path)) {
      const data = { code: "erreur", message: "Panne fictive." };
      throw new AxiosError("panne", "ERR_BAD_RESPONSE", config, null, reply(500, data));
    }
    if (path === "/journal") {
      lists.push(params);
      return reply(200, {
        items: params.before ? [BY_EM] : [ASSIGNED],
        next: params.before ? null : 12,
        person: params.person ? ASSIGNED.target : null,
        author: null,
        role: params.role ? "Trésorier" : null,
      });
    }
    const answers: Record<string, unknown> = {
      "/me/droits": rights,
      "/me/notifications": { items: [], unread_count: 0 },
      "/journal/filtres": OPTIONS,
      "/journal/personnes": {
        items: [{ id: PERSON, first_name: "Fictive", last_name: "Éloïse", note: "Suspendu" }],
      },
      "/journal/11": DETAIL,
      "/journal/12": {
        ...ASSIGNED,
        fields: [{ label: "Rôle", before: null, after: "Trésorier", masked: false }],
      },
    };
    return reply(200, answers[path]);
  };
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
});

const Address = () => <output data-testid="adresse">{useLocation().search}</output>;

function open(path = "/journal") {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Router />
        <Address />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
const table = async () => within(await screen.findByTestId("journal-table"));
const lastList = () => lists[lists.length - 1];

test("refusé à un non-admin, même avec socle.roles, sans appel au journal", async () => {
  rights = NOT_ADMIN;
  open();
  expect(await screen.findByText("Accès refusé")).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Journal" })).not.toBeInTheDocument();
  expect(paths.filter((path) => path.startsWith("/journal"))).toEqual([]);
});

test("liste, puis suite avec « Voir plus » ; auteur absent annoncé", async () => {
  open();
  const rows = await table();
  expect(rows.getByText("Rôle attribué : Trésorier")).toBeInTheDocument();
  expect(rows.getByText("Fictif Admin")).toBeInTheDocument();
  expect(rows.getByText("Prise de fonction")).toBeInTheDocument();
  expect(lists).toEqual([{}]);

  await userEvent.click(screen.getByRole("button", { name: "Voir plus" }));
  expect(await rows.findByText("Auteur non renseigné")).toBeInTheDocument();
  expect(rows.getByText("Rôle attribué : Trésorier")).toBeInTheDocument();
  expect(lastList()).toEqual({ before: 12 });
  expect(screen.queryByRole("button", { name: "Voir plus" })).not.toBeInTheDocument();
});

test("lien depuis une fiche : filtre par personne, son nom, puis retrait", async () => {
  open(`/journal?personne=${PERSON}`);
  const filter = within(await screen.findByRole("group", { name: "Personne" }));
  expect(await filter.findByText("Fictive Éloïse")).toBeInTheDocument();
  expect(lists).toEqual([{ person: PERSON }]);
  await userEvent.click(filter.getByRole("button", { name: "Retirer le filtre Personne" }));
  await waitFor(() => expect(lastList()).toEqual({}));
  expect(screen.getByTestId("adresse")).toBeEmptyDOMElement();
});

test("choisir une personne, suspendue comprise", async () => {
  open();
  const filter = within(await screen.findByRole("group", { name: "Personne" }));
  await userEvent.click(filter.getByRole("button", { name: "Choisir" }));
  await userEvent.type(screen.getByLabelText("Nom de la personne"), "elo");
  await userEvent.click(await screen.findByRole("button", { name: /Fictive Éloïse.*Suspendu/ }));
  await waitFor(() => expect(lastList()).toEqual({ person: PERSON }));
  expect(paths).not.toContain("/membres/recherche");
});

test("filtres envoyés à l'API et gardés dans l'adresse", async () => {
  open();
  await screen.findByRole("option", { name: "Membres" });
  await userEvent.selectOptions(screen.getByLabelText("Module"), "roles");
  expect(screen.queryByRole("option", { name: "Fiches des membres" })).not.toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Table"), "bureau.roles");
  await userEvent.selectOptions(screen.getByLabelText("Action"), "update");
  fireEvent.change(screen.getByLabelText("Du"), { target: { value: "2026-12-01" } });
  fireEvent.change(screen.getByLabelText("Au"), { target: { value: "2026-12-30" } });
  await userEvent.click(screen.getByLabelText("Afficher les connexions et les tâches automatiques"));
  await waitFor(() =>
    expect(lastList()).toEqual({
      module: "roles",
      table: "bureau.roles",
      action: "update",
      first_day: "2026-12-01",
      last_day: "2026-12-30",
      automatic: "true",
    }),
  );
  expect(screen.getByTestId("adresse")).toHaveTextContent("module=roles");
  expect(screen.getByRole("button", { name: "Filtres (6)" })).toBeInTheDocument();

  // Une table n'a de sens que dans son module.
  await userEvent.selectOptions(screen.getByLabelText("Module"), "membres");
  await waitFor(() => expect(lastList()).not.toHaveProperty("table"));
  await userEvent.click(screen.getByRole("button", { name: "Effacer les filtres" }));
  await waitFor(() => expect(lastList()).toEqual({}));
});

test("détail d'une modification : avant, après, valeur masquée signalée", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Voir plus" }));
  await userEvent.click(await (await table()).findByRole("button", { name: "Voir le détail : Fiche modifiée" }));
  const dialog = within(await screen.findByRole("dialog"));
  const [name, phone] = within(await dialog.findByRole("list", { name: "Champs" })).getAllByRole("listitem");
  expect(name).toHaveTextContent("NomAvantAncienAprèsNouveau");
  expect(phone).toHaveTextContent("TéléphoneAvantRenseignéAprèsModifié");
  expect(dialog.getByText(/italique sont masquées/)).toBeInTheDocument();
  expect(dialog.getByText("Auteur non renseigné")).toBeInTheDocument();
});

test("détail d'une création : une seule valeur par champ", async () => {
  open();
  await userEvent.click(await (await table()).findByRole("button", { name: /Voir le détail/ }));
  const list = await within(await screen.findByRole("dialog")).findByRole("list", { name: "Champs" });
  expect(list).toHaveTextContent(/^RôleTrésorier$/);
});

test("erreurs affichées : liste, puis détail", async () => {
  failing.add("/journal");
  open();
  expect(await screen.findByText("Panne fictive.")).toBeInTheDocument();
  failing.delete("/journal");
  failing.add("/journal/12");
  await userEvent.click(screen.getByRole("button", { name: /Réessayer/ }));
  await userEvent.click(await (await table()).findByRole("button", { name: /Voir le détail/ }));
  expect(await within(screen.getByRole("dialog")).findByText("Panne fictive.")).toBeInTheDocument();
});
