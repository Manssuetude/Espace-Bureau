import { SHOW_DEV_PAGES } from "@/app/devPages";
import type { MyRights } from "@/modules/socle/api";

/**
 * Entrées de navigation (EB-014) : la seule liste, utilisée par le menu, la barre du bas, la page
 * « Plus » et le contrôle d'accès aux pages. Le front masque, il n'autorise jamais : chaque route
 * de l'API revérifie le droit.
 */
export interface NavigationEntry {
  id: string;
  path: string;
  label: string;
  /** Nom de l'icône Font Awesome « solid », sans le préfixe fa-. */
  icon: string;
  /** Lecture exigée sur au moins une des parties (toutes celles du module si `parts` est absent). */
  right?: { module: string; parts?: readonly string[] };
  /** Réservée à l'admin, quels que soient les droits. */
  adminOnly?: boolean;
  /** Visible dès qu'un onglet de l'écran Paramètres l'est, d'après l'API (EB-015). */
  settings?: boolean;
}

export const NAVIGATION: readonly NavigationEntry[] = [
  { id: "accueil", path: "/", label: "Accueil", icon: "house" },
  {
    id: "seances",
    path: "/seances",
    label: "Séances",
    icon: "calendar-days",
    right: { module: "seances", parts: ["seances", "programme", "sondages", "apres_seance", "awards"] },
  },
  {
    id: "commissions",
    path: "/commissions",
    label: "Commissions",
    icon: "people-group",
    right: { module: "seances", parts: ["commissions", "ma_commission"] },
  },
  {
    id: "membres",
    path: "/membres",
    label: "Membres",
    icon: "users",
    right: { module: "secretariat", parts: ["membres"] },
  },
  {
    id: "integration",
    path: "/integration",
    label: "Intégration",
    icon: "user-plus",
    right: { module: "integration" },
  },
  {
    id: "secretariat",
    path: "/secretariat",
    label: "Secrétariat",
    icon: "folder-open",
    right: { module: "secretariat", parts: ["documents", "comptes_rendus_bureau", "retours"] },
  },
  { id: "annonces", path: "/annonces", label: "Annonces", icon: "bullhorn", right: { module: "annonces" } },
  {
    id: "tresorerie",
    path: "/tresorerie",
    label: "Trésorerie",
    icon: "coins",
    // Ni les simulations ni les demandes de budget des responsables n'ouvrent ce menu (COM-016).
    right: { module: "tresorerie", parts: ["operations", "cotisations", "budget", "cloture", "recouvrement"] },
  },
  {
    id: "pilotage",
    path: "/pilotage",
    label: "Pilotage",
    icon: "gauge-high",
    // `parametres` ne se donne plus et n'ouvre rien (EB-015).
    right: { module: "pilotage", parts: ["sante_em", "bilan_mensuel"] },
  },
  { id: "engagement", path: "/engagement", label: "Engagement", icon: "chart-line", right: { module: "engagement" } },
  { id: "projets", path: "/projets", label: "Projets", icon: "list-check", right: { module: "projets" } },
  { id: "parametres", path: "/parametres", label: "Paramètres", icon: "gear", settings: true },
  { id: "roles", path: "/roles", label: "Rôles et droits", icon: "user-shield", adminOnly: true },
  { id: "journal", path: "/journal", label: "Journal", icon: "clock-rotate-left", adminOnly: true },
  // Outils de dev (EB-019) : absents du build de production.
  ...(SHOW_DEV_PAGES
    ? [{ id: "outils_dev", path: "/dev/outils", label: "Outils de dev", icon: "wrench", adminOnly: true }]
    : []),
];

/** Lecture (ou plus) sur au moins une des parties, toutes commissions confondues. L'admin voit tout. */
export function canRead(rights: MyRights, module: string, parts?: readonly string[]): boolean {
  return (
    rights.is_admin ||
    rights.rights.some(
      (right) =>
        right.module === module && right.level !== "none" && (parts === undefined || parts.includes(right.part)),
    )
  );
}

/** Modification sur une partie, pour toutes les commissions. */
export function canWrite(rights: MyRights, module: string, part: string): boolean {
  return (
    rights.is_admin ||
    rights.rights.some(
      (right) =>
        right.module === module && right.part === part && right.level === "write" && right.commission_id === null,
    )
  );
}

export function canOpen(rights: MyRights, entry: NavigationEntry): boolean {
  if (entry.adminOnly) {
    return rights.is_admin;
  }
  if (entry.settings) {
    return rights.settings_tabs.length > 0;
  }
  return entry.right === undefined || canRead(rights, entry.right.module, entry.right.parts);
}

export function visibleEntries(rights: MyRights): NavigationEntry[] {
  return NAVIGATION.filter((entry) => canOpen(rights, entry));
}

/** Barre du bas sur téléphone : calculée par l'API (`navigation`), le reste passe dans « Plus ». */
export function splitForPhone(rights: MyRights): { bar: NavigationEntry[]; more: NavigationEntry[] } {
  const inBar = (entry: NavigationEntry) => rights.navigation.some((id) => id === entry.id);
  const visible = visibleEntries(rights);
  return { bar: visible.filter(inBar), more: visible.filter((entry) => !inBar(entry)) };
}
