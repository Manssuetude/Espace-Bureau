import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach } from "vitest";

import { Router } from "@/app/router";
import { apiClient } from "@/lib/apiClient";
import type { MyRights } from "@/modules/socle/api";

/** API simulée pour les tests des écrans du domaine Séances. Données fictives. */

type Level = MyRights["rights"][number]["level"];

export const rightsOn = (...parts: [part: string, level: Level][]): MyRights => ({
  user_id: "u0",
  email: "fictif.a@manssuetude.com",
  is_admin: false,
  rights: parts.map(([part, level]) => ({ module: "seances", part, level, commission_id: null })),
  navigation: ["accueil", "seances", "plus"],
  settings_tabs: [],
});

export interface FakeApi {
  answers: Record<string, unknown>;
  writes: { call: string; body: unknown }[];
  reads: string[];
  /** Refus renvoyé à la prochaine écriture. */
  refusal: { code: string; message: string } | null;
  /** Réponse à une écriture acceptée. */
  reply: unknown;
}

/** À appeler une fois par fichier. `answers` est relu avant chaque test. */
export function fakeApi(answers: () => Record<string, unknown>): FakeApi {
  const api: FakeApi = { answers: {}, writes: [], reads: [], refusal: null, reply: null };
  const realAdapter = apiClient.defaults.adapter;
  beforeEach(() => {
    Object.assign(api, {
      answers: { "/me/notifications": { items: [], unread_count: 0 }, ...answers() },
      writes: [],
      reads: [],
      refusal: null,
      reply: { id: "nouveau" },
    });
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
        api.writes.push({ call: `${config.method} ${path}`, body: JSON.parse(String(config.data)) });
        if (api.refusal) throw refuse(409, api.refusal);
        return reply(201, api.reply);
      }
      api.reads.push(path);
      if (path in api.answers) return reply(200, api.answers[path]);
      throw refuse(404, { code: "introuvable", message: "Ressource introuvable." });
    };
  });
  afterEach(() => {
    apiClient.defaults.adapter = realAdapter;
  });
  return api;
}

export function open(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Router />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

export const click = async (name: string | RegExp) => userEvent.click(await screen.findByRole("button", { name }));
export const dialog = () => within(screen.getByRole("dialog"));
export const submit = (name: string) => userEvent.click(dialog().getByRole("button", { name }));
export const fill = async (label: string | RegExp, value: string) => {
  const field = await dialog().findByLabelText(label);
  await userEvent.clear(field);
  await userEvent.type(field, value);
};
