import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { Button, ErrorState, LoadingState, TextArea, TextField } from "@/components/common";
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

/** Salles des séances et des événements (EB-030). Pas de suppression : d'anciennes séances y sont liées. */
export function LocationsSection({ canEdit }: { canEdit: boolean }) {
  const { data, isPending, isError, error, refetch } = useLocations();
  const [open, setOpen] = useState<Location | "new" | null>(null);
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
          {data.map((location) => {
            const name = location.name ?? location.address;
            return (
              <li key={location.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{name}</p>
                  {location.name && <p className="text-ui-text-muted">{location.address}</p>}
                  {location.instructions && (
                    <p className="whitespace-pre-line text-ui-text-muted">{location.instructions}</p>
                  )}
                </div>
                {canEdit && (
                  <Button variant="ghost" aria-label={`Modifier ${name}`} onClick={() => setOpen(location)}>
                    Modifier
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {open !== null && <LocationModal location={open === "new" ? undefined : open} onClose={() => setOpen(null)} />}
    </section>
  );
}
