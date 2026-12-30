import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { TextArea, TextField } from "@/components/common";
import type { RoleSummary } from "@/modules/socle/roles";

/** Créer un rôle, ou modifier son nom, sa description et sa fonction publique. */
export function RoleFormModal({
  role,
  onClose,
  onDone,
}: {
  role?: RoleSummary;
  onClose: () => void;
  onDone?: (id: string | null) => void;
}) {
  const [name, setName] = useState(role?.name ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [publicTitle, setPublicTitle] = useState(role?.public_title ?? "");
  const [checked, setChecked] = useState(false);
  return (
    <ChangeModal
      title={role ? "Modifier le rôle" : "Nouveau rôle"}
      description={role ? undefined : "Il n'a aucun droit au départ : tu les choisis ensuite sur sa fiche."}
      submitLabel={role ? "Enregistrer" : "Créer le rôle"}
      validate={() => {
        setChecked(true);
        return name.trim() !== "";
      }}
      change={() => ({
        method: role ? "patch" : "post",
        path: role ? `/roles/${role.id}` : "/roles",
        body: { name, description, public_title: publicTitle },
      })}
      onClose={onClose}
      onDone={onDone}
    >
      <TextField
        label="Nom"
        required
        maxLength={80}
        value={name}
        onChange={(event) => setName(event.target.value)}
        error={checked && !name.trim() ? "Le nom est obligatoire." : undefined}
      />
      <TextArea
        label="Description"
        rows={2}
        maxLength={500}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      <TextField
        label="Fonction publique"
        maxLength={80}
        value={publicTitle}
        onChange={(event) => setPublicTitle(event.target.value)}
        hint="Si elle est remplie, les personnes qui ont ce rôle apparaissent sur la page Bureau de l'Espace Membre."
      />
    </ChangeModal>
  );
}
