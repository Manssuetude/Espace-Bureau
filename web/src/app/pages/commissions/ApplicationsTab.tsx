import { useState } from "react";

import { ListTab, type State, StateBadge } from "@/app/pages/commissions/readTabs";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatMoment, fullName } from "@/app/pages/roles/labels";
import { Button } from "@/components/common";
import {
  type CommissionApplication,
  type CommissionDetail,
  useCommissionApplications,
} from "@/modules/seances/commissions";

const STATES: Record<string, State> = {
  pending: ["En attente", "warning"],
  approved: ["Acceptée", "success"],
  rejected: ["Refusée", "danger"],
};

interface Decision {
  application: CommissionApplication;
  accept: boolean;
}

function DecisionModal({
  commission,
  decision: { application, accept },
  onClose,
}: {
  commission: CommissionDetail;
  decision: Decision;
  onClose: () => void;
}) {
  const name = fullName(application);
  return (
    <ChangeModal
      title={accept ? "Accepter la candidature" : "Refuser la candidature"}
      description={
        accept
          ? `${name} rejoint la commission et reçoit un mail et une notification.`
          : `${name} reçoit un mail et une notification avec la raison, et pourra candidater de nouveau.`
      }
      submitLabel={accept ? "Accepter" : "Refuser"}
      danger={!accept}
      reasonField={
        accept
          ? false
          : {
              hint: "Le membre lit ce texte tel quel. N'y mets pas de données personnelles (adresse, santé, téléphone).",
              initial: commission.rejection_template ?? "",
            }
      }
      change={() => ({
        method: "post",
        path: `/commissions/${commission.id}/candidatures/${application.id}/${accept ? "acceptation" : "refus"}`,
      })}
      onClose={onClose}
    />
  );
}

/** Candidatures (EB-023) : le responsable traite celles de sa commission. L'API revérifie le droit. */
export function ApplicationsTab({ commission }: { commission: CommissionDetail }) {
  const [decision, setDecision] = useState<Decision | null>(null);
  const canDecide = commission.permissions.manage_team && !commission.is_archived;
  return (
    <>
      <ListTab query={useCommissionApplications(commission.id)} label="Candidatures" empty="Aucune candidature">
        {(item) => (
          <>
            <p className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{fullName(item)}</span>
              <StateBadge state={STATES[item.status] ?? [item.status, "neutral"]} />
            </p>
            <p className="text-ui-text-muted">
              Reçue le {formatMoment(item.created_at)}
              {item.reviewed_at &&
                `, traitée le ${formatMoment(item.reviewed_at)}${item.reviewed_by_name ? ` par ${item.reviewed_by_name}` : ""}`}
            </p>
            <p className="mt-1 whitespace-pre-line break-words">{item.reason}</p>
            {item.rejection_reason && (
              <p className="mt-1 whitespace-pre-line break-words">Raison du refus : {item.rejection_reason}</p>
            )}
            {canDecide && item.status === "pending" && (
              <div className="mt-3 flex flex-wrap gap-3">
                <Button
                  aria-label={`Accepter ${fullName(item)}`}
                  onClick={() => setDecision({ application: item, accept: true })}
                >
                  Accepter
                </Button>
                <Button
                  variant="secondary"
                  aria-label={`Refuser ${fullName(item)}`}
                  onClick={() => setDecision({ application: item, accept: false })}
                >
                  Refuser
                </Button>
              </div>
            )}
          </>
        )}
      </ListTab>
      {decision && <DecisionModal commission={commission} decision={decision} onClose={() => setDecision(null)} />}
    </>
  );
}
