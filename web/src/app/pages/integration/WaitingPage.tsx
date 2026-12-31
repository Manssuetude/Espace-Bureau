import { useState } from "react";

import { GuestTable } from "@/app/pages/integration/GuestTables";
import { InviteModal, SentNotice } from "@/app/pages/integration/InviteModal";
import { sessionFilter, sessionText } from "@/app/pages/integration/sessionText";
import { formatMoment } from "@/app/pages/roles/labels";
import { Badge, Banner, Button, type DataColumn, DataView } from "@/components/common";
import {
  type SentInvitation,
  type UnansweredInvitation,
  useSendInvitation,
  useUnansweredInvitations,
} from "@/modules/integration/invites";
import { apiErrorMessage } from "@/modules/socle/api";

type OnSent = (sent: SentInvitation, email: string) => void;

function ResendButton({ invitation, onSent }: { invitation: UnansweredInvitation; onSent: OnSent }) {
  const mutation = useSendInvitation();
  return (
    <>
      <Button
        variant="secondary"
        loading={mutation.isPending}
        aria-label={`Renvoyer le mail à ${invitation.email}`}
        onClick={() =>
          mutation.mutate({ resend: invitation.id }, { onSuccess: (sent) => onSent(sent, invitation.email) })
        }
      >
        Renvoyer
      </Button>
      {mutation.isError && (
        <p role="alert" className="mt-1 text-xs text-ui-danger">
          {apiErrorMessage(mutation.error, "Le mail n'a pas pu être renvoyé.")}
        </p>
      )}
    </>
  );
}

function columnsOf(
  rows: UnansweredInvitation[],
  canInvite: boolean,
  onSent: OnSent,
): DataColumn<UnansweredInvitation>[] {
  return [
    {
      key: "email",
      header: "Adresse",
      cardTitle: true,
      sortValue: ({ email }) => email,
      render: ({ email }) => <span className="break-all font-semibold">{email}</span>,
    },
    {
      key: "session",
      header: "Séance",
      sortValue: ({ session_date }) => session_date,
      filter: sessionFilter(rows),
      render: (row) => sessionText(row.session_title, row.session_date),
    },
    {
      key: "link",
      header: "Lien",
      sortValue: ({ expires_at }) => expires_at,
      render: (row) =>
        row.is_expired ? <Badge tone="warning">Expiré</Badge> : `Valable jusqu'au ${formatMoment(row.expires_at)}`,
    },
    { key: "by", header: "Invité par", render: ({ created_by_name }) => created_by_name ?? "Inconnu" },
    ...(canInvite
      ? [
          {
            key: "actions",
            header: "Mail",
            render: (row: UnansweredInvitation) =>
              row.is_expired ? null : <ResendButton invitation={row} onSent={onSent} />,
          },
        ]
      : []),
  ];
}

/** « En attente » : liens sans réponse, puis invités inscrits mais pas encore venus. */
export function WaitingPage({ canInvite }: { canInvite: boolean }) {
  const { data, isPending, isError, error, refetch } = useUnansweredInvitations();
  const [inviting, setInviting] = useState(false);
  const [result, setResult] = useState<{ sent: SentInvitation; email: string } | null>(null);
  const onSent: OnSent = (sent, email) => setResult({ sent, email });
  const rows = data ?? [];
  return (
    <section>
      {canInvite && (
        <Button className="mb-4" onClick={() => setInviting(true)}>
          Inviter à une séance
        </Button>
      )}
      {result && <SentNotice {...result} />}
      <h2 className="mb-2 text-lg font-semibold">Invitations sans réponse</h2>
      {rows.some((row) => row.is_expired) && (
        <Banner tone="info" className="mb-3">
          Un lien expiré ne se renvoie pas : invite de nouveau la personne. Il compte dans ses trois invitations.
        </Banner>
      )}
      <DataView
        id="invitations"
        caption="Invitations sans réponse"
        rows={rows}
        columns={columnsOf(rows, canInvite, onSent)}
        getRowId={(row) => row.id}
        searchText={({ email }) => email}
        initialSort={{ key: "session", direction: "asc" }}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les invitations n'ont pas pu être chargées.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucune invitation sans réponse" }}
      />
      <h2 className="mb-2 mt-8 text-lg font-semibold">Inscrits, pas encore venus</h2>
      <GuestTable state="waiting" title="Invités pas encore venus" />
      {inviting && <InviteModal onClose={() => setInviting(false)} onSent={onSent} />}
    </section>
  );
}
