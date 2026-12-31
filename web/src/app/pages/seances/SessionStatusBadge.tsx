import { STATUS_LABELS } from "@/app/pages/seances/labels";
import { Badge, type Tone } from "@/components/common";
import type { SessionStatus } from "@/modules/seances/seances";

const STATUS_TONES: Record<SessionStatus, Tone> = {
  upcoming: "info",
  ongoing: "success",
  completed: "neutral",
  cancelled: "danger",
};

export function SessionStatusBadge({ status }: { status: SessionStatus }) {
  return <Badge tone={STATUS_TONES[status]}>{STATUS_LABELS[status]}</Badge>;
}
