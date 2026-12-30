import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { apiParams, countFilters } from "@/app/pages/journal/filters";
import { JournalDetailModal } from "@/app/pages/journal/JournalDetailModal";
import { JournalFilters } from "@/app/pages/journal/JournalFilters";
import { authorName, lineTitle } from "@/app/pages/journal/labels";
import { formatMoment } from "@/app/pages/roles/labels";
import { Button, type DataColumn, DataView } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type JournalLine, useJournal } from "@/modules/socle/journal";

/** Journal d'audit (EB-012), réservé à l'admin et en lecture seule. Chaque route de l'API le revérifie. */
export function JournalPage() {
  const [search, setSearch] = useSearchParams();
  const [open, setOpen] = useState<JournalLine | null>(null);
  const journal = useJournal(apiParams(search));
  const pages = journal.data?.pages ?? [];
  const filtered = countFilters(search) > 0;

  const columns: DataColumn<JournalLine>[] = [
    { key: "at", header: "Date", render: (line) => formatMoment(line.at), className: "whitespace-nowrap" },
    { key: "title", header: "Changement", render: lineTitle, cardTitle: true },
    { key: "target", header: "Personne", render: (line) => line.target?.name ?? "" },
    { key: "author", header: "Auteur", render: authorName },
    { key: "reason", header: "Raison", render: (line) => line.reason ?? "" },
    {
      // La ligne entière s'ouvre au clic ; le bouton sert au clavier.
      key: "detail",
      header: "Détail",
      hideOnCard: true,
      render: (line) => (
        <Button variant="secondary" size="sm" aria-label={`Voir le détail : ${lineTitle(line)}`}>
          Voir
        </Button>
      ),
    },
  ];

  return (
    <section>
      <h1 className="mb-1 text-2xl font-semibold">Journal</h1>
      <p className="mb-4 text-sm text-ui-text-muted">Qui a changé quoi, quand et pourquoi. Rien ne s'y modifie.</p>
      <JournalFilters
        search={search}
        onChange={(next) => setSearch(next, { replace: true })}
        names={journal.isPlaceholderData ? undefined : pages[0]}
      />
      <DataView
        id="journal"
        caption="Lignes du journal"
        rows={pages.flatMap((page) => page.items)}
        columns={columns}
        getRowId={(line) => String(line.id)}
        onRowClick={setOpen}
        loading={journal.isPending}
        error={
          journal.isError && pages.length === 0
            ? apiErrorMessage(journal.error, "Le journal n'a pas pu être chargé.")
            : undefined
        }
        onRetry={() => void journal.refetch()}
        empty={{
          title: "Aucune ligne",
          description: filtered ? "Aucun changement ne correspond à ces filtres." : "Le journal est vide.",
        }}
        labels={{
          results: (count) => `${count} ${count > 1 ? "lignes affichées" : "ligne affichée"}`,
        }}
      />
      {journal.isFetchNextPageError && (
        <p role="alert" className="mt-3 text-sm text-ui-danger">
          La suite n'a pas pu être chargée. Réessaie.
        </p>
      )}
      {journal.hasNextPage && (
        <div className="mt-4 text-center">
          <Button variant="secondary" loading={journal.isFetchingNextPage} onClick={() => void journal.fetchNextPage()}>
            Voir plus
          </Button>
        </div>
      )}
      {open && <JournalDetailModal line={open} onClose={() => setOpen(null)} />}
    </section>
  );
}
