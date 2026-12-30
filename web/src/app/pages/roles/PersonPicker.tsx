import { useState } from "react";

import { ErrorState, LoadingState, Modal, TextField } from "@/components/common";
import { SEARCH_MIN_LENGTH, useMemberSearch } from "@/modules/secretariat/hooks";

/** Choisir un membre actif, avec la recherche rapide (EB-014). */
export function PersonPicker({
  title,
  onPick,
  onClose,
}: {
  title: string;
  onPick: (userId: string) => void;
  onClose: () => void;
}) {
  const [text, setText] = useState("");
  const { data, isError, refetch } = useMemberSearch(text);
  const searching = text.trim().length >= SEARCH_MIN_LENGTH;
  return (
    <Modal open onClose={onClose} title={title}>
      <TextField
        type="search"
        label="Nom du membre"
        autoComplete="off"
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
        hint="Membres actifs seulement, à partir de 2 lettres."
      />
      {searching &&
        (isError ? (
          <ErrorState description="La recherche n'a pas abouti." onRetry={() => void refetch()} />
        ) : data === undefined ? (
          <LoadingState label="Recherche…" />
        ) : data.items.length === 0 ? (
          <p role="status" className="py-4 text-ui-text-muted">
            Aucun membre actif trouvé.
          </p>
        ) : (
          <ul aria-label="Membres trouvés" className="mt-3 divide-y divide-ui-border">
            {data.items.map((member) => (
              <li key={member.id}>
                <button
                  type="button"
                  onClick={() => onPick(member.id)}
                  className="block min-h-target w-full rounded-ui px-2 py-2 text-left hover:bg-ui-surface-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-ui-primary/40"
                >
                  <span className="block font-semibold">
                    {member.first_name} {member.last_name}
                  </span>
                  {member.commissions.length > 0 && (
                    <span className="block text-xs text-ui-text-muted">{member.commissions.join(", ")}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        ))}
    </Modal>
  );
}
