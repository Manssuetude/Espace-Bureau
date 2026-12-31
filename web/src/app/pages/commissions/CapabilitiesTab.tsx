import { useState } from "react";

import { ListTab } from "@/app/pages/commissions/readTabs";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatMoment } from "@/app/pages/roles/labels";
import { Badge, Button } from "@/components/common";
import {
  type CommissionCapability,
  type CommissionDetail,
  useCommissionCapabilities,
} from "@/modules/seances/commissions";

const HELP: Record<string, string> = {
  manage_session_plan:
    "Fait le plan des séances et les groupes de travail. Son responsable gère aussi les séances, thèmes, sondages et questionnaires ici.",
  publish_session_resources: "Publie les ressources des séances.",
  publish_minutes: "Publie les comptes rendus.",
  manage_awards: "Gère les Awards, ici aussi pour ceux qui ont accès à l'Espace Bureau.",
};

function CapabilityModal({
  commission,
  capability: { capability, label, is_active },
  onClose,
}: {
  commission: CommissionDetail;
  capability: CommissionCapability;
  onClose: () => void;
}) {
  const path = `/commissions/${commission.id}/capacites/${capability}`;
  return (
    <ChangeModal
      title={`${is_active ? "Retirer" : "Donner"} la capacité « ${label} »`}
      description={
        is_active
          ? `Les membres de ${commission.name} la perdent aussitôt dans l'Espace Membre. Ce qu'ils ont déjà fait reste.`
          : `Tous les membres actuels de ${commission.name} l'auront aussitôt dans l'Espace Membre.`
      }
      submitLabel={is_active ? "Retirer" : "Donner"}
      danger={is_active}
      change={() => ({ method: "post", path: is_active ? `${path}/retrait` : path })}
      onClose={onClose}
    />
  );
}

/** Ce que les membres de la commission peuvent faire dans l'Espace Membre. Réservé à l'admin (EB-034). */
export function CapabilitiesTab({ commission }: { commission: CommissionDetail }) {
  const query = useCommissionCapabilities(commission.id);
  const [chosen, setChosen] = useState<CommissionCapability | null>(null);
  const items = query.data?.map((item) => ({ ...item, id: item.capability }));
  return (
    <>
      <p className="mt-4 text-sm text-ui-text-muted">
        Ce que les membres de cette commission peuvent faire dans l'Espace Membre.
      </p>
      <ListTab query={{ ...query, data: items }} label="Capacités" empty="Aucune capacité">
        {(item) => (
          <div className="flex flex-wrap items-center gap-3">
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{item.label}</span>
                {item.is_active ? <Badge tone="success">Donnée</Badge> : <Badge>Non donnée</Badge>}
              </p>
              <p className="text-ui-text-muted">
                {HELP[item.capability]}
                {item.granted_at &&
                  ` Donnée le ${formatMoment(item.granted_at)}${item.granted_by_name ? ` par ${item.granted_by_name}` : ""}.`}
              </p>
            </div>
            {!commission.is_archived && (
              <Button
                variant="secondary"
                aria-label={`${item.is_active ? "Retirer" : "Donner"} ${item.label}`}
                onClick={() => setChosen(item)}
              >
                {item.is_active ? "Retirer" : "Donner"}
              </Button>
            )}
          </div>
        )}
      </ListTab>
      {chosen && <CapabilityModal commission={commission} capability={chosen} onClose={() => setChosen(null)} />}
    </>
  );
}
