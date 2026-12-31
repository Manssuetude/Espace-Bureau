import type { BadgeProps } from "@/components/common";
import type { AwardDates, AwardPhase, AwardStatus } from "@/modules/seances/awards";

export const STATUS_BADGES: Record<AwardStatus, { label: string; tone: BadgeProps["tone"] }> = {
  nomination: { label: "Nominations ouvertes", tone: "info" },
  curation: { label: "Finalistes à choisir", tone: "warning" },
  vote_scheduled: { label: "Vote à venir", tone: "neutral" },
  vote_open: { label: "Vote ouvert", tone: "success" },
  awaiting_ceremony: { label: "En attente de la cérémonie", tone: "warning" },
  results_published: { label: "Résultats publiés", tone: "success" },
  not_awarded: { label: "Sans résultat", tone: "neutral" },
};

export const PHASES: { id: AwardPhase; label: string }[] = [
  { id: "not_started", label: "À venir" },
  { id: "teasing", label: "Annonce" },
  { id: "nomination", label: "Nominations" },
  { id: "selection", label: "Sélection" },
  { id: "vote", label: "Vote" },
  { id: "ceremony_pending", label: "Cérémonie" },
  { id: "published", label: "Palmarès" },
];

export const DATE_FIELDS: { name: keyof AwardDates; label: string; hint?: string }[] = [
  { name: "teasing_start_at", label: "Début de l'annonce", hint: "Les membres voient les prix se dévoiler." },
  { name: "nomination_start_at", label: "Début des nominations" },
  { name: "nomination_end_at", label: "Fin des nominations" },
  { name: "vote_start_at", label: "Début du vote" },
  { name: "vote_end_at", label: "Fin du vote" },
];

/** Valeur d'un champ datetime-local, à l'heure de Paris, quel que soit le fuseau de l'appareil. */
export const toParisInput = (iso: string | null): string =>
  iso
    ? new Date(iso)
        .toLocaleString("sv-SE", { timeZone: "Europe/Paris", dateStyle: "short", timeStyle: "short" })
        .replace(" ", "T")
    : "";
