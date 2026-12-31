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
