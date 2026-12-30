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

/** Tout changement passe par cette fenêtre : la raison y est obligatoire, sauf exception demandée. */
export function ChangeModal({
  title,
  description,
  submitLabel,
  danger = false,
  children,
  validate,
  change,
  onClose,
  onDone,
  reasonField,
}: ChangeModalProps) {
  const formId = useId();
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
          <TextArea
            label="Raison"
            required
            rows={3}
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            hint={reasonField?.hint ?? REASON_HINT}
            error={submitted && !reason.trim() ? "Indique la raison de ce changement." : undefined}
          />
        )}
      </form>
    </Modal>
  );
}
