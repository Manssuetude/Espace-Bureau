import type { ReactNode } from "react";

import { Button } from "@/components/common";

interface SaveBarProps {
  /** Ce qui n'est pas encore enregistré. */
  children: ReactNode;
  disabled?: boolean;
  onCancel: () => void;
  onSave: () => void;
}

/** Barre qui reste en bas de l'écran tant que des changements ne sont pas enregistrés. */
export function SaveBar({ children, disabled, onCancel, onSave }: SaveBarProps) {
  return (
    <div className="sticky bottom-20 mt-4 flex flex-wrap items-center gap-3 rounded-ui border border-ui-border bg-ui-surface p-3 shadow-lg md:bottom-4">
      <p role="status" className="flex-1 text-sm font-semibold">
        {children}
      </p>
      <Button variant="secondary" size="sm" onClick={onCancel}>
        Annuler
      </Button>
      <Button size="sm" disabled={disabled} onClick={onSave}>
        Enregistrer
      </Button>
    </div>
  );
}
