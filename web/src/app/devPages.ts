/**
 * Pages de développement (démonstration des composants, outils de dev) : en local, et en ligne si
 * VITE_SHOW_DEV_PAGES=true (Preview). Connue au build : quand elle est fausse, leur code n'est pas
 * dans les fichiers produits. En Production, vite.config.ts la force à fausse.
 */
export const SHOW_DEV_PAGES = import.meta.env.DEV || import.meta.env.VITE_SHOW_DEV_PAGES === "true";
