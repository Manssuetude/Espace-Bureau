import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { todayInParis } from "@/app/pages/roles/labels";
import { addMonths, monthLabel, weeksOf } from "@/app/pages/seances/month";
import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { SessionDetail, SessionSummary, SessionForm } from "@/modules/seances/seances";
import type { MyRights } from "@/modules/socle/api";

/** Écran Séances (EB-025), avec une API simulée. Personnes et séances fictives. */

const me = (level: "read" | "write", part = "seances"): MyRights => ({
  user_id: "u0",
  email: "fictif.a@manssuetude.com",
  is_admin: false,
  rights: [{ module: "seances", part, level, commission_id: null }],
  navigation: ["accueil", "seances", "plus"],
  settings_tabs: [],
});

const SUMMARY: SessionSummary = {
  id: "s1",
  title: "Séance fictive",
  theme: "Thème fictif",
  type: "group",
  type_label: "Séance de groupe",
  date: todayInParis(),
  start_time: "18:30:00",
  end_time: "20:30:00",
  is_online: false,
  location_id: "l1",
  location_name: "Salle fictive",
  max_participants: 30,
  status: "upcoming",
  registered_count: 2,
};
const CANCELLED: SessionSummary = { ...SUMMARY, id: "s2", title: "Séance annulée", status: "cancelled" };
const DETAIL: SessionDetail = {
  ...SUMMARY,
  description: "Description fictive",
  location_address: "1 rue Fictive",
  location_instructions: null,
  member_count: 1,
  guest_count: 1,
  cancellation: null,
  permissions: { edit: true },
};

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
    "/me/droits": me("write"),
    "/me/notifications": { items: [], unread_count: 0 },
    "/seances": [SUMMARY, CANCELLED],
    "/seances/s1": DETAIL,
    "/seances/formulaire": {
      default_places: 42,
      locations: [{ id: "l1", name: "Salle fictive" }],
      types: [
        { value: "group", label: "Séance de groupe" },
        { value: "atelier", label: "Atelier fictif" },
      ],
    },
  };
  apiClient.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const path = (config.url ?? "").replace("/api/v1", "");
    const reply = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: { "content-disposition": 'attachment; filename="inscrits-2026-12-31.xlsx"' },
      config,
    });
    const refuse = (status: number, data: unknown) =>
      new AxiosError("refus", "ERR_BAD_REQUEST", config, null, reply(status, data));
    if (config.method !== "get") {
      writes.push({ call: `${config.method} ${path}`, body: JSON.parse(String(config.data)) });
      if (refusal) throw refuse(409, refusal);
      return path === "/seances" ? reply(201, { id: "s1" }) : reply(204, "");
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
const click = async (name: string) => userEvent.click(await screen.findByRole("button", { name }));
const dialog = () => within(screen.getByRole("dialog"));
const submit = (name: string) => userEvent.click(dialog().getByRole("button", { name }));
const fill = async (label: RegExp, value: string) => {
  const field = await dialog().findByLabelText(label);
  await userEvent.clear(field);
  await userEvent.type(field, value);
};

test("sans droit sur les séances : page refusée, sans appel à l'API", async () => {
  answers["/me/droits"] = me("write", "commissions");
  open("/seances");
  expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
  expect(reads.filter((read) => read.startsWith("/seances"))).toEqual([]);
});

test("liste : inscrits, salle et état, sans création pour une simple lecture", async () => {
  answers["/me/droits"] = me("read");
  open("/seances");
  const table = within(await screen.findByTestId("seances-table"));
  const row = within(table.getByRole("link", { name: "Séance fictive" }).closest("tr")!);
  expect(row.getByText("2 / 30")).toBeInTheDocument();
  expect(row.getByText("Salle fictive")).toBeInTheDocument();
  expect(row.getByText("À venir")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Nouvelle séance" })).not.toBeInTheDocument();
});

test("calendrier : le mois en cours, puis un mois vide", async () => {
  open("/seances");
  await screen.findByTestId("seances-table");
  await userEvent.click(screen.getByRole("tab", { name: "Calendrier" }));
  const calendar = within(screen.getByTestId("calendrier"));
  expect(calendar.getByRole("link", { name: "18:30 Séance fictive" })).toHaveAttribute("href", "/seances/s1");
  expect(calendar.getByRole("link", { name: "18:30 Séance annulée (annulée)" })).toBeInTheDocument();
  await click("Mois suivant");
  expect(screen.getByText("Aucune séance ce mois-ci.")).toBeInTheDocument();
  await click("Aujourd'hui");
  expect(calendar.getByRole("link", { name: "18:30 Séance fictive" })).toBeInTheDocument();
});

test("mois : semaines du lundi au dimanche, changement d'année", () => {
  expect(addMonths("2026-12", 1)).toBe("2027-01");
  expect(addMonths("2027-01", -1)).toBe("2026-12");
  expect(monthLabel("2027-02")).toBe("Février 2027");
  // Février 2027 commence un lundi et tient en quatre semaines.
  expect(weeksOf("2027-02")).toHaveLength(4);
  expect(weeksOf("2027-02")[0]?.[0]).toBe("2027-02-01");
  // Août 2027 commence un dimanche.
  expect(weeksOf("2027-08")[0]).toEqual([null, null, null, null, null, null, "2027-08-01"]);
  expect(weeksOf("2027-08").flat().filter(Boolean)).toHaveLength(31);
});

test("création : champs obligatoires, places par défaut du paramètre, sans raison", async () => {
  open("/seances");
  await click("Nouvelle séance");
  expect(await dialog().findByLabelText(/^Nombre de places/)).toHaveValue(42);
  expect(dialog().queryByLabelText(/^Raison/)).not.toBeInTheDocument();
  await submit("Créer la séance");
  expect(dialog().getByText("Le titre est obligatoire.")).toBeInTheDocument();
  expect(dialog().getByText("Le thème est obligatoire.")).toBeInTheDocument();
  expect(dialog().getByText("La description du thème est obligatoire.")).toBeInTheDocument();
  expect(dialog().getByText("La date est obligatoire.")).toBeInTheDocument();
  expect(writes).toEqual([]);

  await fill(/^Titre/, "Nouvelle");
  await fill(/^Thème/, "Thème neuf");
  await fill(/^Description du thème/, "De quoi on parle");
  await userEvent.selectOptions(dialog().getByLabelText(/^Type/), "Atelier fictif");
  await fill(/^Date/, "2099-02-01");
  await fill(/^Début/, "18:30");
  await fill(/^Fin/, "18:00");
  await submit("Créer la séance");
  expect(dialog().getByText("La fin doit être après le début.")).toBeInTheDocument();
  await fill(/^Fin/, "20:00");
  await userEvent.selectOptions(dialog().getByLabelText("Salle"), "Salle fictive");
  await submit("Créer la séance");
  await waitFor(() =>
    expect(writes).toEqual([
      {
        call: "post /seances",
        body: {
          title: "Nouvelle",
          new_theme: { title: "Thème neuf", description: "De quoi on parle" },
          description: "",
          type: "atelier",
          date: "2099-02-01",
          start_time: "18:30",
          end_time: "20:00",
          is_online: false,
          location_id: "l1",
          max_participants: 42,
        },
      },
    ]),
  );
  expect(await screen.findByRole("heading", { name: /Séance fictive/ })).toBeInTheDocument();
});

test("modification : un type retiré reste choisi, le thème reste affiché sans être redemandé", async () => {
  answers["/seances/s1"] = { ...DETAIL, type: "individual", type_label: "Ancien type (individual)" };
  open("/seances/s1");
  expect(await screen.findByText("Ancien type (individual)")).toBeInTheDocument();
  expect(screen.getByText("Thème fictif")).toBeInTheDocument();
  await click("Modifier");
  expect(await dialog().findByLabelText(/^Type/)).toHaveValue("individual");
  expect(dialog().getByLabelText("Thème")).toHaveValue("Thème fictif");
  expect(dialog().queryByLabelText(/^Description du thème/)).not.toBeInTheDocument();
});

test("modification : une salle archivée depuis reste choisie", async () => {
  answers["/seances/formulaire"] = { ...(answers["/seances/formulaire"] as SessionForm), locations: [] };
  open("/seances/s1");
  await click("Modifier");
  const room = await dialog().findByLabelText("Salle");
  expect(room).toHaveValue("l1");
  expect(room).toHaveDisplayValue("Salle fictive (archivée)");
});

test("modification : raison obligatoire, pas moins de places que d'inscrits, refus de l'API affiché", async () => {
  open("/seances/s1");
  await click("Modifier");
  await fill(/^Nombre de places/, "1");
  await submit("Enregistrer");
  expect(dialog().getByText("Indique un nombre de 2 à 200.")).toBeInTheDocument();
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(writes).toEqual([]);

  await fill(/^Nombre de places/, "2");
  await userEvent.click(dialog().getByLabelText("Séance en ligne"));
  await fill(/^Raison/, "Raison fictive");
  refusal = { code: "seance_terminee", message: "Cette séance est terminée : elle ne se modifie plus." };
  await submit("Enregistrer");
  expect(await dialog().findByText(refusal.message)).toBeInTheDocument();
  expect(writes[0]).toMatchObject({
    call: "patch /seances/s1",
    body: { is_online: true, location_id: null, max_participants: 2, reason: "Raison fictive" },
  });
});

test("annulation : la raison est obligatoire et dite envoyée aux personnes inscrites", async () => {
  open("/seances/s1");
  await click("Annuler la séance");
  expect(dialog().getByText("2 personnes inscrites seront prévenues.")).toBeInTheDocument();
  expect(dialog().getByText(/envoyée telle quelle aux personnes inscrites/)).toBeInTheDocument();
  await submit("Annuler la séance");
  expect(writes).toEqual([]);
  await fill(/^Raison/, "Salle indisponible");
  await submit("Annuler la séance");
  await waitFor(() =>
    expect(writes).toEqual([{ call: "post /seances/s1/annulation", body: { reason: "Salle indisponible" } }]),
  );
});

test("séance annulée : raison, personnes à prévenir, plus de bouton", async () => {
  answers["/seances/s1"] = {
    ...DETAIL,
    status: "cancelled",
    permissions: { edit: false },
    cancellation: {
      cancelled_at: "2026-12-31T10:00:00Z",
      cancelled_by_name: "Fictif Admin",
      reason: "Salle indisponible",
      not_mailed: ["Fictive Inscrite"],
    },
  } satisfies SessionDetail;
  open("/seances/s1");
  expect(await screen.findByText(/par Fictif Admin\. Raison : Salle indisponible/)).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("Fictive Inscrite");
  expect(screen.queryByRole("button", { name: "Modifier" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Annuler la séance" })).not.toBeInTheDocument();
});

test("séance inconnue : page introuvable", async () => {
  open("/seances/inconnue");
  expect(await screen.findByRole("heading", { name: /introuvable/i })).toBeInTheDocument();
});

test("inscrits : membres et invités séparés, export au nom donné par l'API", async () => {
  const person = { user_id: "u1", first_name: "Fictif", last_name: "Membre", registered_at: null, source: "app" };
  answers["/seances/s1/inscrits"] = {
    members: [person],
    guests: [{ ...person, user_id: "u2", last_name: "Invité", source: "on_site" }],
  };
  answers["/seances/s1/inscrits/export"] = new Blob(["fictif"]);
  open("/seances/s1");
  await userEvent.click(await screen.findByRole("tab", { name: "Inscrits (2)" }));
  expect(within(await screen.findByRole("list", { name: "Membres" })).getAllByRole("listitem")).toHaveLength(1);
  expect(within(screen.getByRole("list", { name: "Invités" })).getByText("Sur place")).toBeInTheDocument();

  const link = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  URL.createObjectURL = vi.fn(() => "blob:fictif");
  URL.revokeObjectURL = vi.fn();
  await click("Exporter en Excel");
  await waitFor(() => expect(link).toHaveBeenCalledTimes(1));
  expect((link.mock.contexts[0] as HTMLAnchorElement).download).toBe("inscrits-2026-12-31.xlsx");
  link.mockRestore();
});
