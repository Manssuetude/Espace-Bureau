import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { Badge, Button, ErrorState, LoadingState, TextArea, TextField } from "@/components/common";
import { type Location, useLocations } from "@/modules/seances/seances";
import { apiErrorMessage } from "@/modules/socle/api";

function LocationModal({ location, onClose }: { location?: Location; onClose: () => void }) {
  const [name, setName] = useState(location?.name ?? "");
  const [address, setAddress] = useState(location?.address ?? "");
  const [instructions, setInstructions] = useState(location?.instructions ?? "");
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title={location ? "Modifier la salle" : "Nouvelle salle"}
      submitLabel={location ? "Enregistrer" : "Ajouter la salle"}
      reasonField={location ? undefined : false}
      validate={() => {
        setChecked(true);
        return Boolean(name.trim() && address.trim());
      }}
      change={() => ({
        method: location ? "patch" : "post",
        path: location ? `/lieux/${location.id}` : "/lieux",
        body: { name, address, instructions },
      })}
      onClose={onClose}
    >
      <TextField
        label="Nom"
        required
        maxLength={255}
        value={name}
        onChange={(event) => setName(event.target.value)}
        error={checked && !name.trim() ? "Le nom est obligatoire." : undefined}
      />
      <TextField
        label="Adresse"
        required
        maxLength={500}
        value={address}
        onChange={(event) => setAddress(event.target.value)}
        hint={location ? "Le changement vaut aussi pour les séances et événements passés dans cette salle." : undefined}
        error={checked && !address.trim() ? "L'adresse est obligatoire." : undefined}
      />
      <TextArea
        label="Consignes d'accès"
        rows={3}
        maxLength={2000}
        value={instructions}
        onChange={(event) => setInstructions(event.target.value)}
        hint="Montrées aux membres. N'y mets pas de code confidentiel."
      />
    </ChangeModal>
  );
}

/** « 3 séances et 1 événement », ou vide si rien n'utilise la salle. */
function usage({ session_count, event_count }: Location): string {
  return [
    session_count > 0 && `${session_count} séance${session_count > 1 ? "s" : ""}`,
    event_count > 0 && `${event_count} événement${event_count > 1 ? "s" : ""}`,
  ]
    .filter(Boolean)
    .join(" et ");
}

type Action = "archive" | "restore" | "delete";

const ACTIONS: Record<Action, { label: string; title: string; description: (used: string) => string }> = {
  archive: {
    label: "Archiver",
    title: "Archiver la salle",
    description: (used) =>
      `Elle ne peut pas être supprimée, car elle est utilisée par : ${used}. Archivée, elle n'est plus proposée pour une nouvelle séance et reste affichée sur les anciennes.`,
  },
  restore: {
    label: "Remettre en service",
    title: "Remettre la salle en service",
    description: () => "Elle sera de nouveau proposée pour les séances.",
  },
  delete: {
    label: "Supprimer",
    title: "Supprimer la salle",
    description: () => "Aucune séance ne l'utilise. La suppression est définitive.",
  },
};

function ActionModal({ location, action, onClose }: { location: Location; action: Action; onClose: () => void }) {
  const { label, title, description } = ACTIONS[action];
  return (
    <ChangeModal
      title={`${title} « ${location.name ?? location.address} »`}
      description={description(usage(location))}
      submitLabel={label}
      danger={action === "delete"}
      change={() =>
        action === "delete"
          ? { method: "post", path: `/lieux/${location.id}/suppression` }
          : { method: "post", path: `/lieux/${location.id}/archivage`, body: { archived: action === "archive" } }
      }
      onClose={onClose}
    />
  );
}

/** Une salle utilisée s'archive, une salle inutilisée se supprime. */
function actionsFor(location: Location): Action[] {
  const free = !usage(location);
  if (location.is_archived) return free ? ["restore", "delete"] : ["restore"];
  return [free ? "delete" : "archive"];
}

function LocationRow({
  location,
  canEdit,
  onEdit,
  onAction,
}: {
  location: Location;
  canEdit: boolean;
  onEdit: () => void;
  onAction: (action: Action) => void;
}) {
  const name = location.name ?? location.address;
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm">
      <div className="min-w-0 flex-1">
        <p className="font-semibold">
          {name} {location.is_archived && <Badge tone="neutral">Archivée</Badge>}
        </p>
        {location.name && <p className="text-ui-text-muted">{location.address}</p>}
        {location.instructions && <p className="whitespace-pre-line text-ui-text-muted">{location.instructions}</p>}
        <p className="text-ui-text-muted">
          {usage(location) ? `Utilisée par : ${usage(location)}` : "Jamais utilisée"}
        </p>
      </div>
      {canEdit && (
        <Button variant="ghost" aria-label={`Modifier ${name}`} onClick={onEdit}>
          Modifier
        </Button>
      )}
      {canEdit &&
        actionsFor(location).map((action) => (
          <Button
            key={action}
            variant="ghost"
            aria-label={`${ACTIONS[action].label} ${name}`}
            onClick={() => onAction(action)}
          >
            {ACTIONS[action].label}
          </Button>
        ))}
    </li>
  );
}

/** Salles des séances et des événements (EB-030). */
export function LocationsSection({ canEdit }: { canEdit: boolean }) {
  const { data, isPending, isError, error, refetch } = useLocations();
  const [open, setOpen] = useState<Location | "new" | null>(null);
  const [pending, setPending] = useState<{ location: Location; action: Action } | null>(null);
  return (
    <section aria-labelledby="salles" className="mt-8">
      <h2 id="salles" className="mb-3 text-lg font-semibold">
        Salles
      </h2>
      {canEdit && (
        <Button variant="secondary" className="mb-3" onClick={() => setOpen("new")}>
          Ajouter une salle
        </Button>
      )}
      {isPending && <LoadingState />}
      {isError && (
        <ErrorState
          title={apiErrorMessage(error, "Les salles n'ont pas pu être chargées.")}
          onRetry={() => void refetch()}
        />
      )}
      {data?.length === 0 && <p className="text-sm text-ui-text-muted">Aucune salle.</p>}
      {data && data.length > 0 && (
        <ul aria-label="Salles" className="divide-y divide-ui-border rounded-ui border border-ui-border">
          {data.map((location) => (
            <LocationRow
              key={location.id}
              location={location}
              canEdit={canEdit}
              onEdit={() => setOpen(location)}
              onAction={(action) => setPending({ location, action })}
            />
          ))}
        </ul>
      )}
      {open !== null && <LocationModal location={open === "new" ? undefined : open} onClose={() => setOpen(null)} />}
      {pending && <ActionModal {...pending} onClose={() => setPending(null)} />}
    </section>
  );
}
