import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { Member, MemberDetail } from "@/modules/secretariat/api";
import type { MyRights } from "@/modules/socle/api";

/** Écran Membres (EB-020) et fiche (EB-021), statut (EB-022), avec une API simulée. Personnes et commissions fictives. */

const me = (part: string): MyRights => ({
  user_id: "u0",
  email: "fictif.a@manssuetude.com",
  is_admin: false,
  rights: [{ module: "secretariat", part, level: "read", commission_id: null }],
  navigation: ["accueil", "plus"],
  settings_tabs: [],
});
const MEMBER: Member = {
  id: "m1",
  first_name: "Fictive",
  last_name: "Alpha",
  avatar_url: null,
  status: "active",
  member_since: "2026-01-15T10:00:00Z",
  is_admin: true,
  commissions: [{ id: "c1", name: "Commission fictive", role: "leader" }],
};

const DETAIL: MemberDetail = {
  ...MEMBER,
  former_commissions: [
    {
      id: "l1",
      commission_id: "c2",
      name: "Ancienne fictive",
      role: "vice",
      joined_at: "2026-02-01T10:00:00Z",
      left_at: "2026-03-01T10:00:00Z",
    },
  ],
  contact: {
    email: "fictive@example.test",
    personal_email: null,
    phone: "0600000000",
    address: "1 rue Fictive",
    postal_code: "00000",
    city: "Ville",
  },
  suspensions: null,
};

const realAdapter = apiClient.defaults.adapter;
let answers: Record<string, unknown>;
let writes: { path: string; body: unknown }[];
let reads: { path: string; params: unknown }[];

beforeEach(() => {
  reads = [];
  writes = [];
  answers = {
    "/me/droits": me("membres"),
    "/me/notifications": { items: [], unread_count: 0 },
    "/membres": {
      items: [
        MEMBER,
        { ...MEMBER, id: "m2", last_name: "Bêta", status: "suspended", is_admin: false, commissions: [] },
      ],
      total: 30,
      page: 1,
      page_size: 25,
    },
    "/membres/m1": DETAIL,
    "/membres/export": new Blob(["fictif"]),
  };
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const path = (config.url ?? "").replace("/api/v1", "");
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: { "content-disposition": 'attachment; filename="membres-2026-12-30.xlsx"' },
      config,
    });
    if (config.method !== "get") {
      writes.push({ path, body: JSON.parse(String(config.data)) as unknown });
      return reply(204, "");
    }
    reads.push({ path, params: config.params });
    if (path in answers) return reply(200, answers[path]);
    throw new AxiosError("refus", "ERR_BAD_REQUEST", config, null, reply(404, { code: "introuvable", message: "" }));
  };
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
  vi.restoreAllMocks();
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
const listReads = () => reads.filter((read) => read.path === "/membres").map((read) => read.params);

test("liste : statut, commissions et administrateur", async () => {
  open("/membres");
  const table = within(await screen.findByTestId("membres-table"));
  expect(table.getByText("Fictive Alpha")).toBeInTheDocument();
  expect(table.getByText("Commission fictive (responsable)")).toBeInTheDocument();
  expect(table.getByText("Administrateur")).toBeInTheDocument();
  expect(table.getByText("Suspendu")).toBeInTheDocument();
  expect(screen.getByText("30 membres")).toBeInTheDocument();
});

test("recherche, filtre et tri sont demandés à l'API et ramènent à la première page", async () => {
  open("/membres");
  await userEvent.click(await screen.findByRole("button", { name: "Page suivante" }));
  await waitFor(() => expect(listReads().at(-1)).toEqual({ q: "", filtre: "tous", ordre: "asc", page: 2 }));
  await userEvent.selectOptions(screen.getByLabelText("Afficher"), "suspendus");
  await userEvent.selectOptions(screen.getByLabelText("Trier par nom"), "desc");
  await userEvent.type(screen.getByLabelText("Rechercher par nom"), "alp");
  await waitFor(() => expect(listReads().at(-1)).toEqual({ q: "alp", filtre: "suspendus", ordre: "desc", page: 1 }));
});

