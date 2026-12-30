import type { ReactNode } from "react";

import { formatDay, formatMoment, fullName } from "@/app/pages/roles/labels";
import { Badge, EmptyState, ErrorState, LoadingState, type Tone } from "@/components/common";
import {
  type CommissionAction,
  type CommissionObjective,
  useCommissionActions,
  useCommissionApplications,
  useCommissionCapabilities,
  useCommissionObjectives,
} from "@/modules/seances/commissions";
import { apiErrorMessage } from "@/modules/socle/api";

/** Onglets en lecture seule dans ce lot : candidatures, actions, objectifs, capacités. */

type State = [label: string, tone: Tone];

const APPLICATION_STATES: Record<string, State> = {
  pending: ["En attente", "warning"],
  approved: ["Acceptée", "success"],
  rejected: ["Refusée", "danger"],
};
const ACTION_STATES: Record<CommissionAction["status"], State> = {
  todo: ["À faire", "neutral"],
  in_progress: ["En cours", "primary"],
  in_validation: ["En validation", "info"],
  done: ["Terminée", "success"],
};
const OBJECTIVE_STATES: Record<CommissionObjective["status"], State> = {
  open: ["En cours", "primary"],
  reached: ["Atteint", "success"],
  missed: ["Manqué", "danger"],
  dropped: ["Abandonné", "neutral"],
};

function StateBadge({ state: [label, tone] }: { state: State }) {
  return <Badge tone={tone}>{label}</Badge>;
}

interface ListTabProps<T> {
  query: { data?: T[]; isPending: boolean; isError: boolean; error: unknown; refetch: () => unknown };
  label: string;
  empty: string;
  children: (item: T) => ReactNode;
}

function ListTab<T extends { id: string }>({ query, label, empty, children }: ListTabProps<T>) {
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

export function ApplicationsTab({ id }: { id: string }) {
  return (
    <ListTab query={useCommissionApplications(id)} label="Candidatures" empty="Aucune candidature">
      {(item) => (
        <>
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-semibold">{fullName(item)}</span>
            <StateBadge state={APPLICATION_STATES[item.status] ?? [item.status, "neutral"]} />
          </p>
          <p className="text-ui-text-muted">
            Reçue le {formatMoment(item.created_at)}
            {item.reviewed_at &&
              `, traitée le ${formatMoment(item.reviewed_at)}${item.reviewed_by_name ? ` par ${item.reviewed_by_name}` : ""}`}
          </p>
          <p className="mt-1 whitespace-pre-line break-words">{item.reason}</p>
          {item.rejection_reason && <p className="mt-1 break-words">Raison du refus : {item.rejection_reason}</p>}
        </>
      )}
    </ListTab>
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

export function ObjectivesTab({ id }: { id: string }) {
  return (
    <ListTab query={useCommissionObjectives(id)} label="Objectifs" empty="Aucun objectif">
      {(item) => (
        <>
          <p className="flex flex-wrap items-center gap-2">
            <span className="text-ui-text-muted">{item.year}</span>
            <span className="break-words font-semibold">{item.title}</span>
            <StateBadge state={OBJECTIVE_STATES[item.status]} />
          </p>
          {item.review && <p className="mt-1 whitespace-pre-line break-words">Bilan : {item.review}</p>}
        </>
      )}
    </ListTab>
  );
}

const CAPABILITY_HELP: Record<string, string> = {
  manage_session_plan: "Fait le plan des séances et les groupes de travail.",
  publish_session_resources: "Publie les ressources des séances.",
  publish_minutes: "Publie les comptes rendus.",
  manage_awards: "Gère les catégories, les nominations et la cérémonie.",
};

export function CapabilitiesTab({ id }: { id: string }) {
  const query = useCommissionCapabilities(id);
  const items = query.data?.map((item) => ({ ...item, id: item.capability }));
  return (
    <>
      <p className="mt-4 text-sm text-ui-text-muted">
        Ce que les membres de cette commission peuvent faire dans l'Espace Membre. Lecture seule pour l'instant.
      </p>
      <ListTab query={{ ...query, data: items }} label="Capacités" empty="Aucune capacité">
        {(item) => (
          <>
            <p className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{item.label}</span>
              {item.is_active ? <Badge tone="success">Donnée</Badge> : <Badge>Non donnée</Badge>}
            </p>
            <p className="text-ui-text-muted">
              {CAPABILITY_HELP[item.capability]}
              {item.granted_at &&
                ` Donnée le ${formatMoment(item.granted_at)}${item.granted_by_name ? ` par ${item.granted_by_name}` : ""}.`}
            </p>
          </>
        )}
      </ListTab>
    </>
  );
}
