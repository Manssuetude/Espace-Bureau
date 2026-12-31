import { Badge } from "@/components/common";
import type { GuestSummary } from "@/modules/integration/invites";

export function StateBadge({ state }: { state: GuestSummary["state"] }) {
  return state === "refused" ? <Badge tone="danger">Refusé</Badge> : <Badge tone="info">À décider</Badge>;
}

export function InvitationCount({ guest }: { guest: GuestSummary }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      {guest.received} sur {guest.invitation_limit}
      {guest.remaining === 0 && <Badge tone="warning">Limite atteinte</Badge>}
    </span>
  );
}
