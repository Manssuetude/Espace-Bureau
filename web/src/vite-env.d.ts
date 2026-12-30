/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" affiche les pages de développement (/dev/composants, /dev/outils) : Preview seulement, jamais Production. */
  readonly VITE_SHOW_DEV_PAGES?: string;
}
