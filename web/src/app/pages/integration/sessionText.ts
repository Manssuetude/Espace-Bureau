import { formatDay } from "@/app/pages/roles/labels";

const NO_SESSION = "Aucune séance";

export const sessionText = (title: string | null, day: string | null) =>
  title ? `${title}${day ? ` (${formatDay(day)})` : ""}` : NO_SESSION;

/** Filtre « Séance », avec les séances présentes dans la liste. */
export function sessionFilter<T extends { session_title: string | null; session_date: string | null }>(rows: T[]) {
  const value = (row: T) => sessionText(row.session_title, row.session_date);
  const options = [...new Set(rows.map(value))].map((label) => ({ value: label, label }));
  return { options, value, allLabel: "Toutes les séances" };
}
