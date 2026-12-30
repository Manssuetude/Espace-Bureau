import { useState } from "react";

import { ErrorState, LoadingState, Modal, TextField } from "@/components/common";
import { SEARCH_MIN_LENGTH, useMemberSearch } from "@/modules/secretariat/hooks";

interface FoundPerson {
  id: string;
  first_name: string;
  last_name: string;
  commissions?: string[];
  note?: string | null;
}

interface PersonPickerProps {
  title: string;
  onPick: (userId: string) => void;
  onClose: () => void;
  /** Recherche rapide d'un membre actif (EB-014) par défaut. Toujours la même pour une fenêtre. */
  useSearch?: (text: string) => { data?: { items: FoundPerson[] }; isError: boolean; refetch: () => unknown };
  label?: string;
  hint?: string;
  empty?: string;
}

/** Choisir une personne par son nom. */
export function PersonPicker({
  title,
  onPick,
  onClose,
  useSearch = useMemberSearch,
  label = "Nom du membre",
  hint = "Membres actifs seulement, à partir de 2 lettres.",
  empty = "Aucun membre actif trouvé.",
}: PersonPickerProps) {
  const [text, setText] = useState("");
  const { data, isError, refetch } = useSearch(text);
  const searching = text.trim().length >= SEARCH_MIN_LENGTH;
  return (
    <Modal open onClose={onClose} title={title}>
      <TextField
        type="search"
        label={label}
        autoComplete="off"
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
        hint={hint}
      />
      {searching &&
        (isError ? (
          <ErrorState description="La recherche n'a pas abouti." onRetry={() => void refetch()} />
        ) : data === undefined ? (
          <LoadingState label="Recherche…" />
        ) : data.items.length === 0 ? (
          <p role="status" className="py-4 text-ui-text-muted">
            {empty}
          </p>
        ) : (
          <ul aria-label="Personnes trouvées" className="mt-3 divide-y divide-ui-border">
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
                  {(member.note || (member.commissions?.length ?? 0) > 0) && (
                    <span className="block text-xs text-ui-text-muted">
                      {member.note ?? member.commissions?.join(", ")}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        ))}
    </Modal>
  );
}
