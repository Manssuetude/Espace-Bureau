import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";
import { useNameSearch } from "@/modules/secretariat/hooks";

/** Journal d'audit (EB-012) : lecture seule, réservée à l'admin côté API, déjà traduit et masqué. */

export interface JournalPerson {
  user_id: string;
  name: string;
}

export interface JournalLine {
  id: number;
  at: string;
  author: JournalPerson | null;
  app: "em" | "eb" | "system" | null;
  action: "insert" | "update" | "delete";
  module: string | null;
  table: string;
  title: string;
  subject: string | null;
  target: JournalPerson | null;
  reason: string | null;
}

export interface JournalPage {
  items: JournalLine[];
  next: number | null;
  person: JournalPerson | null;
  author: JournalPerson | null;
  role: string | null;
}

export interface JournalField {
  label: string;
  before: string | null;
  after: string | null;
  masked: boolean;
}

export interface JournalDetail extends JournalLine {
  fields: JournalField[];
}

export interface JournalOptions {
  modules: { value: string; label: string }[];
  tables: { value: string; label: string; module: string }[];
  actions: { value: string; label: string }[];
}

/** Paramètres de l'API ; une valeur vide n'est pas envoyée. */
export type JournalParams = Partial<
  Record<"person" | "author" | "role" | "module" | "table" | "action" | "first_day" | "last_day" | "automatic", string>
>;

export interface FoundPerson {
  id: string;
  first_name: string;
  last_name: string;
  note: string | null;
}

const PATH = "/api/v1/journal";
const KEY = "journal";

export function useJournal(params: JournalParams) {
  return useInfiniteQuery({
    queryKey: [KEY, "lignes", params],
    queryFn: async ({ pageParam, signal }) =>
      (await apiClient.get<JournalPage>(PATH, { params: { ...params, before: pageParam ?? undefined }, signal })).data,
    initialPageParam: null as number | null,
    getNextPageParam: (page) => page.next,
    // Garde la liste affichée pendant qu'un filtre change.
    placeholderData: keepPreviousData,
  });
}

export const useJournalLine = (id: number) =>
  useQuery({
    queryKey: [KEY, "ligne", id],
    queryFn: async () => (await apiClient.get<JournalDetail>(`${PATH}/${id}`)).data,
    // Une ligne du journal ne change jamais.
    staleTime: Infinity,
  });

export const useJournalOptions = () =>
  useQuery({
    queryKey: [KEY, "filtres"],
    queryFn: async () => (await apiClient.get<JournalOptions>(`${PATH}/filtres`)).data,
    staleTime: Infinity,
  });

const searchPeople = async (query: string, signal?: AbortSignal) =>
  (await apiClient.get<{ items: FoundPerson[] }>(`${PATH}/personnes`, { params: { q: query }, signal })).data;

/** Toutes les fiches, membres suspendus et invités compris. */
export const usePeopleSearch = (text: string) => useNameSearch([KEY, "personnes"], searchPeople, text);
