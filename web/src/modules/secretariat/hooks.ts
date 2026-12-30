import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  downloadMembers,
  fetchMember,
  fetchMembers,
  type MemberCriteria,
  searchMembers,
} from "@/modules/secretariat/api";

export const SEARCH_MIN_LENGTH = 2;
const TYPING_DELAY_MS = 300;

/** Texte stable depuis 300 ms. */
export function useSettled(text: string): string {
  const [settled, setSettled] = useState(text);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(text), TYPING_DELAY_MS);
    return () => clearTimeout(timer);
  }, [text]);
  return settled;
}

/** Cherche 300 ms après la dernière frappe, à partir de 2 caractères. */
export function useNameSearch<T>(
  key: string[],
  search: (query: string, signal?: AbortSignal) => Promise<T>,
  text: string,
) {
  const query = text.trim();
  const settled = useSettled(query);

  const result = useQuery({
    queryKey: [...key, settled],
    queryFn: ({ signal }) => search(settled, signal),
    enabled: settled.length >= SEARCH_MIN_LENGTH,
    staleTime: 30_000,
    retry: false,
  });
  // Pendant la frappe, ne pas montrer les résultats du texte précédent.
  return settled === query ? result : { ...result, data: undefined, isError: false };
}

/** Recherche rapide d'un membre actif (EB-014). */
export const useMemberSearch = (text: string) => useNameSearch(["membres", "recherche"], searchMembers, text);

/** Une page de la liste (EB-020). La page précédente reste affichée pendant le chargement. */
export const useMembers = (criteria: MemberCriteria & { page: number }) =>
  useQuery({
    queryKey: ["membres", "liste", criteria],
    queryFn: ({ signal }) => fetchMembers(criteria, signal),
    placeholderData: keepPreviousData,
  });

/** Fiche d'un membre (EB-021). */
export const useMember = (id: string) =>
  useQuery({ queryKey: ["membres", "fiche", id], queryFn: () => fetchMember(id) });

export const useDownloadMembers = () => useMutation({ mutationFn: downloadMembers });
