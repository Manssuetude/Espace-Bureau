import type { Level } from "@/modules/socle/roles";

/** Textes et dates des écrans de rôles (EB-009). */

export const BACK_LINK = "inline-flex min-h-target items-center text-sm font-semibold";

export const MODULE_LABELS: Record<string, string> = {
  seances: "Séances",
  integration: "Intégration",
  secretariat: "Secrétariat",
  annonces: "Annonces",
  tresorerie: "Trésorerie",
  engagement: "Engagement",
  projets: "Projets",
  pilotage: "Pilotage",
  socle: "Rôles et droits",
};

export const LEVEL_LABELS: Record<Level, string> = { none: "Aucun", read: "Lecture", write: "Modification" };

const REFUSALS: Record<string, string> = {
  adresse_non_reliee: "Aucune adresse Manssuétude reliée",
  adresse_non_manssuetude: "L'adresse reliée n'est pas une adresse @manssuetude.com",
  compte_desactive: "Compte désactivé",
  membre_suspendu: "Membre suspendu",
  aucun_role: "Aucun rôle ni droit ponctuel en cours",
};

export function refusalLabel(refusal: string | null): string {
  return (refusal !== null && REFUSALS[refusal]) || "Pas d'accès";
}

export const fullName = (person: { first_name: string; last_name: string }) =>
  `${person.first_name} ${person.last_name}`.trim();

const DAY = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeZone: "Europe/Paris" });
const MOMENT = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Europe/Paris",
});

/** Date sans heure (AAAA-MM-JJ). */
export const formatDay = (day: string) => DAY.format(new Date(`${day}T12:00:00Z`));
export const formatMoment = (moment: string) => MOMENT.format(new Date(moment));
/** Jour, à Paris, d'un moment. */
export const formatMomentDay = (moment: string) => DAY.format(new Date(moment));
/** Dernier jour inclus d'un droit qui cesse à minuit (heure de Paris). */
export const formatLastDay = (moment: string) => DAY.format(new Date(Date.parse(moment) - 1));

/** Aujourd'hui à Paris, au format des champs date. */
export const todayInParis = () => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Paris" }).format(new Date());
