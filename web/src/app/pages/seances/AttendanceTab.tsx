import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatMoment, fullName } from "@/app/pages/roles/labels";
import { Badge, Banner, Button, Checkbox, EmptyState, ErrorState, LoadingState, TextField } from "@/components/common";
import { type Attendee, type Person, useAttendance, useUnregisteredSearch } from "@/modules/seances/emargement";
import { SEARCH_MIN_LENGTH } from "@/modules/secretariat/hooks";
import { apiErrorMessage } from "@/modules/socle/api";

const METHODS: Record<NonNullable<Attendee["method"]>, string> = {
  qr: "QR code",
  manual: "À la main",
  on_site: "Inscrit sur place",
};
const LIST = "divide-y divide-ui-border rounded-ui border border-ui-border";
const nameOf = (person: Person) => `${fullName(person)}${person.is_guest ? " (invité)" : ""}`;

function PeopleFound({ people, onPick }: { people: Person[]; onPick: (person: Person) => void }) {
  return (
    <ul aria-label="Personnes trouvées" className={LIST}>
      {people.length === 0 && <li className="p-3 text-ui-text-muted">Aucune personne trouvée.</li>}
      {people.map((person) => (
        <li key={person.user_id}>
          <Button variant="ghost" fullWidth onClick={() => onPick(person)}>
            {nameOf(person)}
          </Button>
        </li>
      ))}
    </ul>
  );
}

function OnSiteModal({ sessionId, onClose }: { sessionId: string; onClose: () => void }) {
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState<Person | null>(null);
  const [checked, setChecked] = useState(false);
  const search = useUnregisteredSearch(sessionId, text);
  return (
    <ChangeModal
      title="Ajouter une personne sur place"
      description="Elle est inscrite et notée présente, même si la séance est complète."
      submitLabel="Ajouter"
      reasonField={{ hint: "Gardée dans l'historique, avec ton nom et la date.", initial: "Venue sans inscription" }}
      validate={() => {
        setChecked(true);
        return chosen !== null;
      }}
      change={() => ({
        method: "post",
        path: `/seances/${sessionId}/presences/sur-place`,
        body: { user_id: chosen?.user_id },
      })}
      onClose={onClose}
    >
      {chosen ? (
        <p className="flex flex-wrap items-center gap-3">
          {nameOf(chosen)}
          <Button variant="ghost" onClick={() => setChosen(null)}>
            Changer
          </Button>
        </p>
      ) : (
        <TextField
          type="search"
          label="Personne"
          required
          autoComplete="off"
          maxLength={100}
          value={text}
          onChange={(event) => setText(event.target.value)}
          hint="Membre ou invité avec un compte, pas encore inscrit. À partir de 2 lettres."
          error={checked ? "Choisis une personne." : undefined}
        />
      )}
      {search.isError && !chosen && (
        <Banner tone="danger">{apiErrorMessage(search.error, "La recherche n'a pas abouti.")}</Banner>
      )}
      {!chosen && text.trim().length >= SEARCH_MIN_LENGTH && search.data && (
        <PeopleFound people={search.data.items} onPick={setChosen} />
      )}
    </ChangeModal>
  );
}

function RecordModal({
  sessionId,
  people,
  onClose,
  onDone,
}: {
  sessionId: string;
  people: Attendee[];
  onClose: () => void;
  onDone: () => void;
}) {
  return (
    <ChangeModal
      title="Enregistrer les présences"
      description={`${people.length} ${people.length > 1 ? "personnes" : "personne"} : ${people.map(fullName).join(", ")}.`}
      submitLabel="Enregistrer"
      change={() => ({
        method: "post",
        path: `/seances/${sessionId}/presences`,
        body: { user_ids: people.map((person) => person.user_id) },
      })}
      onClose={onClose}
      onDone={onDone}
    />
  );
}

function RemoveModal({ sessionId, person, onClose }: { sessionId: string; person: Attendee; onClose: () => void }) {
  return (
    <ChangeModal
      title={`Retirer la présence de ${nameOf(person)}`}
      description="Cette personne reste inscrite, mais n'est plus notée présente. Tu pourras la cocher de nouveau."
      submitLabel="Retirer"
      danger
      change={() => ({
        method: "post",
        path: `/seances/${sessionId}/presences/retrait`,
        body: { user_id: person.user_id },
      })}
      onClose={onClose}
    />
  );
}