test("export : même recherche et même filtre que l'écran", async () => {
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  URL.createObjectURL = vi.fn(() => "blob:fictif");
  URL.revokeObjectURL = vi.fn();
  open("/membres");
  await userEvent.selectOptions(await screen.findByLabelText("Afficher"), "actifs");
  await userEvent.click(screen.getByRole("button", { name: "Exporter en Excel" }));
  await waitFor(() => expect(click).toHaveBeenCalledTimes(1));
  expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe("membres-2026-12-30.xlsx");
  expect(reads.find((read) => read.path === "/membres/export")?.params).toEqual({
    q: "",
    filtre: "actifs",
    ordre: "asc",
  });
});

test("sans lecture des membres : page refusée, sans appel à l'API", async () => {
  answers["/me/droits"] = me("documents");
  open("/membres");
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(listReads()).toEqual([]);
});

test("un clic sur un nom ouvre la fiche, coordonnées en lecture seule", async () => {
  open("/membres");
  // Le nom est rendu deux fois : tableau et cartes du téléphone.
  await userEvent.click((await screen.findAllByRole("link", { name: "Fictive Alpha" }))[0]!);
  expect(await screen.findByRole("heading", { name: "Fictive Alpha" })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "Profil" })).toBeInTheDocument();
  const page = within(screen.getByRole("main"));
  expect(page.getByText("0600000000")).toBeInTheDocument();
  expect(page.getByText("1 rue Fictive, 00000 Ville")).toBeInTheDocument();
  expect(page.getByText(/Ancienne fictive, Vice-responsable/)).toBeInTheDocument();
  expect(page.queryByRole("textbox")).not.toBeInTheDocument();
  expect(page.queryByRole("button")).not.toBeInTheDocument();
});

test("fiche sans droit sur les coordonnées", async () => {
  answers["/membres/m1"] = { ...DETAIL, contact: null };
  open("/membres/m1");
  await screen.findByRole("heading", { name: "Fictive Alpha" });
  expect(screen.queryByText("Coordonnées")).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Changer ses rôles, voir son historique" })).not.toBeInTheDocument();
});

test("fiche inconnue", async () => {
  open("/membres/m9");
  expect(await screen.findByRole("heading", { name: /introuvable/i })).toBeInTheDocument();
});

test("suspendre : date et raison obligatoires", async () => {
  answers["/membres/m1"] = { ...DETAIL, suspensions: [] };
  open("/membres/m1");
  await userEvent.click(await screen.findByRole("button", { name: "Suspendre" }));
  const dialog = within(screen.getByRole("dialog"));
  await userEvent.clear(dialog.getByLabelText(/Date de la suspension/));
  await userEvent.click(dialog.getByRole("button", { name: "Suspendre" }));
  expect(dialog.getByText("Indique la date de la suspension.")).toBeInTheDocument();
  expect(dialog.getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(writes).toEqual([]);

  await userEvent.type(dialog.getByLabelText(/Date de la suspension/), "2026-01-15");
  await userEvent.type(dialog.getByLabelText(/Raison/), "Raison fictive");
  await userEvent.click(dialog.getByRole("button", { name: "Suspendre" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(writes).toEqual([
    { path: "/membres/m1/suspension", body: { starts_on: "2026-01-15", reason: "Raison fictive" } },
  ]);
});

test("réactiver un membre suspendu, avec l'historique", async () => {
  const suspension = {
    id: "s1",
    starts_on: "2026-01-15",
    reason: "Absence fictive",
    suspended_by: "Fictif Auteur",
    created_at: "2026-01-15T10:00:00Z",
    ended_at: null,
    end_reason: null,
    ended_by: null,
  };
  answers["/membres/m1"] = { ...DETAIL, status: "suspended", suspensions: [suspension] };
  open("/membres/m1");
  expect(await screen.findByText("Raison : Absence fictive")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Réactiver" }));
  const dialog = within(screen.getByRole("dialog"));
  await userEvent.type(dialog.getByLabelText(/Raison/), "Retour fictif");
  await userEvent.click(dialog.getByRole("button", { name: "Réactiver" }));
  await waitFor(() =>
    expect(writes).toEqual([{ path: "/membres/m1/reactivation", body: { reason: "Retour fictif" } }]),
  );
});
