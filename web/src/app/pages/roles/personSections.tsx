import { Link } from "react-router-dom";

import {
  BACK_LINK,
  formatDay,
  formatLastDay,
  formatMoment,
  LEVEL_LABELS,
  MODULE_LABELS,
} from "@/app/pages/roles/labels";
import { historyOf, rightName, withCommission } from "@/app/pages/roles/history";
import { Icon } from "@/app/shell/Icon";
import { Badge, Button } from "@/components/common";
import type { Assignment, CatalogPart, OneOffRight, PersonDetail } from "@/modules/socle/roles";

/** Parties de la fiche d'une personne (PersonDetailPage). */

const LIST = "divide-y divide-ui-border rounded-ui border border-ui-border text-sm";
const NONE = "text-sm text-ui-text-muted";

/** Fenêtre à ouvrir. */
export type PersonAction =
  | { kind: "assign"; roleId: string }
  | { kind: "right" | "account" }
  | { kind: "end"; assignment: Assignment }
  | { kind: "revoke"; right: OneOffRight };

interface SectionProps {
  person: PersonDetail;
  onOpen: (action: PersonAction) => void;
}
/** `isMe` : l'admin connecté regarde sa propre fiche. */
type OwnSectionProps = SectionProps & { isMe: boolean };

export function AddressSection({ person, isMe, onOpen }: OwnSectionProps) {
  return (
    <>
      <h2 className="mb-2 mt-8 text-lg font-semibold">Adresse de connexion</h2>
      <div className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 break-all text-sm">{person.workspace_email ?? "Aucune adresse reliée."}</p>
        {isMe ? (
          <p className={NONE}>Seul un autre admin peut changer ton adresse.</p>
        ) : (
          person.is_active_member && (
            <Button variant="secondary" size="sm" onClick={() => onOpen({ kind: "account" })}>
              {person.workspace_email ? "Corriger l'adresse" : "Relier une adresse"}
            </Button>
          )
        )}
      </div>
    </>
  );
}

export function RolesSection({ person, isMe, onOpen }: OwnSectionProps) {
  const assignments = person.assignments.filter((item) => item.state !== "termine");
  return (
    <>
      <div className="mb-2 mt-8 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Rôles</h2>
        {person.is_active_member && (
          <Button size="sm" onClick={() => onOpen({ kind: "assign", roleId: "" })}>
            Attribuer un rôle
          </Button>
        )}
      </div>
      {assignments.length === 0 ? (
        <p className={NONE}>Aucun rôle en cours.</p>
      ) : (
        <ul aria-label="Rôles" className={LIST}>
          {assignments.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="font-semibold">
                  <Link to={`/roles/${item.role_id}`} className="inline-flex min-h-target items-center">
                    {item.role_name}
                  </Link>
                  {item.commission_name && ` (${item.commission_name})`}{" "}
                  {item.state === "a_venir" && <Badge tone="info">À venir</Badge>}
                </p>
                <p className="text-ui-text-muted">
                  À partir du {formatDay(item.starts_on)}
                  {item.ends_on ? `, jusqu'au ${formatDay(item.ends_on)}` : ", sans date de fin"}
                </p>
              </div>
              {isMe && item.role_is_admin ? (
                <p className={NONE}>Seul un autre admin peut te le retirer.</p>
              ) : (
                <Button
                  variant="secondary"
                  size="sm"
                  aria-label={`Terminer le rôle ${item.role_name}`}
                  onClick={() => onOpen({ kind: "end", assignment: item })}
                >
                  Terminer
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export function OneOffRightsSection({ person, onOpen }: SectionProps) {
  const oneOffRights = person.one_off_rights.filter((item) => item.state !== "termine");
  return (
    <>
      <div className="mb-2 mt-8 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Droits ponctuels</h2>
        {person.is_active_member && (
          <Button variant="secondary" size="sm" onClick={() => onOpen({ kind: "right" })}>
            Donner un droit
          </Button>
        )}
      </div>
      {oneOffRights.length === 0 ? (
        <p className={NONE}>Aucun droit ponctuel en cours.</p>
      ) : (
        <ul aria-label="Droits ponctuels" className={LIST}>
          {oneOffRights.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{rightName(item)}</p>
                <p className="text-ui-text-muted">
                  {LEVEL_LABELS[item.level]}
                  {item.expires_at ? `, jusqu'au ${formatLastDay(item.expires_at)}` : ", sans date de fin"}
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                aria-label={`Révoquer le droit ${rightName(item)}`}
                onClick={() => onOpen({ kind: "revoke", right: item })}
              >
                Révoquer
              </Button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export function EffectiveRightsSection({ person, parts }: { person: PersonDetail; parts?: CatalogPart[] }) {
  const partLabel = (module: string, part: string) =>
    parts?.find((item) => item.module === module && item.part === part)?.label ?? part;
  return (
    <>
      <h2 className="mb-2 mt-8 text-lg font-semibold">Droits obtenus</h2>
      {person.is_admin ? (
        <p className={NONE}>Tous les droits, par le rôle Admin.</p>
      ) : person.effective_rights.length === 0 ? (
        <p className={NONE}>Aucun droit.</p>
      ) : (
        <details className="group rounded-ui border border-ui-border text-sm">
          <summary className="flex min-h-target cursor-pointer items-center gap-3 px-4 font-semibold">
            <Icon name="chevron-right" className="text-xs transition-transform group-open:rotate-90" />
            Voir les {person.effective_rights.length} droits, rôles et droits ponctuels cumulés
          </summary>
          <ul aria-label="Droits obtenus" className="divide-y divide-ui-border border-t border-ui-border">
            {person.effective_rights.map((right) => (
              <li
                key={`${right.module}.${right.part}.${right.commission_name ?? ""}`}
                className="flex items-center gap-3 px-4 py-2"
              >
                <span className="min-w-0 flex-1">
                  {MODULE_LABELS[right.module] ?? right.module} ·{" "}
                  {withCommission(partLabel(right.module, right.part), right.commission_name)}
                </span>
                <Badge tone={right.level === "write" ? "info" : "neutral"}>{LEVEL_LABELS[right.level]}</Badge>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

export function HistorySection({ person }: { person: PersonDetail }) {
  const history = historyOf(person);
  return (
    <>
      <div className="mb-2 mt-8 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Historique</h2>
        <Link to={`/journal?personne=${person.user_id}`} className={BACK_LINK}>
          Voir dans le journal
        </Link>
      </div>
      {history.length === 0 ? (
        <p className={NONE}>Aucun changement.</p>
      ) : (
        <ol aria-label="Historique" className={LIST}>
          {history.map((line) => (
            <li key={line.key} className="px-4 py-3">
              <p className="font-semibold">{line.title}</p>
              <p className="text-ui-text-muted">
                {formatMoment(line.at)}, par {line.author}
              </p>
              {line.reason && <p>Raison : {line.reason}</p>}
            </li>
          ))}
        </ol>
      )}
    </>
  );
}
