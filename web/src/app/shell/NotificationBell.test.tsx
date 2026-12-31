import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, expect, test } from "vitest";

import { NotificationBell } from "@/app/shell/NotificationBell";
import { apiClient } from "@/lib/apiClient";
import type { MyNotification } from "@/modules/socle/api";

/** Cloche (COM-013), avec une API simulée qui retient ce qui est lu. Textes fictifs. */

const URL = "/api/v1/me/notifications";
const notification = (id: string, link: string | null, read_at: string | null = null): MyNotification => ({
  id,
  domain: "system",
  type: "test",
  title: `Titre ${id}`,
  body: null,
  link,
  read_at,
  created_at: `2026-12-30T09:00:00.12345${id}Z`,
});

const realAdapter = apiClient.defaults.adapter;
let items: MyNotification[];
let posts: InternalAxiosRequestConfig[];
let failing: boolean;

beforeEach(() => {
  posts = [];
  failing = false;
  const adapter: AxiosAdapter = (config) => {
    const answer = (status: number, data: unknown): AxiosResponse => ({
      data,
      status,
      statusText: "",
      headers: {},
      config,
    });
    if (config.method === "get") {
      const unread_count = items.filter((item) => item.read_at === null).length;
      return Promise.resolve(answer(200, { items, unread_count }));
    }
    posts.push(config);
    if (failing) {
      return Promise.reject(new AxiosError("refus", "ERR_BAD_RESPONSE", config, null, answer(500, {})));
    }
    items = items.map((item) =>
      config.url === `${URL}/lues` || config.url === `${URL}/${item.id}/lue`
        ? { ...item, read_at: "2026-12-31T09:00:00Z" }
        : item,
    );
    return Promise.resolve(answer(204, ""));
  };
  apiClient.defaults.adapter = adapter;
});

afterEach(() => {
  apiClient.defaults.adapter = realAdapter;
});

function Where() {
  const { pathname, search } = useLocation();
  return <output>{pathname + search}</output>;
}

async function openBell(name: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <NotificationBell userId="00000000-0000-4000-8000-00000000000a" />
        <Where />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await userEvent.click(await screen.findByRole("button", { name }));
  return within(screen.getByRole("region", { name: "Notifications" }));
}

test("ouvrir une notification : va sur sa page, la marque comme lue et ferme la cloche", async () => {
  items = [notification("2", "/commissions/c1?onglet=candidatures"), notification("1", null)];
  const panel = await openBell("Notifications, 2 non lues");
  await userEvent.click(panel.getByRole("link", { name: /Titre 2/ }));
  expect(screen.getByRole("status")).toHaveTextContent("/commissions/c1?onglet=candidatures");
  expect(screen.queryByRole("region", { name: "Notifications" })).not.toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Notifications, 1 non lue" })).toBeInTheDocument();
  expect(posts.map((config) => config.url)).toEqual([`${URL}/2/lue`]);
});

test("déjà lue : ouvre la page sans rien écrire", async () => {
  items = [notification("1", "/membres", "2026-12-30T10:00:00Z")];
  const panel = await openBell("Notifications");
  expect(panel.queryByRole("button", { name: "Tout marquer comme lu" })).not.toBeInTheDocument();
  await userEvent.click(panel.getByRole("link", { name: /Titre 1/ }));
  expect(screen.getByRole("status")).toHaveTextContent("/membres");
  expect(posts).toEqual([]);
});

test("sans page : le clic la marque comme lue, sans changer d'écran", async () => {
  items = [notification("1", null)];
  const panel = await openBell("Notifications, 1 non lue");
  await userEvent.click(panel.getByRole("button", { name: /Titre 1/ }));
  await waitFor(() => expect(panel.queryByRole("button", { name: /Titre 1/ })).not.toBeInTheDocument());
  expect(panel.getByText("Titre 1")).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("/");
});

test("tout marquer comme lu : jusqu'à la plus récente affichée, à la microseconde", async () => {
  items = [notification("2", null), notification("1", null)];
  const panel = await openBell("Notifications, 2 non lues");
  await userEvent.click(panel.getByRole("button", { name: "Tout marquer comme lu" }));
  expect(await screen.findByRole("button", { name: "Notifications" })).toBeInTheDocument();
  expect(posts.map((config) => [config.url, config.data])).toEqual([
    [`${URL}/lues`, JSON.stringify({ until: "2026-12-30T09:00:00.123452Z" })],
  ]);
});

test("échec : la notification reste non lue et la cloche le dit", async () => {
  items = [notification("1", null)];
  failing = true;
  const panel = await openBell("Notifications, 1 non lue");
  await userEvent.click(panel.getByRole("button", { name: "Tout marquer comme lu" }));
  expect(await panel.findByRole("alert")).toHaveTextContent("Le changement n'a pas abouti. Réessaie.");
  expect(screen.getByRole("button", { name: "Notifications, 1 non lue" })).toBeInTheDocument();
});
