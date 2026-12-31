import { todayInParis } from "@/app/pages/roles/labels";
import type { PollState } from "@/modules/seances/sondages";
import type { QuestionType } from "@/modules/seances/apresSeance";
import type { ThemeStatus } from "@/modules/seances/themes";
import type { SessionStatus, SessionSummary, SessionType } from "@/modules/seances/seances";

export const TYPE_LABELS: Record<SessionType, string> = {
  workshop: "Atelier pratique",
  conference: "Conférence",
  group: "Séance de groupe",
  individual: "Séance individuelle",
};

export const STATUS_LABELS: Record<SessionStatus, string> = {
  upcoming: "À venir",
  ongoing: "En cours",
  completed: "Terminée",
  cancelled: "Annulée",
};

export const POLL_STATES: Record<PollState, string> = {
  draft: "Brouillon",
  scheduled: "Pas encore ouvert",
  open: "En cours",
  closed: "Terminé",
};

export const QUESTION_TYPES: Record<QuestionType, string> = {
  single_choice: "Un seul choix",
  multiple_choice: "Plusieurs choix",
  text: "Texte",
  rating: "Note de 1 à 5",
  number: "Nombre",
  date: "Date",
};

/** Jour AAAA-MM-JJ, à compter d'aujourd'hui à Paris. */
export const inDays = (days: number) => {
  const day = new Date(`${todayInParis()}T12:00:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
};

export const formatAverage = (value: number) => value.toLocaleString("fr-FR", { maximumFractionDigits: 2 });

export const THEME_STATUSES: Record<ThemeStatus, string> = {
  pending: "À trier",
  approved: "Accepté",
  rejected: "Écarté",
  current: "En cours",
};

export const optionsOf = <T extends string>(labels: Record<T, string>) =>
  (Object.entries(labels) as [T, string][]).map(([value, label]) => ({ value, label }));

/** 18:30:00 devient 18:30, le format des champs heure. */
export const shortTime = (time: string | null) => time?.slice(0, 5) ?? "";

export function hoursOf({ start_time, end_time }: Pick<SessionSummary, "start_time" | "end_time">): string {
  return [shortTime(start_time), shortTime(end_time)].filter(Boolean).join(" à ");
}

export function placeOf({ is_online, location_name }: Pick<SessionSummary, "is_online" | "location_name">): string {
  return is_online ? "En ligne" : (location_name ?? "Non renseignée");
}

/** Part entière, en pour cent. */
export const percent = (count: number, total: number) => (total === 0 ? 0 : Math.round((count * 100) / total));
