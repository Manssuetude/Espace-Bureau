import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { LEVEL_LABELS, MODULE_LABELS } from "@/app/pages/roles/labels";
import { SaveBar } from "@/app/pages/roles/SaveBar";
import { Icon } from "@/app/shell/Icon";
import { Badge, Checkbox, Select } from "@/components/common";
import type { CatalogPart, Level, RoleDetail } from "@/modules/socle/roles";

const LEVEL_OPTIONS = (["none", "read", "write"] as const).map((level) => ({
  value: level,
  label: LEVEL_LABELS[level],
}));
const keyOf = (right: { module: string; part: string }) => `${right.module}.${right.part}`;

function PartField({
  part,
  role,
  level,
  onChange,
}: {
  part: CatalogPart;
  role: RoleDetail;
  level: Level;
  onChange: (level: Level) => void;
}) {
  if (part.kind === "special") {
    return (
      <Checkbox
        label={part.label}
        hint="Droit spécial"
        checked={level === "write"}
        disabled={role.archived_at !== null}
        onChange={(event) => onChange(event.target.checked ? "write" : "none")}
      />
    );
  }
  return (
    <Select
      label={part.label}
      hint={
        part.commission_scope
          ? role.scope === "commission"
            ? "Seulement pour sa commission"
            : "Pour toutes les commissions"
          : undefined
      }
      options={LEVEL_OPTIONS}
      value={level}
      disabled={role.archived_at !== null}
      onChange={(event) => onChange(event.target.value as Level)}
    />
  );
}

interface ModuleRightsProps {
  label: string;
  role: RoleDetail;
  parts: CatalogPart[];
  savedLevel: (part: CatalogPart) => Level;
  levelOf: (part: CatalogPart) => Level;
  onChange: (part: CatalogPart, level: Level) => void;
}

function ModuleRights({ label, role, parts, savedLevel, levelOf, onChange }: ModuleRightsProps) {
  const granted = parts.filter((part) => levelOf(part) !== "none").length;
  const assignable = parts.filter((part) => !part.admin_only);
  return (
    <details
      open={parts.some((part) => savedLevel(part) !== "none")}
      className="group rounded-ui border border-ui-border"
    >
      <summary className="flex min-h-target cursor-pointer items-center gap-3 px-4 py-2 font-semibold">
        <Icon name="chevron-right" className="text-xs transition-transform group-open:rotate-90" />
        <span className="flex-1">{label}</span>
        <Badge tone={granted > 0 ? "info" : "neutral"}>
          {granted === 0 ? "Aucun droit" : `${granted} droit${granted > 1 ? "s" : ""}`}
        </Badge>
      </summary>
      <div className="grid gap-4 border-t border-ui-border p-4 sm:grid-cols-2">
        {assignable.length === 0 && (
          <p className="text-sm text-ui-text-muted">Réservé au rôle Admin : ne se donne pas à un autre rôle.</p>
        )}
        {assignable.map((part) => (
          <PartField
            key={part.part}
            part={part}
            role={role}
            level={levelOf(part)}
            onChange={(level) => onChange(part, level)}
          />
        ))}
      </div>
    </details>
  );
}

/** Droits d'un rôle, module par module. Seules les cases modifiées sont envoyées. */
export function RightsGrid({ role, parts }: { role: RoleDetail; parts: CatalogPart[] }) {
  const [changes, setChanges] = useState<Record<string, Level>>({});
  const [saving, setSaving] = useState(false);
  const saved = Object.fromEntries(role.rights.map((right) => [keyOf(right), right.level]));
  const savedLevel = (part: CatalogPart): Level => saved[keyOf(part)] ?? "none";
  const levelOf = (part: CatalogPart): Level => changes[keyOf(part)] ?? savedLevel(part);
  const changed = parts.filter((part) => levelOf(part) !== savedLevel(part));

  return (
    <>
      <div className="space-y-3">
        {Object.entries(MODULE_LABELS).map(([module, label]) => {
          const ofModule = parts.filter((part) => part.module === module);
          if (ofModule.length === 0) return null;
          return (
            <ModuleRights
              key={module}
              label={label}
              role={role}
              parts={ofModule}
              savedLevel={savedLevel}
              levelOf={levelOf}
              onChange={(part, level) => setChanges((current) => ({ ...current, [keyOf(part)]: level }))}
            />
          );
        })}
      </div>
      {changed.length > 0 && (
        <SaveBar onCancel={() => setChanges({})} onSave={() => setSaving(true)}>
          {changed.length === 1 ? "1 droit modifié" : `${changed.length} droits modifiés`}, pas encore enregistré
          {changed.length > 1 && "s"}
        </SaveBar>
      )}
      {saving && (
        <ChangeModal
          title="Enregistrer les droits"
          description={`Les personnes qui ont le rôle ${role.name} sont concernées tout de suite.`}
          submitLabel="Enregistrer"
          change={() => ({
            method: "patch",
            path: `/roles/${role.id}/droits`,
            body: { rights: changed.map((part) => ({ module: part.module, part: part.part, level: levelOf(part) })) },
          })}
          onClose={() => setSaving(false)}
        >
          <ul aria-label="Droits modifiés" className="space-y-1">
            {changed.map((part) => (
              <li key={keyOf(part)}>
                <span className="font-semibold">{part.label}</span> : {LEVEL_LABELS[savedLevel(part)]} →{" "}
                {LEVEL_LABELS[levelOf(part)]}
              </li>
            ))}
          </ul>
        </ChangeModal>
      )}
    </>
  );
}
