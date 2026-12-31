import { useMutation } from "@tanstack/react-query";

import { formatMoment, fullName } from "@/app/pages/roles/labels";
import { Badge, Banner, Button, ErrorState, LoadingState } from "@/components/common";
import { downloadRegistrants, type Registrant, useRegistrants } from "@/modules/seances/seances";
import { apiErrorMessage } from "@/modules/socle/api";

function People({ title, people, empty }: { title: string; people: Registrant[]; empty: string }) {
  return (
    <>
      <h2 className="mb-2 mt-6 text-lg font-semibold">
        {title} ({people.length})
      </h2>
      {people.length === 0 ? (
        <p className="text-sm text-ui-text-muted">{empty}</p>
      ) : (
        <ul aria-label={title} className="divide-y divide-ui-border rounded-ui border border-ui-border">
          {people.map((person) => (
            <li
              key={person.user_id}
              className="flex min-h-target flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm"
            >
              <span className="font-semibold">{fullName(person)}</span>
              {person.source === "on_site" && <Badge>Sur place</Badge>}
              {person.registered_at && (
                <span className="text-ui-text-muted">inscription le {formatMoment(person.registered_at)}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Inscrits d'une séance (EB-026) : membres et invités séparés, sans coordonnée ni avis. */
export function RegistrantsTab({ sessionId }: { sessionId: string }) {
  const { data, isPending, isError, error, refetch } = useRegistrants(sessionId);
  const download = useMutation({ mutationFn: () => downloadRegistrants(sessionId) });
  if (isPending) return <LoadingState />;
  if (isError) {
    return (
      <ErrorState
        title={apiErrorMessage(error, "Les inscrits n'ont pas pu être chargés.")}
        onRetry={() => void refetch()}
      />
    );
  }
  return (
    <>
      <Button className="mt-4" variant="secondary" loading={download.isPending} onClick={() => download.mutate()}>
        Exporter en Excel
      </Button>
      {download.isError && (
        <Banner tone="danger" className="mt-4">
          L'export n'a pas abouti. Réessaie.
        </Banner>
      )}
      <People title="Membres" people={data.members} empty="Aucun membre inscrit." />
      <People title="Invités" people={data.guests} empty="Aucun invité inscrit." />
    </>
  );
}
