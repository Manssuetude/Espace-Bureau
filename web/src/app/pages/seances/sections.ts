/** Sous-pages de l'écran Séances, chacune avec la partie du module dont elle demande la lecture. */
export const SECTIONS = [
  { path: "/seances", label: "Séances", part: "seances" },
  { path: "/seances/themes", label: "Thèmes", part: "programme" },
  { path: "/seances/sondages", label: "Sondages", part: "programme" },
] as const;

export type Section = (typeof SECTIONS)[number];
