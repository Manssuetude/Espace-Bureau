import { NavLink } from "react-router-dom";

import { cx } from "@/components/common";

/** Liens vers les sous-pages d'un écran. Rien s'il n'y en a qu'une. */
export function SectionLinks({ label, sections }: { label: string; sections: { path: string; label: string }[] }) {
  if (sections.length < 2) return null;
  return (
    <nav aria-label={label} className="mb-4 flex flex-wrap gap-2">
      {sections.map((section) => (
        <NavLink
          key={section.path}
          to={section.path}
          end
          className={({ isActive }) =>
            cx(
              "inline-flex min-h-target items-center rounded-ui border px-4 text-sm font-semibold",
              isActive ? "border-ui-primary bg-ui-primary/10 text-ui-primary" : "border-ui-border text-ui-text",
            )
          }
        >
          {section.label}
        </NavLink>
      ))}
    </nav>
  );
}
