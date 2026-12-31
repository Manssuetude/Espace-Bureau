import { Badge } from "@/components/common";
import type { Member, MemberCommission } from "@/modules/secretariat/api";

const ROLE_SUFFIX: Record<MemberCommission["role"], string> = {
  leader: " (responsable)",
  vice: " (vice-responsable)",
  member: "",
};

export function StatusBadge({ status }: { status: Member["status"] }) {
  return status === "active" ? <Badge tone="success">Actif</Badge> : <Badge tone="danger">Suspendu</Badge>;
}

export function CommissionBadges({ commissions }: { commissions: MemberCommission[] }) {
  if (commissions.length === 0) return <span className="text-ui-text-muted">Aucune</span>;
  return (
    <span className="flex flex-wrap gap-1">
      {commissions.map((commission) => (
        <Badge key={commission.id} tone={commission.role === "member" ? "neutral" : "primary"}>
          {commission.name}
          {ROLE_SUFFIX[commission.role]}
        </Badge>
      ))}
    </span>
  );
}
