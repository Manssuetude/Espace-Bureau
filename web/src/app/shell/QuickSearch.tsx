import { type ReactNode, useCallback, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { Avatar } from "@/app/shell/Avatar";
import { Icon } from "@/app/shell/Icon";
import { useDismiss } from "@/app/shell/useDismiss";
import { ErrorState, LoadingState } from "@/components/common";
import { useGuestSearch } from "@/modules/integration/invites";
import { SEARCH_MIN_LENGTH, useMemberSearch } from "@/modules/secretariat/hooks";

interface Found {
  id: string;
  path: string;
  first_name: string;
  last_name: string;
  avatar_url: string | null;
  detail: string;
}

const LINK_CLASS =
  "flex items-center gap-3 px-4 py-2 hover:bg-ui-surface-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ui-primary/40";

function Results({ people, none, onOpen }: { people: Found[]; none: string; onOpen: () => void }) {
  return (
    <>
      <p role="status" className="px-4 pt-3 text-xs text-ui-text-muted">
        {people.length === 0 ? none : `${people.length} résultat${people.length > 1 ? "s" : ""}`}
      </p>
      <ul className="py-1">
        {people.map((person) => (
          <li key={person.id}>
            <Link to={person.path} className={LINK_CLASS} onClick={onOpen}>
              <Avatar member={person} />
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">
                  {person.first_name} {person.last_name}
                </span>
                {person.detail && <span className="block truncate text-xs text-ui-text-muted">{person.detail}</span>}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}

/** Membres et invités trouvés, chacun seulement si la personne peut les lire. */
function useQuickSearch(text: string, members: boolean, guests: boolean) {
  const memberSearch = useMemberSearch(members ? text : "");
  const guestSearch = useGuestSearch(text, guests);
  const used = [...(members ? [memberSearch] : []), ...(guests ? [guestSearch] : [])];
  const people: Found[] = [
    ...(memberSearch.data?.items ?? []).map((item) => ({
      ...item,
      path: `/membres/${item.id}`,
      detail: item.commissions.join(", "),
    })),
    ...(guestSearch.data?.items ?? []).map((item) => ({
      ...item,
      path: `/integration/${item.id}`,
      avatar_url: null,
      detail: item.session_title ? `Invité : ${item.session_title}` : "Invité",
    })),
  ];
  return {
    people,
    isError: used.some((search) => search.isError),
    isLoading: used.some((search) => search.data === undefined),
    retry: () => used.forEach((search) => void search.refetch()),
  };
}

function Panel({ children }: { children: ReactNode }) {
  return (
    <section
      aria-label="Résultats de la recherche"
      className="absolute left-0 right-0 top-full z-20 mt-2 max-h-96 overflow-y-auto rounded-ui border border-ui-border bg-ui-surface shadow-lg"
    >
      {children}
    </section>
  );
}

/** Recherche rapide d'un membre actif (EB-014) ou d'un invité (EB-113). Un résultat ouvre sa fiche. */
export function QuickSearch({ members, guests }: { members: boolean; guests: boolean }) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(container, open, close);
  const { people, isError, isLoading, retry } = useQuickSearch(text, members, guests);
  if (!members && !guests) return null;
  const target = members && guests ? "un membre ou un invité" : members ? "un membre" : "un invité";
  const onOpen = () => {
    setText("");
    close();
  };

  return (
    <div ref={container} className="relative min-w-0 max-w-md flex-1">
      <Icon
        name="magnifying-glass"
        className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ui-text-muted"
      />
      <input
        type="search"
        aria-label={`Rechercher ${target}`}
        placeholder={`Rechercher ${target}`}
        autoComplete="off"
        maxLength={100}
        value={text}
        className="block min-h-target w-full rounded-ui border border-ui-border-strong bg-ui-surface-muted pl-10 pr-3 text-base focus:border-ui-primary focus:outline-none focus:ring-2 focus:ring-ui-primary/20 sm:text-sm"
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          setText(event.target.value);
          setOpen(true);
        }}
      />
      {open && text.trim().length >= SEARCH_MIN_LENGTH && (
        <Panel>
          {isError ? (
            <ErrorState description="La recherche n'a pas abouti." onRetry={retry} />
          ) : isLoading ? (
            <LoadingState label="Recherche…" />
          ) : (
            <Results people={people} none={guests ? "Aucun résultat" : "Aucun membre actif trouvé"} onOpen={onOpen} />
          )}
        </Panel>
      )}
    </div>
  );
}
