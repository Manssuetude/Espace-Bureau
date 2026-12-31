import { useId, useState } from "react";

import { countFilters, type FilterName, withFilter } from "@/app/pages/journal/filters";
import { PersonPicker } from "@/app/pages/roles/PersonPicker";
import { todayInParis } from "@/app/pages/roles/labels";
import { Button, Checkbox, cx, Select, TextField } from "@/components/common";
import { type JournalOptions, type JournalPage, useJournalOptions, usePeopleSearch } from "@/modules/socle/journal";

interface JournalFiltersProps {
  search: URLSearchParams;
  onChange: (search: URLSearchParams) => void;
  /** Noms des personnes et du rôle choisis, renvoyés par l'API avec la liste. */
  names?: Pick<JournalPage, "person" | "author" | "role">;
}

/** Filtres, repliés sur téléphone derrière un bouton qui donne leur nombre. */
export function JournalFilters({ search, onChange, names }: JournalFiltersProps) {
  const panelId = useId();
  const [open, setOpen] = useState(false);
  const [picking, setPicking] = useState<"personne" | "auteur" | null>(null);
  const options = useJournalOptions();
  const count = countFilters(search);
  const value = (name: FilterName) => search.get(name) ?? "";
  const set = (name: FilterName, next: string) => onChange(withFilter(search, name, next));

  const person = (name: "personne" | "auteur", label: string, chosen: string | undefined) => (
    <PickedFilter
      label={label}
      chosen={value(name) ? (chosen ?? "…") : null}
      onPick={() => setPicking(name)}
      onClear={() => set(name, "")}
    />
  );

  return (
    <div className="mb-4">
      <Button
        variant="secondary"
        className="md:hidden"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen(!open)}
      >
        {count > 0 ? `Filtres (${count})` : "Filtres"}
      </Button>
      <div id={panelId} className={cx("mt-3 md:mt-0 md:block", !open && "hidden")}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {person("personne", "Personne", names?.person?.name)}
          {person("auteur", "Auteur", names?.author?.name)}
          <LineFilters options={options.data} value={value} set={set} />
          {value("role") && <PickedFilter label="Rôle" chosen={names?.role ?? "…"} onClear={() => set("role", "")} />}
        </div>
        <OtherFilters
          automatic={value("automatiques") !== ""}
          onAutomatic={(checked) => set("automatiques", checked ? "oui" : "")}
          onClear={count > 0 ? () => onChange(new URLSearchParams()) : undefined}
        />
        {options.isError && <OptionsError onRetry={() => void options.refetch()} />}
      </div>
      {picking && (
        <PersonFilterPicker
          picking={picking}
          onPick={(userId) => {
            set(picking, userId);
            setPicking(null);
          }}
          onClose={() => setPicking(null)}
        />
      )}
    </div>
  );
}

function PickedFilter({
  label,
  chosen,
  onPick,
  onClear,
}: {
  label: string;
  chosen: string | null;
  onPick?: () => void;
  onClear: () => void;
}) {
  return (
    <div role="group" aria-label={label}>
      <p className="mb-1.5 text-sm font-semibold text-ui-text-label">{label}</p>
      {chosen === null ? (
        <Button variant="secondary" className="w-full" onClick={onPick}>
          Choisir
        </Button>
      ) : (
        <div className="flex min-h-target items-center gap-2">
          <span className="min-w-0 flex-1 truncate text-sm">{chosen}</span>
          <Button variant="secondary" size="sm" aria-label={`Retirer le filtre ${label}`} onClick={onClear}>
            Retirer
          </Button>
        </div>
      )}
    </div>
  );
}

/** Module, table, action et période. */
function LineFilters({
  options,
  value,
  set,
}: {
  options?: JournalOptions;
  value: (name: FilterName) => string;
  set: (name: FilterName, next: string) => void;
}) {
  const tables = (options?.tables ?? []).filter((table) => !value("module") || table.module === value("module"));
  return (
    <>
      <Select
        label="Module"
        placeholder="Tous"
        options={options?.modules ?? []}
        value={value("module")}
        onChange={(event) => set("module", event.target.value)}
      />
      <Select
        label="Table"
        placeholder="Toutes"
        options={tables}
        value={value("table")}
        onChange={(event) => set("table", event.target.value)}
      />
      <Select
        label="Action"
        placeholder="Toutes"
        options={options?.actions ?? []}
        value={value("action")}
        onChange={(event) => set("action", event.target.value)}
      />
      <TextField
        type="date"
        label="Du"
        max={value("au") || todayInParis()}
        value={value("du")}
        onChange={(event) => set("du", event.target.value)}
      />
      <TextField
        type="date"
        label="Au"
        min={value("du") || undefined}
        value={value("au")}
        onChange={(event) => set("au", event.target.value)}
      />
    </>
  );
}

function OtherFilters({
  automatic,
  onAutomatic,
  onClear,
}: {
  automatic: boolean;
  onAutomatic: (checked: boolean) => void;
  /** Absente : aucun filtre à effacer. */
  onClear?: () => void;
}) {
  return (
    <div className="mt-2 flex flex-wrap items-center gap-x-6 gap-y-2">
      <Checkbox
        label="Afficher les connexions et les tâches automatiques"
        checked={automatic}
        onChange={(event) => onAutomatic(event.target.checked)}
      />
      {onClear && (
        <Button variant="secondary" size="sm" onClick={onClear}>
          Effacer les filtres
        </Button>
      )}
    </div>
  );
}

function OptionsError({ onRetry }: { onRetry: () => void }) {
  return (
    <p role="alert" className="mt-2 text-sm text-ui-danger">
      Les listes de modules et de tables n'ont pas pu être chargées.{" "}
      <button type="button" className="min-h-target font-semibold underline" onClick={onRetry}>
        Réessayer
      </button>
    </p>
  );
}

function PersonFilterPicker({
  picking,
  onPick,
  onClose,
}: {
  picking: "personne" | "auteur";
  onPick: (userId: string) => void;
  onClose: () => void;
}) {
  return (
    <PersonPicker
      title={picking === "personne" ? "Filtrer par personne" : "Filtrer par auteur"}
      label="Nom de la personne"
      hint="Membres suspendus et invités compris, à partir de 2 lettres."
      empty="Aucune personne trouvée."
      useSearch={usePeopleSearch}
      onPick={onPick}
      onClose={onClose}
    />
  );
}
