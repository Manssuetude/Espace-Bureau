/** Icône Font Awesome « solid », décorative : le texte ou l'aria-label du parent porte le sens. */
export function Icon({ name, className = "" }: { name: string; className?: string }) {
  return <i className={`fa-solid fa-${name} ${className}`} aria-hidden="true" />;
}
