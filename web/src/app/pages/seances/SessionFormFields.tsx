import { todayInParis } from "@/app/pages/roles/labels";
import { MAX_PLACES, type SessionField, type SessionValues, type Winner } from "@/app/pages/seances/sessionFields";
import { Checkbox, Select, type SelectOption, TextArea, TextField } from "@/components/common";

interface FieldsProps {
  fields: SessionValues;
  set: (change: Partial<SessionValues>) => void;
  error: (name: SessionField) => string | undefined;
}

export function TitleAndTheme({
  fields,
  set,
  error,
  winner,
  isNew,
}: FieldsProps & { winner?: Winner; isNew: boolean }) {
  const asksTheme = isNew && !winner;
  return (
    <>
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
    </>
  );
}

export function ScheduleFields({ fields, set, error }: FieldsProps) {
  return (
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
  );
}

export function PlaceFields({
  fields,
  set,
  error,
  minimum,
  locations,
}: FieldsProps & {
  minimum: number;
  locations: SelectOption[];
}) {
  return (
    <>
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
    </>
  );
}
