import { type ReactNode, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { InvitationCount, StateBadge } from "@/app/pages/integration/badges";
import { InviteModal, SentNotice } from "@/app/pages/integration/InviteModal";
import { sessionText } from "@/app/pages/integration/sessionText";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { BACK_LINK, formatDay, formatMoment, fullName } from "@/app/pages/roles/labels";
import { Button, ErrorState, LoadingState } from "@/components/common";
import { type GuestDetail, type Invitation, type SentInvitation, useGuest } from "@/modules/integration/invites";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

const INVITATION_LABELS: Record<Invitation["status"], string> = {
  pending: "Sans réponse",
  used: "Acceptée",
  expired: "Expirée",
  cancelled: "Déclinée ou annulée, ne compte pas",
};

type Action = "accept" | "refuse" | "lift";

function ActionModal({ guest, action, onClose }: { guest: GuestDetail; action: Action; onClose: () => void }) {
  const navigate = useNavigate();
  const path = `/invites/${guest.id}`;
  if (action === "accept") {
    return (
      <ChangeModal
        title={`Valider ${fullName(guest)} comme membre`}
        description="Cette personne devient membre actif tout de suite, et reçoit un mail. Son compte ne change pas."
        submitLabel="Valider comme membre"
        reasonField={false}
        change={() => ({ method: "post", path: `${path}/validation` })}
        onClose={onClose}
        // Elle n'est plus dans les invités.
        onDone={() => navigate("/integration")}
      />
    );
  }
  if (action === "refuse") {
    return (
      <ChangeModal
        title={`Refuser ${fullName(guest)}`}
        description="Cette personne reste invitée et n'est pas prévenue. Tu pourras encore la valider plus tard."
        submitLabel="Refuser"
        danger
        change={() => ({ method: "post", path: `${path}/refus` })}
        onClose={onClose}
      />
    );
  }
  return (
    <ChangeModal
      title="Autoriser une invitation de plus"
      description={`${fullName(guest)} a reçu ${guest.received} invitations sur ${guest.invitation_limit}.`}
      submitLabel="Autoriser"
      change={() => ({ method: "post", path: `${path}/invitation-supplementaire` })}
      onClose={onClose}
    />
  );
}

function Section({ title, empty, items }: { title: string; empty: string; items: ReactNode[] }) {
  return (
    <>
      <h2 className="mb-2 mt-6 text-lg font-semibold">{title}</h2>
      {items.length === 0 ? (
        <p className="text-sm text-ui-text-muted">{empty}</p>
      ) : (
        <ul aria-label={title} className="divide-y divide-ui-border rounded-ui border border-ui-border">
          {items.map((item, index) => (
            <li key={index} className="px-4 py-2 text-sm">
              {item}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

const by = (name: string | null) => (name ? `, par ${name}` : "");

function History({ guest }: { guest: GuestDetail }) {
  return (
    <>
      <Section
        title="Invitations"
        empty="Aucune invitation."
        items={guest.invitations.map((item) => (
          <>
            <span className="font-semibold">{item.session_title}</span>
            {item.session_date && ` (${formatDay(item.session_date)})`} : {INVITATION_LABELS[item.status]}
          </>
        ))}
      />
      <Section
        title="Décisions"
        empty="Aucune décision."
        items={guest.decisions.map((item) => (
          <>
            {item.decision === "refused" ? "Refus" : "Validation"} le {formatMoment(item.decided_at)}
            {by(item.decided_by_name)}.{item.reason && ` Raison : ${item.reason}`}
          </>
        ))}
      />
      {guest.exceptions.length > 0 && (
        <Section
          title="Invitations en plus"
          empty=""
          items={guest.exceptions.map((item) => (
            <>
              Accordée le {formatMoment(item.created_at)}
              {by(item.granted_by_name)}. Raison : {item.reason}
            </>
          ))}
        />
      )}
    </>
  );
}

/** « Inviter de nouveau », tant que la personne n'est pas refusée et qu'il lui reste une invitation. */
function InviteAgain({ guest }: { guest: GuestDetail }) {
  const [inviting, setInviting] = useState(false);
  const [sent, setSent] = useState<SentInvitation | null>(null);
  return (
    <>
      {sent && <SentNotice sent={sent} email={guest.email} />}
      {guest.permissions.decide && guest.state !== "refused" && guest.remaining > 0 && (
        <Button variant="secondary" className="mb-4" onClick={() => setInviting(true)}>
          Inviter à une autre séance
        </Button>
      )}
      {inviting && <InviteModal email={guest.email} onClose={() => setInviting(false)} onSent={setSent} />}
    </>
  );
}

/** Fiche d'un invité (EB-035). */
export function GuestPage() {
  const { guestId = "" } = useParams();
  const { data, isPending, isError, error, refetch } = useGuest(guestId);
  const [action, setAction] = useState<Action | null>(null);
  if (isPending) return <LoadingState />;
  if (isError) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState title={apiErrorMessage(error, "L'invité n'a pas pu être chargé.")} onRetry={() => void refetch()} />
    );
  }
  const { decide, lift_limit } = data.permissions;
  return (
    <section>
      <Link to="/integration" className={BACK_LINK}>
        Tous les invités
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {fullName(data)}
        <StateBadge state={data.state} />
      </h1>
      {(decide || lift_limit) && (
        <div className="mb-4 flex flex-wrap gap-3">
          {decide && <Button onClick={() => setAction("accept")}>Valider comme membre</Button>}
          {decide && data.state !== "refused" && (
            <Button variant="danger" onClick={() => setAction("refuse")}>
              Refuser
            </Button>
          )}
          {lift_limit && (
            <Button variant="secondary" onClick={() => setAction("lift")}>
              Autoriser une invitation de plus
            </Button>
          )}
        </div>
      )}
      <InviteAgain guest={data} />
      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[12rem_1fr]">
        <dt className="font-semibold">Adresse mail</dt>
        <dd className="break-words">{data.email}</dd>
        {data.phone && (
          <>
            <dt className="font-semibold">Téléphone</dt>
            <dd>{data.phone}</dd>
          </>
        )}
        <dt className="font-semibold">Dernière séance</dt>
        <dd>{sessionText(data.session_title, data.session_date)}</dd>
        <dt className="font-semibold">Invitations reçues</dt>
        <dd>
          <InvitationCount guest={data} />
        </dd>
        <dt className="font-semibold">Séances suivies</dt>
        <dd>{data.attended_count}</dd>
      </dl>
      <History guest={data} />
      {action && <ActionModal guest={data} action={action} onClose={() => setAction(null)} />}
    </section>
  );
}
