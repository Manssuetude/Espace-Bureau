/** Sous-pages de l'écran Séances, chacune avec la partie du module dont elle demande la lecture. */
export const SECTIONS = [
  { path: "/seances", label: "Séances", part: "seances" },
  { path: "/seances/themes", label: "Thèmes", part: "programme" },
  { path: "/seances/sondages", label: "Sondages", part: "programme" },
  { path: "/seances/avis", label: "Avis", part: "apres_seance" },
  { path: "/seances/questionnaires", label: "Questionnaires", part: "apres_seance" },
  { path: "/seances/awards", label: "Awards", part: "awards" },
] as const;

export type Section = (typeof SECTIONS)[number];
