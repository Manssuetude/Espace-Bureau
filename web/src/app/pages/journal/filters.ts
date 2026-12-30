import type { JournalParams } from "@/modules/socle/journal";

/** Filtres du journal : gardés dans l'adresse de la page, en français, puis envoyés à l'API. */
export const FILTER_NAMES = {
  personne: "person",
  auteur: "author",
  role: "role",
  module: "module",
  table: "table",
  action: "action",
  du: "first_day",
  au: "last_day",
  automatiques: "automatic",
} as const satisfies Record<string, keyof JournalParams>;

export type FilterName = keyof typeof FILTER_NAMES;
const NAMES = Object.keys(FILTER_NAMES) as FilterName[];

export function apiParams(search: URLSearchParams): JournalParams {
  const params: JournalParams = {};
  for (const name of NAMES) {
    const value = search.get(name);
    if (value) params[FILTER_NAMES[name]] = name === "automatiques" ? "true" : value;
  }
  return params;
}

export const countFilters = (search: URLSearchParams) => NAMES.filter((name) => search.get(name)).length;

/** Nouvelle adresse après un changement. Changer de module oublie la table, qui est dans un module. */
export function withFilter(search: URLSearchParams, name: FilterName, value: string): URLSearchParams {
  const next = new URLSearchParams(search);
  if (value) next.set(name, value);
  else next.delete(name);
  if (name === "module") next.delete("table");
  return next;
}