/** `onChoose` absent : lecture seule. */
function Missing({
  people,
  chosen,
  onChoose,
}: {
  people: Attendee[];
  chosen: string[];
  onChoose?: (ids: string[]) => void;
}) {
  const allChosen = people.every((person) => chosen.includes(person.user_id));
  return (
    <>
      {onChoose && people.length > 1 && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onChoose(allChosen ? [] : people.map((person) => person.user_id))}
        >
          {allChosen ? "Tout décocher" : "Tout cocher"}
        </Button>
      )}
      {people.length > 0 && (
        <ul aria-label="Pas encore présents" className={LIST}>
          {people.map((person) => (
            <li key={person.user_id} className="px-4 py-2 text-sm">
              {onChoose ? (
                <Checkbox
                  label={nameOf(person)}
                  checked={chosen.includes(person.user_id)}
                  onChange={(event) =>
                    onChoose(
                      event.target.checked ? [...chosen, person.user_id] : chosen.filter((id) => id !== person.user_id),
                    )
                  }
                />
              ) : (
                nameOf(person)
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** `onRemove` absent : lecture seule. */
function Present({ people, onRemove }: { people: Attendee[]; onRemove?: (person: Attendee) => void }) {
  if (people.length === 0) return <p className="text-sm text-ui-text-muted">Personne pour l'instant.</p>;
  return (
    <ul aria-label="Présents" className={LIST}>
      {people.map((person) => (
        <li key={person.user_id} className="flex min-h-target flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm">
          <span className="font-semibold">{nameOf(person)}</span>
          {person.method && <Badge>{METHODS[person.method]}</Badge>}
          <span className="text-ui-text-muted">
            {person.recorded_at && formatMoment(person.recorded_at)}
            {person.recorded_by_name && ` par ${person.recorded_by_name}`}
          </span>
          {onRemove && (
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Retirer la présence de ${nameOf(person)}`}
              onClick={() => onRemove(person)}
            >
              Retirer la présence
            </Button>
          )}
        </li>
      ))}
    </ul>
  );
}

/** Présences d'une séance (EB-029) : cocher les oublis d'un coup, ajouter une personne sur place, retirer une erreur. */
export function AttendanceTab({ sessionId }: { sessionId: string }) {
  const { data, isPending, isError, error, refetch } = useAttendance(sessionId);
  const [chosen, setChosen] = useState<string[]>([]);
  const [modal, setModal] = useState<"record" | "on_site" | null>(null);
  const [removed, setRemoved] = useState<Attendee | null>(null);
  if (isPending) return <LoadingState />;
  if (isError) {
    return (
      <ErrorState
        title={apiErrorMessage(error, "Les présences n'ont pas pu être chargées.")}
        onRetry={() => void refetch()}
      />
    );
  }
  const present = data.people.filter((person) => person.method !== null);
  const missing = data.people.filter((person) => person.method === null);
  // Une personne cochée a pu scanner entre-temps.
  const picked = missing.filter((person) => chosen.includes(person.user_id));
  const heading = "mb-2 mt-6 text-lg font-semibold";
  return (
    <>
      {data.can_record && (
        <div className="mt-4 flex flex-wrap gap-3">
          <Button disabled={picked.length === 0} onClick={() => setModal("record")}>
            Noter présents ({picked.length})
          </Button>
          <Button variant="secondary" onClick={() => setModal("on_site")}>
            Ajouter une personne sur place
          </Button>
        </div>
      )}
      <h2 className={heading}>Pas encore présents ({missing.length})</h2>
      {data.people.length === 0 && <EmptyState title="Aucun inscrit" />}
      <Missing people={missing} chosen={chosen} onChoose={data.can_record ? setChosen : undefined} />
      <h2 className={heading}>Présents ({present.length})</h2>
      <Present people={present} onRemove={data.can_record ? setRemoved : undefined} />
      {removed && <RemoveModal sessionId={sessionId} person={removed} onClose={() => setRemoved(null)} />}
      {modal === "record" && (
        <RecordModal
          sessionId={sessionId}
          people={picked}
          onClose={() => setModal(null)}
          onDone={() => setChosen([])}
        />
      )}
      {modal === "on_site" && <OnSiteModal sessionId={sessionId} onClose={() => setModal(null)} />}
    </>
  );
}
