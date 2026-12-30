import type { ReactNode } from "react";

import { APPS, authorName, lineTitle } from "@/app/pages/journal/labels";
import { formatMoment } from "@/app/pages/roles/labels";
import { Button, cx, ErrorState, LoadingState, Modal } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type JournalDetail, type JournalField, type JournalLine, useJournalLine } from "@/modules/socle/journal";

/** Une ligne du journal, avec l'avant et l'après. L'API a déjà masqué les données sensibles. */
export function JournalDetailModal({ line, onClose }: { line: JournalLine; onClose: () => void }) {
  const { data, isError, error, refetch } = useJournalLine(line.id);
  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={lineTitle(line)}
      footer={
        <Button variant="secondary" onClick={onClose}>
          Fermer
        </Button>
      }
    >
      <dl className="grid grid-cols-[auto,1fr] gap-x-4 gap-y-1 text-sm">
        <Info label="Date">{formatMoment(line.at)}</Info>
        <Info label="Auteur">{authorName(line)}</Info>
        <Info label="Application">{line.app ? APPS[line.app] : "Non renseignée"}</Info>
        {line.target && <Info label="Personne">{line.target.name}</Info>}
        <Info label="Table">{line.module ? `${line.module} · ${line.table}` : line.table}</Info>
        <Info label="Raison">{line.reason ?? "Non renseignée"}</Info>
      </dl>
      <h3 className="mb-2 mt-6 font-semibold">{HEADINGS[line.action]}</h3>
      {isError ? (
        <ErrorState
          description={apiErrorMessage(error, "Le détail n'a pas pu être chargé.")}
          onRetry={() => void refetch()}
        />
      ) : data ? (
        <Fields detail={data} />
      ) : (
        <LoadingState />
      )}
    </Modal>
  );
}

const HEADINGS: Record<JournalLine["action"], string> = {
  insert: "Champs remplis",
  update: "Champs changés",
  delete: "Champs avant la suppression",
};

function Info({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-ui-text-muted">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </>
  );
}

function Fields({ detail }: { detail: JournalDetail }) {
  if (detail.fields.length === 0) {
    return <p className="text-sm text-ui-text-muted">Aucun champ à montrer.</p>;
  }
  return (
    <>
      <ul aria-label="Champs" className="divide-y divide-ui-border rounded-ui border border-ui-border text-sm">
        {detail.fields.map((field) => (
          <li key={field.label} className="grid gap-x-4 gap-y-1 px-4 py-3 sm:grid-cols-3">
            <p className="font-semibold">{field.label}</p>
            {detail.action !== "insert" && (
              <Value label="Avant" value={field.before} field={field} wide={detail.action === "delete"} />
            )}
            {detail.action !== "delete" && (
              <Value label="Après" value={field.after} field={field} wide={detail.action === "insert"} />
            )}
          </li>
        ))}
      </ul>
      {detail.fields.some((field) => field.masked) && (
        <p className="mt-2 text-xs text-ui-text-muted">Les valeurs en italique sont masquées.</p>
      )}
    </>
  );
}

function Value({
  label,
  value,
  field,
  wide,
}: {
  label: string;
  value: string | null;
  field: JournalField;
  /** Seule valeur de la ligne : inutile de dire avant ou après. */
  wide: boolean;
}) {
  return (
    <p className={cx("min-w-0 whitespace-pre-wrap break-words", wide && "sm:col-span-2")}>
      {!wide && <span className="block text-xs text-ui-text-muted">{label}</span>}
      {value === null ? (
        <span className="text-ui-text-muted">Vide</span>
      ) : field.masked ? (
        <em className="text-ui-text-muted">{value}</em>
      ) : (
        value
      )}
    </p>
  );
}
