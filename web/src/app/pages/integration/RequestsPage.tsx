import { useState } from "react";

import { SentNotice } from "@/app/pages/integration/InviteModal";
import { sessionFilter, sessionText } from "@/app/pages/integration/sessionText";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatMoment } from "@/app/pages/roles/labels";
import { Badge, Banner, Button, type DataColumn, DataView } from "@/components/common";
import {
  type InvitationRequest,
  type SentInvitation,
  useAcceptRequest,
  useInvitationRequests,
} from "@/modules/integration/invites";
import { apiErrorMessage } from "@/modules/socle/api";

const STATUS = {
  pending: { label: "En attente", tone: "warning" },
  approved: { label: "Acceptée", tone: "success" },
  rejected: { label: "Refusée", tone: "neutral" },
} as const;

type Answer = {
  onAccept: (request: InvitationRequest) => void;
  onRefuse: (request: InvitationRequest) => void;
  accepting: string | null;
};

function StatusCell({ request }: { request: InvitationRequest }) {
  const { label, tone } = STATUS[request.status];
  return (
    <>
      <Badge tone={tone}>{label}</Badge>
      {request.reviewed_at && (
        <p className="mt-1 text-xs text-ui-text-muted">
          Le {formatMoment(request.reviewed_at)}
          {request.reviewed_by_name && `, par ${request.reviewed_by_name}`}
        </p>
      )}
      {request.refusal_reason && <p className="mt-1 text-xs">Raison : {request.refusal_reason}</p>}
    </>
  );
}

function AnswerButtons({ request, onAccept, onRefuse, accepting }: Answer & { request: InvitationRequest }) {
  if (request.status !== "pending") return null;
  return (
    <div className="flex flex-wrap gap-2">
      {request.is_session_open ? (
        <Button
          loading={accepting === request.id}
          disabled={accepting !== null}
          aria-label={`Accepter la demande pour ${request.full_name}`}
          onClick={() => onAccept(request)}
        >
          Accepter
        </Button>
      ) : (
        <span className="text-xs text-ui-text-muted">Séance fermée : à refuser.</span>
      )}
      <Button
        variant="secondary"
        disabled={accepting !== null}
        aria-label={`Refuser la demande pour ${request.full_name}`}
        onClick={() => onRefuse(request)}
      >
        Refuser
      </Button>
    </div>
  );
}

function columnsOf(rows: InvitationRequest[], answer: Answer | null): DataColumn<InvitationRequest>[] {
  return [
    {
      key: "guest",
      header: "Personne à inviter",
      cardTitle: true,
      sortValue: ({ full_name }) => full_name,
      render: ({ full_name, email }) => (
        <>
          <span className="font-semibold">{full_name}</span>
          <span className="block break-all text-xs text-ui-text-muted">{email}</span>
        </>
      ),
    },
    {
      key: "session",
      header: "Séance",
      sortValue: ({ session_date }) => session_date,
      filter: sessionFilter(rows),
      render: (row) => sessionText(row.session_title, row.session_date),
    },
    { key: "by", header: "Demandée par", render: ({ requested_by_name }) => requested_by_name },
    { key: "reason", header: "Pourquoi", render: ({ reason }) => <span className="break-words">{reason}</span> },
    {
      key: "status",
      header: "Réponse",
      filter: {
        options: Object.entries(STATUS).map(([value, { label }]) => ({ value, label })),
        value: ({ status }) => status,
        allLabel: "Toutes les demandes",
      },
      render: (row) => <StatusCell request={row} />,
    },
    ...(answer
      ? [
          {
            key: "actions",
            header: "Actions",
            render: (row: InvitationRequest) => <AnswerButtons request={row} {...answer} />,
          },
        ]
      : []),
  ];
}

/** « Demandes » : invitations demandées par les membres dans l'Espace Membre (EB-112). */
export function RequestsPage({ canAnswer }: { canAnswer: boolean }) {
  const { data, isPending, isError, error, refetch } = useInvitationRequests();
  const accept = useAcceptRequest();
  const [refused, setRefused] = useState<InvitationRequest | null>(null);
  const [result, setResult] = useState<{ sent: SentInvitation; email: string } | null>(null);
  const rows = data ?? [];
  const answer: Answer = {
    onAccept: (request) => {
      setResult(null);
      accept.mutate(request.id, { onSuccess: (sent) => setResult({ sent, email: request.email }) });
    },
    onRefuse: setRefused,
    accepting: accept.isPending ? accept.variables : null,
  };
  return (
    <section>
      {result && <SentNotice {...result} />}
      {accept.isError && (
        <Banner tone="danger" title="La demande reste en attente" className="mb-4">
          {apiErrorMessage(accept.error, "L'API n'a pas répondu. Réessaie.")}
        </Banner>
      )}
      <DataView
        id="demandes-invitation"
        caption="Demandes d'invitation des membres"
        rows={rows}
        columns={columnsOf(rows, canAnswer ? answer : null)}
        getRowId={(row) => row.id}
        searchText={(row) => `${row.full_name} ${row.email} ${row.requested_by_name}`}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les demandes n'ont pas pu être chargées.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucune demande d'invitation" }}
      />
      {refused && (
        <ChangeModal
          title={`Refuser la demande pour ${refused.full_name}`}
          submitLabel="Refuser la demande"
          danger
          change={() => ({ method: "post", path: `/demandes-invitation/${refused.id}/refus` })}
          onClose={() => setRefused(null)}
          reasonField={{ hint: `Envoyée à ${refused.requested_by_name}, qui a fait la demande.` }}
        />
      )}
    </section>
  );
}
