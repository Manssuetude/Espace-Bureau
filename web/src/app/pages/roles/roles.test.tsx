import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { MyRights } from "@/modules/socle/api";
import type { Catalog, People, PersonDetail, RoleDetail, RoleSummary } from "@/modules/socle/roles";

/** Écran Rôles (EB-009), avec une API simulée. Personnes et rôles fictifs. */

const ME = "00000000-0000-4000-8000-00000000000a";
const PERSON = "00000000-0000-4000-8000-00000000000b";
const ADMIN: MyRights = {
  user_id: ME,
  email: "fictif.a@manssuetude.com",
  is_admin: true,
  rights: [],
  navigation: ["accueil", "seances", "membres", "tresorerie", "plus"],
  settings_tabs: ["general", "seances"],
};
// `socle.roles` ne suffit pas : l'écran est réservé au rôle admin.
const NOT_ADMIN: MyRights = {
  ...ADMIN,
  is_admin: false,
  rights: [{ module: "socle", part: "roles", level: "write", commission_id: null }],
};

const summary = (id: string, name: string, more: Partial<RoleSummary> = {}): RoleSummary => ({
  id,
  code: id,
  name,
  description: null,
  public_title: null,
  is_admin: false,
  scope: "global",
  archived_at: null,
  archive_reason: null,
  holder_count: 0,
  ...more,
});
const ROLE: RoleDetail = {
  ...summary("r1", "Test projets"),
  rights: [{ module: "projets", part: "actions", level: "read" }],
  holders: [],
};
const ADMIN_ROLE = summary("r0", "Admin", { is_admin: true, holder_count: 1 });
const OLD_ROLE = summary("r2", "Ancien rôle", { archived_at: "2026-12-29T10:00:00Z", archive_reason: "Plus utilisé" });

const part = (module: string, name: string, label: string, more: Partial<Catalog["parts"][number]> = {}) => ({
  module,
  part: name,
  label,
  kind: "part" as const,
  commission_scope: false,
  admin_only: false,
  ...more,
});
const CATALOG: Catalog = {
  parts: [
    part("projets", "actions", "Actions", { commission_scope: true }),
    part("projets", "projets", "Projets"),
    part("seances", "noter_seances", "Noter les séances", { kind: "special" }),
    part("socle", "roles", "Comptes, rôles et droits ponctuels", { admin_only: true }),
  ],
  commissions: [{ id: "c1", name: "Commission fictive" }],
};

const NOBODY: PersonDetail = {
  user_id: PERSON,
  first_name: "Fictive",
  last_name: "Éloïse",
  is_active_member: true,
  workspace_email: "fictif.b@manssuetude.com",
  is_admin: false,
  has_access: false,
  refusal: "aucun_role",
  assignments: [],
  one_off_rights: [],
  effective_rights: [],
  led_commissions: [],
};
const ASSIGNMENT: PersonDetail["assignments"][number] = {
  id: "a1",
  role_id: "r1",
  role_name: "Test projets",
  role_is_admin: false,
  commission_name: null,
  starts_on: "2026-12-30",
  ends_on: null,
  reason: "Prise de fonction",
  assigned_by_name: "Fictif Admin",
  created_at: "2026-12-30T09:00:00Z",
  ended_at: null,
  ended_by_name: null,
  end_reason: null,
  state: "en_cours",
};

const realAdapter = apiClient.defaults.adapter;
let answers: Record<string, unknown>;
let writes: { call: string; body: unknown }[];
let reads: string[];
/** Refus de la prochaine écriture. */
let refusal: { status: number; code: string; message: string } | null;

