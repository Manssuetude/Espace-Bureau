import { useState } from "react";

import { StatusBadge } from "@/app/pages/membres/labels";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatDay, formatMomentDay, fullName, todayInParis } from "@/app/pages/roles/labels";
import { Button, TextField } from "@/components/common";
import type { MemberDetail, Suspension } from "@/modules/secretariat/api";

function SuspendModal({ member, onClose }: { member: MemberDetail; onClose: () => void }) {
  const today = todayInParis();
  const [startsOn, setStartsOn] = useState(today);
  const [checked, setChecked] = useState(false);
  const error = !startsOn
    ? "Indique la date de la suspension."
    : startsOn > today
      ? "La date ne peut pas être à venir."
      : undefined;
  return (
    <ChangeModal
      title={`Suspendre ${fullName(member)}`}
      description="Effet immédiat : cette personne perd son accès, disparaît de l'annuaire et quitte toutes ses commissions. Elle reçoit un mail, sans la raison."
      submitLabel="Suspendre"
      danger
      validate={() => {
        setChecked(true);
        return error === undefined;
      }}
      change={() => ({ method: "post", path: `/membres/${member.id}/suspension`, body: { starts_on: startsOn } })}
      onClose={onClose}
    >
      <TextField
        type="date"
        label="Date de la suspension"
        required
        max={today}
        value={startsOn}
        onChange={(event) => setStartsOn(event.target.value)}
        error={checked ? error : undefined}
      />
    </ChangeModal>
  );
}

function ReactivateModal({ member, onClose }: { member: MemberDetail; onClose: () => void }) {
  return (
    <ChangeModal
      title={`Réactiver ${fullName(member)}`}
      description="Cette personne retrouve son accès et ses rôles. Elle ne retrouve pas ses commissions : elle peut de nouveau y candidater. Elle reçoit un mail, sans la raison."
      submitLabel="Réactiver"
      change={() => ({ method: "post", path: `/membres/${member.id}/reactivation` })}
      onClose={onClose}
    />
  );
}

/** Statut du membre (EB-022), pour qui peut le changer. */
export function StatusSection({ member, suspensions }: { member: MemberDetail; suspensions: Suspension[] }) {
  const [open, setOpen] = useState(false);
  const suspended = member.status === "suspended";
  const Modal = suspended ? ReactivateModal : SuspendModal;
  return (
    <>
      <h2 className="mb-2 mt-6 text-lg font-semibold">Statut</h2>
      <div className="flex flex-wrap items-center gap-3">
        <StatusBadge status={member.status} />
        <Button variant={suspended ? "primary" : "danger"} onClick={() => setOpen(true)}>
          {suspended ? "Réactiver" : "Suspendre"}
        </Button>
      </div>
      {suspensions.length > 0 && (
        <ul
          aria-label="Suspensions"
          className="mt-3 divide-y divide-ui-border rounded-ui border border-ui-border text-sm"
        >
          {suspensions.map((item) => (
            <li key={item.id} className="px-4 py-3">
              <span className="font-semibold">Suspension du {formatDay(item.starts_on)}</span>, par {item.suspended_by}
              <span className="block">Raison : {item.reason}</span>
              {item.ended_at && (
                <span className="block text-ui-text-muted">
                  Réactivation le {formatMomentDay(item.ended_at)}, par {item.ended_by}. Raison : {item.end_reason}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
      {open && <Modal member={member} onClose={() => setOpen(false)} />}
    </>
  );
}
