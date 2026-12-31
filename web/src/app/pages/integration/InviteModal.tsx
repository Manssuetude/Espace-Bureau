import { type FormEvent, useId, useState } from "react";

import { formatDay } from "@/app/pages/roles/labels";
import { Banner, Button, Modal, Select, TextField } from "@/components/common";
import {
  type OpenSession,
  type SentInvitation,
  useOpenSessions,
  useSendInvitation,
} from "@/modules/integration/invites";
import { apiErrorMessage } from "@/modules/socle/api";

const EMAIL_FAILURES = {
  none: "L'invitation est créée, mais aucun mail n'est parti : cette adresse n'est pas autorisée hors production.",
  failed: "L'invitation est créée, mais le mail n'est pas parti. Renvoie-le depuis la liste « En attente ».",
};

/** Résultat d'un envoi : le mail est-il parti, et la limite est-elle atteinte ? */
export function SentNotice({ sent, email }: { sent: SentInvitation; email: string }) {
  return (
    <div role="status" className="mb-4 space-y-3">
      {sent.email_status === "sent" ? (
        <Banner tone="success" title={`Invitation envoyée à ${email}`} />
      ) : (
        <Banner tone="warning" title="Mail non envoyé">
          {EMAIL_FAILURES[sent.email_status]}
        </Banner>
      )}
      {sent.remaining === 0 && (
        <Banner tone="warning" title="Dernière invitation">
          Cette personne a maintenant reçu toutes ses invitations.
        </Banner>
      )}
    </div>
  );
}

function sessionLabel(session: OpenSession): string {
  const full = session.max_participants !== null && session.registered_count >= session.max_participants;
  return `${session.title}${session.date ? ` (${formatDay(session.date)})` : ""}${full ? ", complète" : ""}`;
}

/** Inviter une personne à une séance à venir (EB-037). */
export function InviteModal({
  email: fixedEmail,
  siteRequest,
  onClose,
  onSent,
}: {
  /** Adresse d'un invité connu : elle ne se modifie pas. */
  email?: string;
  /** Demande du site acceptée par cette invitation (EB-044). */
  siteRequest?: string;
  onClose: () => void;
  onSent: (sent: SentInvitation, email: string) => void;
}) {
  const formId = useId();
  const [email, setEmail] = useState(fixedEmail ?? "");
  const [session, setSession] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const sessions = useOpenSessions(siteRequest !== undefined);
  const mutation = useSendInvitation();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    const address = email.trim();
    if (!address || !session) return;
    mutation.mutate(siteRequest ? { siteRequest, session_id: session } : { email: address, session_id: session }, {
      onSuccess: (sent) => {
        onClose();
        onSent(sent, address);
      },
    });
  };

  return (
    <Modal
      open
      onClose={onClose}
      title="Inviter à une séance"
      description="La personne reçoit un mail avec un lien personnel, valable 7 jours. Trois invitations au plus par personne."
      dismissible={!mutation.isPending}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Annuler
          </Button>
          <Button type="submit" form={formId} loading={mutation.isPending}>
            Envoyer l'invitation
          </Button>
        </>
      }
    >
      <form id={formId} noValidate onSubmit={submit} className="space-y-4">
        {mutation.isError && (
          <Banner tone="danger" title="L'invitation n'a pas été envoyée">
            {apiErrorMessage(mutation.error, "L'API n'a pas répondu. Réessaie.")}
          </Banner>
        )}
        <TextField
          label="Adresse mail"
          type="email"
          required
          maxLength={254}
          readOnly={fixedEmail !== undefined}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={submitted && !email.trim() ? "Écris l'adresse de la personne." : undefined}
        />
        <Select
          label="Séance"
          required
          value={session}
          onChange={(event) => setSession(event.target.value)}
          options={[
            { value: "", label: sessions.isPending ? "Chargement…" : "Choisir une séance" },
            ...(sessions.data ?? []).map((item) => ({ value: item.id, label: sessionLabel(item) })),
          ]}
          hint={sessions.data?.length === 0 ? "Aucune séance à venir." : undefined}
          error={
            sessions.isError
              ? "Les séances n'ont pas pu être chargées."
              : submitted && !session
                ? "Choisis une séance."
                : undefined
          }
        />
      </form>
    </Modal>
  );
}
