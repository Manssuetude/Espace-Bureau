import { shortTime } from "@/app/pages/seances/labels";
import type { SessionDetail, SessionForm } from "@/modules/seances/seances";
import type { Change } from "@/modules/socle/roles";

/** Règles du formulaire d'une séance : valeurs de départ, choix proposés, erreurs et envoi. */

export const MAX_PLACES = 200;

/** Thème gagnant d'un vote. */
export interface Winner {
  theme_id: string;
  title: string;
}

export function initialFields(form: SessionForm, session?: SessionDetail, winner?: Winner) {
  return {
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
  };
}
export type SessionValues = ReturnType<typeof initialFields>;

/** Une séance garde son type, même s'il n'est plus proposé. */
export function typeOptions(form: SessionForm, session?: SessionDetail) {
  if (!session || form.types.some(({ value }) => value === session.type)) return form.types;
  return [{ value: session.type, label: session.type_label }, ...form.types];
}

/** De même pour sa salle, archivée depuis. */
export function locationOptions(form: SessionForm, session?: SessionDetail) {
  const locations = form.locations.map(({ id, name }) => ({ value: id, label: name }));
  if (session?.location_id && !locations.some(({ value }) => value === session.location_id)) {
    locations.unshift({ value: session.location_id, label: `${session.location_name} (archivée)` });
  }
  return locations;
}

export function sessionErrors(fields: SessionValues, asksTheme: boolean, minimum: number) {
  const places = Number(fields.places);
  return {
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
}
export type SessionField = keyof ReturnType<typeof sessionErrors>;

export function sessionChange(
  fields: SessionValues,
  session?: SessionDetail,
  winner?: Winner,
): { method: Change["method"]; path: string; body: Record<string, unknown> } {
  const { places, location_id, theme, theme_description, ...body } = fields;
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
      max_participants: Number(places),
    },
  };
}
