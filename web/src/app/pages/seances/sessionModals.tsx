import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { todayInParis } from "@/app/pages/roles/labels";
import { shortTime } from "@/app/pages/seances/labels";
import { Banner, Checkbox, ErrorState, LoadingState, Modal, Select, TextArea, TextField } from "@/components/common";
import { type SessionDetail, type SessionForm, useSessionForm } from "@/modules/seances/seances";
import { apiErrorMessage } from "@/modules/socle/api";

const MAX_PLACES = 200;

interface FormProps {
  /** Absente : nouvelle séance. */
  session?: SessionDetail;
  /** Thème gagnant d'un vote : la séance le prend, et son titre est proposé. */
  winner?: { theme_id: string; title: string };
  onClose: () => void;
  onDone?: (id: string | null) => void;
}

function SessionFields({ session, winner, form, onClose, onDone }: FormProps & { form: SessionForm }) {
  const [fields, setFields] = useState({
    title: session?.title ?? winner?.title ?? "",
    theme: session?.theme ?? "",
    theme_description: "",
    description: session?.description ?? "",
    type: session?.type ?? form.types[0]?.value ?? "",
    date: session?.date ?? "",
    start_time: shortTime(session?.start_time ?? null),
    end_time: shortTime(session?.end_time ?? null),
    location_id: session?.location_id ?? "",
    is_online: session?.is_online ?? false,
    places: String(session?.max_participants ?? form.default_places),
  });
  const [checked, setChecked] = useState(false);
  const set = (change: Partial<typeof fields>) => setFields({ ...fields, ...change });

  const asksTheme = !session && !winner;
  // Une séance garde son type, même s'il n'est plus proposé.
  const types =
    !session || form.types.some(({ value }) => value === session.type)
      ? form.types
      : [{ value: session.type, label: session.type_label }, ...form.types];
  // De même pour sa salle, archivée depuis.
  const locations = form.locations.map(({ id, name }) => ({ value: id, label: name }));
  if (session?.location_id && !locations.some(({ value }) => value === session.location_id)) {
    locations.unshift({ value: session.location_id, label: `${session.location_name} (archivée)` });
  }

  const places = Number(fields.places);
  const registered = session?.registered_count ?? 0;
  const minimum = Math.max(1, registered);
  const errors = {
    title: !fields.title.trim() && "Le titre est obligatoire.",
    theme: asksTheme && !fields.theme.trim() && "Le thème est obligatoire.",
    theme_description: asksTheme && !fields.theme_description.trim() && "La description du thème est obligatoire.",
    date: !fields.date && "La date est obligatoire.",
    start_time: !fields.start_time && "L'heure de début est obligatoire.",
    end_time:
      (!fields.end_time && "L'heure de fin est obligatoire.") ||
      (fields.end_time <= fields.start_time && "La fin doit être après le début."),
    places:
      !(Number.isInteger(places) && places >= minimum && places <= MAX_PLACES) &&
      `Indique un nombre de ${minimum} à ${MAX_PLACES}.`,
  };
  const error = (name: keyof typeof errors) => (checked && errors[name]) || undefined;

  return (
    <ChangeModal
      title={session ? "Modifier la séance" : "Nouvelle séance"}
      submitLabel={session ? "Enregistrer" : "Créer la séance"}
      reasonField={session ? undefined : false}
      validate={() => {
        setChecked(true);
        return !Object.values(errors).some(Boolean);
      }}
      change={() => {
        const { places: _, location_id, theme, theme_description, ...body } = fields;
        const chosen = winner
          ? { winning_theme_id: winner.theme_id }
          : { new_theme: { title: theme, description: theme_description } };
        return {
          method: session ? "patch" : "post",
          path: session ? `/seances/${session.id}` : "/seances",
          body: {
            ...body,
            ...(session ? { theme } : chosen),
            location_id: fields.is_online ? null : location_id || null,
            max_participants: places,
          },
        };
      }}
      onClose={onClose}
      onDone={onDone}
    >
      {registered > 0 && (
        <Banner tone="info">
          {registered} {registered > 1 ? "personnes sont inscrites" : "personne est inscrite"}. Une modification ne les
          prévient pas : pour une nouvelle date ou un nouveau lieu, pense à leur écrire.
        </Banner>
      )}
      <TextField
        label="Titre"
        required
        maxLength={255}
        value={fields.title}
        onChange={(event) => set({ title: event.target.value })}
        error={error("title")}
      />
      {winner ? (
        <p className="text-sm">
          <span className="font-semibold">Thème</span> : {winner.title}, gagnant du vote
        </p>
      ) : (
        <TextField
          label="Thème"
          required={asksTheme}
          autoComplete="off"
          maxLength={255}
          value={fields.theme}
          onChange={(event) => set({ theme: event.target.value })}
          error={error("theme")}
          hint={asksTheme ? "Un nouveau thème, créé avec la séance." : undefined}
        />
      )}
      {asksTheme && (
        <TextArea
          label="Description du thème"
          required
          rows={2}
          maxLength={2000}
          value={fields.theme_description}
          onChange={(event) => set({ theme_description: event.target.value })}
          error={error("theme_description")}
        />
      )}
      <Select
        label="Type"
        required
        options={types}
        value={fields.type}
        onChange={(event) => set({ type: event.target.value })}
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          type="date"
          label="Date"
          required
          min={todayInParis()}
          value={fields.date}
          onChange={(event) => set({ date: event.target.value })}
          error={error("date")}
        />
        <TextField
          type="time"
          label="Début"
          required
          value={fields.start_time}
          onChange={(event) => set({ start_time: event.target.value })}
          error={error("start_time")}
        />
        <TextField
          type="time"
          label="Fin"
          required
          value={fields.end_time}
          onChange={(event) => set({ end_time: event.target.value })}
          error={error("end_time")}
        />
      </div>
      <Checkbox
        label="Séance en ligne"
        checked={fields.is_online}
        onChange={(event) => set({ is_online: event.target.checked })}
      />
      {!fields.is_online && (
        <Select
          label="Salle"
          placeholder="À préciser plus tard"
          options={locations}
          value={fields.location_id}
          onChange={(event) => set({ location_id: event.target.value })}
        />
      )}
      <TextField
        type="number"
        inputMode="numeric"
        label="Nombre de places"
        required
        min={minimum}
        max={MAX_PLACES}
        value={fields.places}
        onChange={(event) => set({ places: event.target.value })}
        error={error("places")}
      />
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
