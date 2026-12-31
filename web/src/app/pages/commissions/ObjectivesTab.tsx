import { useState } from "react";

import { ListTab, type State, StateBadge } from "@/app/pages/commissions/readTabs";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { Button, Select, TextField } from "@/components/common";
import {
  type CommissionDetail,
  type CommissionObjective,
  useCommissionObjectives,
} from "@/modules/seances/commissions";

type Status = CommissionObjective["status"];

const STATES: Record<Status, State> = {
  open: ["En cours", "primary"],
  reached: ["Atteint", "success"],
  missed: ["Manqué", "danger"],
  dropped: ["Abandonné", "neutral"],
};
const STATE_OPTIONS = Object.entries(STATES).map(([value, [label]]) => ({ value, label }));

/** Cette année et la suivante, plus l'année d'un objectif ancien. L'API revérifie à l'heure de Paris. */
function yearOptions(current?: number) {
  const now = new Date().getFullYear();
  const years = new Set([now, now + 1, current ?? now]);
  return [...years].sort((a, b) => a - b).map((year) => ({ value: String(year), label: String(year) }));
}

function StatusField({ value, onChange }: { value: Status; onChange: (status: Status) => void }) {
  return (
    <Select
      label="État"
      required
      options={STATE_OPTIONS}
      value={value}
      onChange={(event) => onChange(event.target.value as Status)}
      hint="Un objectif ne se supprime pas : choisis « Abandonné »."
    />
  );
}

function ObjectiveModal({
  commission,
  objective,
  onClose,
}: {
  commission: CommissionDetail;
  /** Vide pour un nouvel objectif. */
  objective: CommissionObjective | null;
  onClose: () => void;
}) {
  const [title, setTitle] = useState(objective?.title ?? "");
  const [year, setYear] = useState(String(objective?.year ?? new Date().getFullYear()));
  const [status, setStatus] = useState<Status>(objective?.status ?? "open");
  const [checked, setChecked] = useState(false);
  const path = `/commissions/${commission.id}/objectifs`;
  const fields = { title, year: Number(year) };
  return (
    <ChangeModal
      title={objective ? "Modifier l'objectif" : "Nouvel objectif"}
      description="Affiché en lecture seule dans l'Espace Membre."
      submitLabel={objective ? "Enregistrer" : "Ajouter"}
      validate={() => {
        setChecked(true);
        return title.trim() !== "";
      }}
      change={() =>
        objective
          ? { method: "patch", path: `${path}/${objective.id}`, body: { ...fields, status } }
          : { method: "post", path, body: fields }
      }
      onClose={onClose}
    >
      <TextField
        label="Objectif"
        required
        maxLength={300}
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        error={checked && !title.trim() ? "L'objectif est obligatoire." : undefined}
      />
      <Select
        label="Année"
        required
        options={yearOptions(objective?.year)}
        value={year}
        onChange={(event) => setYear(event.target.value)}
      />
      {objective && <StatusField value={status} onChange={setStatus} />}
    </ChangeModal>
  );
}

export function ObjectivesTab({ commission }: { commission: CommissionDetail }) {
  const [chosen, setChosen] = useState<CommissionObjective | "new" | null>(null);
  const editable = commission.permissions.manage_team && !commission.is_archived;
  return (
    <>
      {editable && (
        <Button className="mt-4" onClick={() => setChosen("new")}>
          Ajouter un objectif
        </Button>
      )}
      <ListTab query={useCommissionObjectives(commission.id)} label="Objectifs" empty="Aucun objectif">
        {(item) => (
          <div className="flex flex-wrap items-center gap-3">
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-center gap-2">
                <span className="text-ui-text-muted">{item.year}</span>
                <span className="break-words font-semibold">{item.title}</span>
                <StateBadge state={STATES[item.status]} />
              </p>
              {item.review && <p className="mt-1 whitespace-pre-line break-words">Bilan : {item.review}</p>}
            </div>
            {editable && (
              <Button variant="secondary" aria-label={`Modifier ${item.title}`} onClick={() => setChosen(item)}>
                Modifier
              </Button>
            )}
          </div>
        )}
      </ListTab>
      {chosen && (
        <ObjectiveModal
          commission={commission}
          objective={chosen === "new" ? null : chosen}
          onClose={() => setChosen(null)}
        />
      )}
    </>
  );
}
