import { type FormEvent, type ReactNode, useId, useState } from "react";

import { Banner, Button, Modal, TextArea } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type Change, useRolesChange } from "@/modules/socle/roles";

interface ChangeModalProps {
  title: string;
  description?: ReactNode;
  submitLabel: string;
  danger?: boolean;
  /** Champs propres à ce changement, au-dessus de la raison. */
  children?: ReactNode;
  /** Vérifie les champs : false garde la fenêtre ouverte (les champs montrent leur erreur). */
  validate?: () => boolean;
  /** Requête à envoyer, sans la raison. */
  change: () => Omit<Change, "body"> & { body?: Record<string, unknown> };
  onClose: () => void;
  onDone?: (id: string | null) => void;
  /** Adapte le champ « Raison ». `false` : pas de raison à demander. */
  reasonField?: false | { hint: string; initial?: string };
}

const REASON_HINT =
  "Gardée dans l'historique, avec ton nom et la date. N'y mets pas de données personnelles (adresse, santé, téléphone).";

function ReasonField({
  value,
  onChange,
  hint,
  missing,
}: {
  value: string;
  onChange: (reason: string) => void;
  hint: string;
  missing: boolean;
}) {
  return (
    <TextArea
      label="Raison"
      required
      rows={3}
      maxLength={500}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      hint={hint}
      error={missing ? "Indique la raison de ce changement." : undefined}
    />
  );
}

/** Raison saisie et envoi du changement, une fois les champs et la raison vérifiés. */
function useReasonedChange({ validate, change, onClose, onDone, reasonField }: ChangeModalProps) {
  const [reason, setReason] = useState((reasonField && reasonField.initial) || "");
  const [submitted, setSubmitted] = useState(false);
  const mutation = useRolesChange();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    const valid = validate?.() ?? true;
    if (!valid || (reasonField !== false && !reason.trim())) return;
    const { method, path, body } = change();
    mutation.mutate(
      { method, path, body: reasonField === false ? { ...body } : { ...body, reason: reason.trim() } },
      {
        onSuccess: (data) => {
          onClose();
          onDone?.(data ? data.id : null);
        },
      },
    );
  };
  return { mutation, reason, setReason, missing: submitted && !reason.trim(), submit };
}

/** Tout changement passe par cette fenêtre : la raison y est obligatoire, sauf exception demandée. */
export function ChangeModal(props: ChangeModalProps) {
  const { title, description, submitLabel, danger = false, children, onClose, reasonField } = props;
  const formId = useId();
  const { mutation, reason, setReason, missing, submit } = useReasonedChange(props);

  return (
    <Modal
      open
      onClose={onClose}
      title={title}
      description={description}
      dismissible={!mutation.isPending}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Annuler
          </Button>
          <Button type="submit" form={formId} variant={danger ? "danger" : "primary"} loading={mutation.isPending}>
            {submitLabel}
          </Button>
        </>
      }
    >
      <form id={formId} noValidate onSubmit={submit} className="space-y-4">
        {mutation.isError && (
          <Banner tone="danger" title="Le changement n'a pas été enregistré">
            {apiErrorMessage(mutation.error, "L'API n'a pas répondu. Réessaie.")}
          </Banner>
        )}
        {children}
        {reasonField !== false && (
          <ReasonField value={reason} onChange={setReason} hint={reasonField?.hint ?? REASON_HINT} missing={missing} />
        )}
      </form>
    </Modal>
  );
}
