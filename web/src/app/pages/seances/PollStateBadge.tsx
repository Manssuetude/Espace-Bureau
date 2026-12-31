import { POLL_STATES } from "@/app/pages/seances/labels";
import { Badge, type Tone } from "@/components/common";
import type { PollState } from "@/modules/seances/sondages";

const TONES: Record<PollState, Tone> = { draft: "warning", scheduled: "info", open: "success", closed: "neutral" };

export function PollStateBadge({ state }: { state: PollState }) {
  return <Badge tone={TONES[state]}>{POLL_STATES[state]}</Badge>;
}
