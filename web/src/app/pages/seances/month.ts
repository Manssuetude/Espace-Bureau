/** Mois du calendrier, au format AAAA-MM. Calculs en UTC sur des dates sans heure : aucun décalage. */

const LABEL = new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric", timeZone: "UTC" });
const firstDay = (month: string) => new Date(`${month}-01T00:00:00Z`);

export function monthLabel(month: string): string {
  const label = LABEL.format(firstDay(month));
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function addMonths(month: string, count: number): string {
  const day = firstDay(month);
  day.setUTCMonth(day.getUTCMonth() + count);
  return day.toISOString().slice(0, 7);
}

/** Semaines du lundi au dimanche ; `null` hors du mois. */
export function weeksOf(month: string): (string | null)[][] {
  const lastDay = new Date(firstDay(addMonths(month, 1)).getTime() - 1).getUTCDate();
  const offset = (firstDay(month).getUTCDay() + 6) % 7;
  const cells = Array.from({ length: Math.ceil((offset + lastDay) / 7) * 7 }, (_, index) => {
    const day = index - offset + 1;
    return day >= 1 && day <= lastDay ? `${month}-${String(day).padStart(2, "0")}` : null;
  });
  return Array.from({ length: cells.length / 7 }, (_, week) => cells.slice(week * 7, week * 7 + 7));
}
