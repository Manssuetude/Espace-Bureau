import { useState } from "react";

import { type Chosen, MemberField, type ModalProps } from "@/app/pages/commissions/modals";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { fullName } from "@/app/pages/roles/labels";
import type { CommissionLeader } from "@/modules/seances/commissions";

/** Ce qu'on fait d'un responsable. Une seule fenêtre : personne, raison, effet. */
export type LeaderChange = { action: "add" } | { action: "confirm" | "replace" | "remove"; leader: CommissionLeader };

function textsOf(change: LeaderChange) {
  if (change.action === "add") {
    return {
      title: "Ajouter un responsable",
      effect: "Cette personne gère la commission et reçoit le rôle de responsable dans l'Espace Bureau.",
      submit: "Ajouter",
      suffix: "",
    };
  }
  const name = fullName(change.leader);
  const path = `/${change.leader.user_id}`;
  switch (change.action) {
    case "confirm":
      return {
        title: `Confirmer ${name}`,
        effect: "Cette personne reçoit le rôle de responsable dans l'Espace Bureau.",
        submit: "Confirmer",
        suffix: `${path}/confirmation`,
      };
    case "replace":
      return {
        title: `Remplacer ${name}`,
        effect: `${name} redevient membre et perd son rôle de responsable dans l'Espace Bureau. La nouvelle personne le reçoit.`,
        submit: "Remplacer",
        suffix: `${path}/remplacement`,
      };
    case "remove":
      return {
        title: `Retirer ${name} des responsables`,
        effect: `${name} redevient membre et perd son rôle de responsable dans l'Espace Bureau.`,
        submit: "Retirer",
        suffix: `${path}/retrait`,
      };
  }
}

export function LeaderModal({ commission, change, onClose }: ModalProps & { change: LeaderChange }) {
  const [chosen, setChosen] = useState<Chosen | null>(null);
  const [checked, setChecked] = useState(false);
  const { title, effect, submit, suffix } = textsOf(change);
  const picks = change.action === "add" || change.action === "replace";
  return (
    <ChangeModal
      title={title}
      description={effect}
      submitLabel={submit}
      danger={change.action === "remove"}
      validate={() => {
        setChecked(true);
        return !picks || chosen !== null;
      }}
      change={() => ({
        method: "post",
        path: `/commissions/${commission.id}/responsables${suffix}`,
        body: picks ? { user_id: chosen?.id } : {},
      })}
      onClose={onClose}
    >
      {picks && (
        <MemberField
          label={change.action === "add" ? "Responsable" : "Nouveau responsable"}
          value={chosen}
          onChange={setChosen}
          error={checked && !chosen ? "Choisis le responsable." : undefined}
        />
      )}
    </ChangeModal>
  );
}
