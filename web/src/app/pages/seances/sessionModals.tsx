import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import {
  initialFields,
  locationOptions,
  sessionChange,
  sessionErrors,
  type SessionField,
  type SessionValues,
  typeOptions,
  type Winner,
} from "@/app/pages/seances/sessionFields";
import { PlaceFields, ScheduleFields, TitleAndTheme } from "@/app/pages/seances/SessionFormFields";
import { Banner, ErrorState, LoadingState, Modal, Select, TextArea } from "@/components/common";
import { type SessionDetail, type SessionForm, useSessionForm } from "@/modules/seances/seances";
import { apiErrorMessage } from "@/modules/socle/api";

interface FormProps {
  /** Absente : nouvelle séance. */
  session?: SessionDetail;
  /** Thème gagnant d'un vote : la séance le prend, et son titre est proposé. */
  winner?: Winner;
  onClose: () => void;
  onDone?: (id: string | null) => void;
}

function SessionFields({ session, winner, form, onClose, onDone }: FormProps & { form: SessionForm }) {
  const [fields, setFields] = useState(() => initialFields(form, session, winner));
  const [checked, setChecked] = useState(false);
  const set = (change: Partial<SessionValues>) => setFields({ ...fields, ...change });

  const asksTheme = !session && !winner;
  const registered = session?.registered_count ?? 0;
  const minimum = Math.max(1, registered);
  const errors = sessionErrors(fields, asksTheme, minimum);
  const error = (name: SessionField) => (checked && errors[name]) || undefined;
  const shared = { fields, set, error };

  return (
    <ChangeModal
      title={session ? "Modifier la séance" : "Nouvelle séance"}
      submitLabel={session ? "Enregistrer" : "Créer la séance"}
      reasonField={session ? undefined : false}
      validate={() => {
        setChecked(true);
        return !Object.values(errors).some(Boolean);
      }}
      change={() => sessionChange(fields, session, winner)}
      onClose={onClose}
      onDone={onDone}
    >
      {registered > 0 && (
        <Banner tone="info">
          {registered} {registered > 1 ? "personnes sont inscrites" : "personne est inscrite"}. Une modification ne les
          prévient pas : pour une nouvelle date ou un nouveau lieu, pense à leur écrire.
        </Banner>
      )}
      <TitleAndTheme {...shared} winner={winner} isNew={!session} />
      <Select
        label="Type"
        required
        options={typeOptions(form, session)}
        value={fields.type}
        onChange={(event) => set({ type: event.target.value })}
      />
      <ScheduleFields {...shared} />
      <PlaceFields {...shared} minimum={minimum} locations={locationOptions(form, session)} />
      <TextArea
        label="Description"
        maxLength={5000}
        value={fields.description}
        onChange={(event) => set({ description: event.target.value })}
      />
    </ChangeModal>
  );
}

/** Création ou modification d'une séance. Le programme s'écrit dans l'Espace Membre. */
export function SessionFormModal(props: FormProps) {
  const { data, isError, error, refetch } = useSessionForm();
  if (data) return <SessionFields {...props} form={data} />;
  return (
    <Modal open onClose={props.onClose} title={props.session ? "Modifier la séance" : "Nouvelle séance"}>
      {isError ? (
        <ErrorState
          title={apiErrorMessage(error, "Le formulaire n'a pas pu être chargé.")}
          onRetry={() => void refetch()}
        />
      ) : (
        <LoadingState />
      )}
    </Modal>
  );
}

export function CancelSessionModal({ session, onClose }: { session: SessionDetail; onClose: () => void }) {
  const count = session.registered_count;
  return (
    <ChangeModal
      title="Annuler la séance"
      description={`« ${session.title} » reste visible, marquée comme annulée. Cette action est définitive.`}
      submitLabel="Annuler la séance"
      danger
      reasonField={{
        hint:
          count > 0
            ? "Visible par les membres dans l'Espace Membre, et envoyée telle quelle aux personnes inscrites."
            : "Visible par les membres dans l'Espace Membre.",
      }}
      change={() => ({ method: "post", path: `/seances/${session.id}/annulation` })}
      onClose={onClose}
    >
      <Banner tone="warning">
        {count === 0
          ? "Personne n'est inscrit à cette séance."
          : `${count} ${count > 1 ? "personnes inscrites seront prévenues" : "personne inscrite sera prévenue"}.`}
      </Banner>
    </ChangeModal>
  );
}
