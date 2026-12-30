import { useCallback, useRef, useState } from "react";

import { Icon } from "@/app/shell/Icon";
import { useDismiss } from "@/app/shell/useDismiss";
import { ErrorState, LoadingState } from "@/components/common";
import type { MemberSearchItem } from "@/modules/secretariat/api";
import { SEARCH_MIN_LENGTH, useMemberSearch } from "@/modules/secretariat/hooks";

function Avatar({ member }: { member: MemberSearchItem }) {
  const [failed, setFailed] = useState(false);
  if (member.avatar_url && !failed) {
    return (
      <img
        src={member.avatar_url}
        alt=""
        referrerPolicy="no-referrer"
        className="h-10 w-10 shrink-0 rounded-full object-cover"
        onError={() => setFailed(true)}
      />
    );
  }
  return (
    <span
      aria-hidden="true"
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ui-border text-sm font-semibold"
    >
      {`${member.first_name.charAt(0)}${member.last_name.charAt(0)}`.toUpperCase()}
    </span>
  );
}

/** Recherche rapide d'un membre actif (EB-014). Les résultats s'ouvriront avec la fiche (EB-021). */
export function MemberSearch() {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(container, open, close);
  const { data, isError, refetch } = useMemberSearch(text);
  const showPanel = open && text.trim().length >= SEARCH_MIN_LENGTH;

  return (
    <div ref={container} className="relative min-w-0 max-w-md flex-1">
      <Icon
        name="magnifying-glass"
        className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ui-text-muted"
      />
      <input
        type="search"
        aria-label="Rechercher un membre"
        placeholder="Rechercher un membre"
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
      {showPanel && (
        <section
          aria-label="Résultats de la recherche"
          className="absolute left-0 right-0 top-full z-20 mt-2 max-h-96 overflow-y-auto rounded-ui border border-ui-border bg-ui-surface shadow-lg"
        >
          {isError ? (
            <ErrorState description="La recherche n'a pas abouti." onRetry={() => void refetch()} />
          ) : data === undefined ? (
            <LoadingState label="Recherche…" />
          ) : (
            <>
              <p role="status" className="px-4 pt-3 text-xs text-ui-text-muted">
                {data.items.length === 0
                  ? "Aucun membre actif trouvé"
                  : `${data.items.length} résultat${data.items.length > 1 ? "s" : ""}`}
              </p>
              <ul className="py-1">
                {data.items.map((member) => (
                  <li key={member.id} className="flex items-center gap-3 px-4 py-2">
                    <Avatar member={member} />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold">
                        {member.first_name} {member.last_name}
                      </span>
                      {member.commissions.length > 0 && (
                        <span className="block truncate text-xs text-ui-text-muted">
                          {member.commissions.join(", ")}
                        </span>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}
    </div>
  );
}
