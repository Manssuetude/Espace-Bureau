import { Badge } from "@/components/common";
import type { GuestSummary } from "@/modules/integration/invites";

export function StateBadge({ state }: { state: GuestSummary["state"] }) {
  if (state === "refused") return <Badge tone="danger">Refusé</Badge>;
  return state === "to_decide" ? <Badge tone="info">À valider</Badge> : <Badge tone="neutral">En attente</Badge>;
}

export function InvitationCount({ guest }: { guest: GuestSummary }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      {guest.received} sur {guest.invitation_limit}
      {guest.remaining === 0 && <Badge tone="warning">Limite atteinte</Badge>}
    </span>
  );
}