beforeEach(() => {
  writes = [];
  reads = [];
  refusal = null;
  answers = {
    "/me/droits": ADMIN,
    "/me/notifications": { items: [], unread_count: 0 },
    "/droits/catalogue": CATALOG,
    "/roles": [ADMIN_ROLE, ROLE, OLD_ROLE],
    "/roles/r1": ROLE,
    "/acces": { items: [], mismatches: [] } satisfies People,
    [`/acces/${PERSON}`]: NOBODY,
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
    if (config.method !== "get") {
      writes.push({ call: `${config.method} ${path}`, body: JSON.parse(String(config.data)) });
      if (!refusal) return reply(200, { id: "r1" });
      const { status, ...data } = refusal;
      throw new AxiosError("refus", "ERR_BAD_REQUEST", config, null, reply(status, data));
    }
    reads.push(path);
    if (path in answers) return reply(200, answers[path]);
    const data = { code: "introuvable", message: "Ressource introuvable." };
    throw new AxiosError("refus", "ERR_BAD_REQUEST", config, null, reply(404, data));
  };
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
  vi.useRealTimers();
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
const dialog = () => within(screen.getByRole("dialog"));
const submit = (name: string) => userEvent.click(dialog().getByRole("button", { name }));
const giveReason = () => userEvent.type(dialog().getByLabelText(/^Raison/), "Raison fictive");

test.each(["/roles", "/roles/r1", `/roles/personnes/${PERSON}`])(
  "%s : refusé à un non-admin, même avec socle.roles, sans appel à l'API",
  async (path) => {
    answers["/me/droits"] = NOT_ADMIN;
    open(path);
    expect(await screen.findByRole("heading", { name: "Accès refusé" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Rôles et droits" })).not.toBeInTheDocument();
    expect(reads.filter((read) => !read.startsWith("/me/"))).toEqual([]);
  },
);

test("liste des rôles, filtre des archivés", async () => {
  open("/roles");
  const table = within(await screen.findByTestId("roles-table"));
  expect(table.getAllByRole("link").map((link) => link.textContent)).toEqual(["Admin", "Test projets", "Ancien rôle"]);
  await userEvent.selectOptions(screen.getByLabelText("État"), "archive");
  expect(within(screen.getByTestId("roles-table")).getAllByRole("link")).toHaveLength(1);
});

test("créer un rôle : nom et raison obligatoires, puis sa fiche s'ouvre", async () => {
  open("/roles");
  await click("Nouveau rôle");
  await submit("Créer le rôle");
  expect(dialog().getByText("Le nom est obligatoire.")).toBeInTheDocument();
  expect(dialog().getByText("Indique la raison de ce changement.")).toBeInTheDocument();
  expect(writes).toEqual([]);

  await userEvent.type(dialog().getByLabelText(/^Nom/), "Test projets");
  await giveReason();
  await submit("Créer le rôle");
  expect(await screen.findByRole("heading", { name: "Test projets" })).toBeInTheDocument();
  expect(writes).toEqual([
    {
      call: "post /roles",
      body: { name: "Test projets", description: "", public_title: "", reason: "Raison fictive" },
    },
  ]);
});

test("grille : seules les cases modifiées partent, avec la raison", async () => {
  open("/roles/r1");
  await userEvent.selectOptions(await screen.findByLabelText("Actions"), "write");
  await userEvent.selectOptions(screen.getByLabelText("Projets"), "read");
  await userEvent.selectOptions(screen.getByLabelText("Projets"), "none");
  await userEvent.click(screen.getByLabelText("Noter les séances"));
  expect(screen.getByText("2 droits modifiés, pas encore enregistrés")).toBeInTheDocument();
  await click("Enregistrer");
  expect(dialog().getByText(/Lecture → Modification/)).toBeInTheDocument();
  await submit("Enregistrer");
  expect(writes).toEqual([]);
  await giveReason();
  await submit("Enregistrer");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(writes).toEqual([
    {
      call: "patch /roles/r1/droits",
      body: {
        rights: [
          { module: "projets", part: "actions", level: "write" },
          { module: "seances", part: "noter_seances", level: "write" },
        ],
        reason: "Raison fictive",
      },
    },
  ]);
});

test("grille : la gestion des rôles ne se donne pas", async () => {
  open("/roles/r1");
  await screen.findByLabelText("Actions");
  expect(screen.queryByLabelText("Comptes, rôles et droits ponctuels")).not.toBeInTheDocument();
  expect(screen.getByText(/Réservé au rôle Admin/)).toBeInTheDocument();
});

test("rôle admin : ni grille, ni archivage", async () => {
  answers["/roles/r0"] = { ...ADMIN_ROLE, rights: [], holders: [] } satisfies RoleDetail;
  open("/roles/r0");
  expect(await screen.findByText(/voit et modifie tout/)).toBeInTheDocument();
  expect(screen.queryByLabelText("Actions")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Archiver" })).not.toBeInTheDocument();
});

test("rôle archivé : lecture seule, réactivation possible", async () => {
  answers["/roles/r2"] = { ...OLD_ROLE, rights: [], holders: [] } satisfies RoleDetail;
  open("/roles/r2");
  expect(await screen.findByText(/Raison : Plus utilisé/)).toBeInTheDocument();
  expect(screen.getByLabelText("Actions")).toBeDisabled();
  expect(screen.queryByRole("button", { name: "Attribuer" })).not.toBeInTheDocument();
  await click("Réactiver");
  await giveReason();
  await submit("Réactiver");
  await waitFor(() => expect(writes.map(({ call }) => call)).toEqual(["post /roles/r2/reactivation"]));
});

test("attribuer un rôle : le rôle archivé n'est pas proposé", async () => {
  open(`/roles/personnes/${PERSON}`);
  expect(await screen.findByText(/N'a pas accès à l'Espace Bureau/)).toBeInTheDocument();
  await click("Attribuer un rôle");
  const select = dialog().getByLabelText(/^Rôle/);
  await waitFor(() => expect(within(select).getAllByRole("option")).toHaveLength(3));
  expect(within(select).queryByRole("option", { name: "Ancien rôle" })).not.toBeInTheDocument();
  await userEvent.selectOptions(select, "r1");
  await giveReason();
  await submit("Attribuer");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(writes[0]).toMatchObject({
    call: "post /attributions",
    body: { user_id: PERSON, role_id: "r1", commission_id: null, ends_on: null, reason: "Raison fictive" },
  });
});

test("erreur de l'API affichée, la fenêtre et la raison restent", async () => {
  answers[`/acces/${PERSON}`] = { ...NOBODY, assignments: [ASSIGNMENT] } satisfies PersonDetail;
  refusal = { status: 409, code: "dernier_admin", message: "Il doit toujours rester un admin sans date de fin." };
  open(`/roles/personnes/${PERSON}`);
  await click("Terminer le rôle Test projets");
  await giveReason();
  await submit("Terminer");
  expect(await dialog().findByRole("alert")).toHaveTextContent("Il doit toujours rester un admin sans date de fin.");
  expect(dialog().getByLabelText(/^Raison/)).toHaveValue("Raison fictive");
});

test("l'admin ne peut ni retirer son rôle admin ni changer son adresse", async () => {
  answers[`/acces/${ME}`] = {
    ...NOBODY,
    user_id: ME,
    is_admin: true,
    has_access: true,
    refusal: null,
    assignments: [{ ...ASSIGNMENT, role_id: "r0", role_name: "Direction", role_is_admin: true }],
  } satisfies PersonDetail;
  open(`/roles/personnes/${ME}`);
  expect(await screen.findByText("Seul un autre admin peut te le retirer.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Terminer/ })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Corriger l'adresse" })).not.toBeInTheDocument();
});

test("droit ponctuel spécial : pas de niveau à choisir, sans date de fin", async () => {
  open(`/roles/personnes/${PERSON}`);
  await click("Donner un droit");
  const select = dialog().getByLabelText(/^Droit/);
  await waitFor(() => expect(within(select).getAllByRole("option")).toHaveLength(4));
  await userEvent.selectOptions(select, "seances.noter_seances");
  expect(dialog().queryByLabelText(/^Niveau/)).not.toBeInTheDocument();
  await giveReason();
  await submit("Donner ce droit");
  await waitFor(() => expect(writes).toHaveLength(1));
  expect(writes[0].body).toEqual({
    user_id: PERSON,
    module: "seances",
    part: "noter_seances",
    level: "write",
    commission_id: null,
    expires_on: null,
    reason: "Raison fictive",
  });
});

test("relier une adresse : seulement @manssuetude.com", async () => {
  answers[`/acces/${PERSON}`] = { ...NOBODY, workspace_email: null, refusal: "adresse_non_reliee" };
  open(`/roles/personnes/${PERSON}`);
  await click("Relier une adresse");
  const field = dialog().getByLabelText(/^Adresse Manssuétude/);
  await userEvent.type(field, "fictif@example.test");
  await giveReason();
  await submit("Relier");
  expect(dialog().getByText("Écris une adresse @manssuetude.com.")).toBeInTheDocument();
  expect(writes).toEqual([]);
  await userEvent.clear(field);
  await userEvent.type(field, "Fictif.B@manssuetude.com");
  await submit("Relier");
  await waitFor(() => expect(writes).toHaveLength(1));
  expect(writes[0]).toEqual({
    call: `put /acces/${PERSON}/compte`,
    body: { workspace_email: "fictif.b@manssuetude.com", reason: "Raison fictive" },
  });
});

test("historique : le plus récent d'abord, avec auteur et raison", async () => {
  answers[`/acces/${PERSON}`] = {
    ...NOBODY,
    assignments: [
      {
        ...ASSIGNMENT,
        state: "termine",
        ended_at: "2026-12-30T11:00:00Z",
        ended_by_name: "Fictif Admin",
        end_reason: "Fin de mandat",
      },
    ],
    one_off_rights: [
      {
        id: "o1",
        module: "projets",
        part: "projets",
        label: "Projets",
        level: "read",
        commission_name: null,
        reason: "Audit fictif",
        granted_by_name: "Fictif Admin",
        starts_at: "2026-12-30T10:00:00Z",
        // Minuit à Paris : le 31 est le dernier jour inclus.
        expires_at: "2026-12-31T23:00:00Z",
        revoked_at: null,
        revoked_by_name: null,
        revoke_reason: null,
        state: "en_cours",
      },
    ],
  } satisfies PersonDetail;
  open(`/roles/personnes/${PERSON}`);
  const lines = within(await screen.findByRole("list", { name: "Historique" })).getAllByRole("listitem");
  expect(lines).toHaveLength(3);
  expect(lines[0]).toHaveTextContent(/Rôle terminé : Test projets.*par Fictif Admin.*Raison : Fin de mandat/);
  expect(lines[1]).toHaveTextContent(/Droit ponctuel donné : Projets · Projets, lecture, jusqu'au 31 déc\. 2026/);
  expect(lines[2]).toHaveTextContent(/Rôle attribué : Test projets.*Raison : Prise de fonction/);
  expect(screen.getByText("Aucun rôle en cours.")).toBeInTheDocument();
});

test("personnes : accès refusé expliqué, responsables de commission à vérifier", async () => {
  answers["/acces"] = {
    items: [
      {
        user_id: PERSON,
        first_name: "Fictive",
        last_name: "Éloïse",
        workspace_email: null,
        is_admin: false,
        has_access: false,
        refusal: "adresse_non_reliee",
        roles: ["Test projets"],
        one_off_count: 0,
      },
    ],
    mismatches: [
      {
        problem: "leader_sans_attribution",
        commission_name: "Commission fictive",
        user_id: PERSON,
        first_name: "Fictive",
        last_name: "Éloïse",
      },
    ],
  } satisfies People;
  open("/roles?onglet=personnes");
  const table = within(await screen.findByTestId("personnes-table"));
  expect(table.getByText("Aucune adresse Manssuétude reliée")).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("est responsable de Commission fictive, sans le rôle.");
});

test("droits relus chaque minute, seulement quand l'onglet est visible", async () => {
  vi.useFakeTimers();
  const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
  const show = (state: DocumentVisibilityState) => {
    visibility.mockReturnValue(state);
    document.dispatchEvent(new Event("visibilitychange", { bubbles: true }));
  };
  const count = () => reads.filter((read) => read === "/me/droits").length;
  const minutes = (n: number) => act(() => vi.advanceTimersByTimeAsync(n * 60_000 + 500));
  try {
    open("/");
    await minutes(0);
    expect(count()).toBe(1);
    await minutes(1);
    expect(count()).toBe(2);
    show("hidden");
    await minutes(5);
    expect(count()).toBe(2);
    show("visible");
    await minutes(0);
    expect(count()).toBe(3);
  } finally {
    visibility.mockRestore();
  }
});

test("chaque raison prévient de ne pas y mettre de données personnelles", async () => {
  open("/roles");
  await click("Nouveau rôle");
  expect(dialog().getByLabelText(/^Raison/)).toHaveAccessibleDescription(
    /N'y mets pas de données personnelles \(adresse, santé, téléphone\)\./,
  );
});

test("liens vers le journal depuis une personne et depuis un rôle", async () => {
  open(`/roles/personnes/${PERSON}`);
  expect(await screen.findByRole("link", { name: "Voir dans le journal" })).toHaveAttribute(
    "href",
    `/journal?personne=${PERSON}`,
  );
  cleanup();
  open("/roles/r1");
  expect(await screen.findByRole("link", { name: "Voir dans le journal" })).toHaveAttribute("href", "/journal?role=r1");
});
