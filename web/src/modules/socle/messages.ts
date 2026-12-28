/** Textes d'écran des erreurs de connexion, par code d'erreur de l'API (docs/conventions.md). */

const LOGIN_MESSAGES: Record<string, string> = {
  adresse_non_manssuetude: "Utilise ton adresse Manssuétude.",
  acces_refuse: "Pas d'accès à l'Espace Bureau.",
  code_invalide: "Code incorrect.",
  code_expire: "Ce code a expiré. Demande un nouveau code.",
  trop_essais: "Trop d'essais. Réessaie dans 15 minutes.",
  envoi_indisponible: "L'envoi du code est indisponible pour le moment.",
  connexion_indisponible: "Connexion indisponible pour le moment.",
};

export const DEFAULT_LOGIN_MESSAGE = "Une erreur est survenue. Réessaie.";

export function loginErrorMessage(code: string | null): string {
  return (code !== null && LOGIN_MESSAGES[code]) || DEFAULT_LOGIN_MESSAGE;
}
