import type { ReactNode } from "react";

import { formatDay } from "@/app/pages/roles/labels";
import { Badge, EmptyState, ErrorState, LoadingState, type Tone } from "@/components/common";
import { type CommissionAction, useCommissionActions } from "@/modules/seances/commissions";
import { apiErrorMessage } from "@/modules/socle/api";

/** Onglet « Actions », en lecture seule, et la liste commune aux autres onglets. */

export type State = [label: string, tone: Tone];

const ACTION_STATES: Record<CommissionAction["status"], State> = {
  todo: ["À faire", "neutral"],
  in_progress: ["En cours", "primary"],
  in_validation: ["En validation", "info"],
  done: ["Terminée", "success"],
};

export function StateBadge({ state: [label, tone] }: { state: State }) {
  return <Badge tone={tone}>{label}</Badge>;
}

interface ListTabProps<T> {
  query: { data?: T[]; isPending: boolean; isError: boolean; error: unknown; refetch: () => unknown };
  label: string;
  empty: string;
  children: (item: T) => ReactNode;
}

export function ListTab<T extends { id: string }>({ query, label, empty, children }: ListTabProps<T>) {
  if (query.isPending) return <LoadingState />;
  if (query.isError || !query.data) {
    return (
      <ErrorState
        description={apiErrorMessage(query.error, "Le chargement n'a pas abouti.")}
        onRetry={() => void query.refetch()}
      />
    );
  }
  if (query.data.length === 0) return <EmptyState title={empty} />;
  return (
    <ul aria-label={label} className="mt-4 divide-y divide-ui-border rounded-ui border border-ui-border">
      {query.data.map((item) => (
        <li key={item.id} className="px-4 py-3 text-sm">
          {children(item)}
        </li>
      ))}
    </ul>
  );
}

export function ActionsTab({ id }: { id: string }) {
  return (
    <ListTab query={useCommissionActions(id)} label="Actions" empty="Aucune action">
      {(item) => (
        <>
          <p className="flex flex-wrap items-center gap-2">
            <span className="break-words font-semibold">{item.title}</span>
            <StateBadge state={ACTION_STATES[item.status]} />
          </p>
          <p className="text-ui-text-muted">
            {item.owner_name ?? "Sans responsable"},{" "}
            {item.due_on ? `pour le ${formatDay(item.due_on)}` : "sans échéance"}
          </p>
        </>
      )}
    </ListTab>
  );
}
