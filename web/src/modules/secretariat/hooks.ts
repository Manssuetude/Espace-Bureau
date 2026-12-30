import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { searchMembers } from "@/modules/secretariat/api";

export const SEARCH_MIN_LENGTH = 2;
const TYPING_DELAY_MS = 300;

/** Cherche 300 ms après la dernière frappe, à partir de 2 caractères. */
export function useNameSearch<T>(
  key: string[],
  search: (query: string, signal?: AbortSignal) => Promise<T>,
  text: string,
) {
  const query = text.trim();
  const [settled, setSettled] = useState(query);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(query), TYPING_DELAY_MS);
    return () => clearTimeout(timer);
  }, [query]);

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
