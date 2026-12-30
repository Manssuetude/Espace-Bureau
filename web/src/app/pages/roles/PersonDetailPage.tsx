import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import {
  BACK_LINK,
  formatDay,
  formatLastDay,
  formatMoment,
  fullName,
  LEVEL_LABELS,
  MODULE_LABELS,
  refusalLabel,
} from "@/app/pages/roles/labels";
import { historyOf, rightName, withCommission } from "@/app/pages/roles/history";
import { AssignRoleModal, LinkAccountModal, OneOffRightModal } from "@/app/pages/roles/personModals";
import { Icon } from "@/app/shell/Icon";
import { Badge, Banner, Button, ErrorState, LoadingState } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type Assignment, type OneOffRight, useCatalog, usePerson } from "@/modules/socle/roles";

const LIST = "divide-y divide-ui-border rounded-ui border border-ui-border text-sm";
const NONE = "text-sm text-ui-text-muted";

type Open =
  | { kind: "assign"; roleId: string }
  | { kind: "right" | "account" }
  | { kind: "end"; assignment: Assignment }
  | { kind: "revoke"; right: OneOffRight };

/** Accès, rôles, droits et historique d'une personne. `myUserId` : l'admin connecté. */
export function PersonDetailPage({ myUserId }: { myUserId: string }) {
  const { userId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const roleToAssign = params.get("attribuer");
  const [open, setOpen] = useState<Open | null>(roleToAssign ? { kind: "assign", roleId: roleToAssign } : null);
  const { data: person, isError, error, refetch } = usePerson(userId);
  const catalog = useCatalog();
  const close = () => {
    setOpen(null);
    if (roleToAssign) setParams({}, { replace: true });
  };

  if (isError) {
    return (
      <ErrorState
        description={apiErrorMessage(error, "La fiche n'a pas pu être chargée.")}
        onRetry={() => void refetch()}
      />
    );
  }
  if (!person) return <LoadingState />;

  const isMe = person.user_id === myUserId;
  const assignments = person.assignments.filter((item) => item.state !== "termine");
  const oneOffRights = person.one_off_rights.filter((item) => item.state !== "termine");
  const history = historyOf(person);
  const partLabel = (module: string, part: string) =>
    catalog.data?.parts.find((item) => item.module === module && item.part === part)?.label ?? part;

  return (
    <section className="max-w-4xl">
      <Link to="/roles?onglet=personnes" className={BACK_LINK}>
        ← Toutes les personnes
      </Link>
      <h1 className="text-2xl font-semibold">{fullName(person)}</h1>
      <Banner tone={person.has_access ? "success" : "warning"} className="mt-3">
        {person.has_access
          ? person.is_admin
            ? "A accès à l'Espace Bureau, comme admin."
            : "A accès à l'Espace Bureau."
          : `N'a pas accès à l'Espace Bureau : ${refusalLabel(person.refusal).toLowerCase()}.`}
      </Banner>

      <h2 className="mb-2 mt-8 text-lg font-semibold">Adresse de connexion</h2>
      <div className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 break-all text-sm">{person.workspace_email ?? "Aucune adresse reliée."}</p>
        {isMe ? (
          <p className={NONE}>Seul un autre admin peut changer ton adresse.</p>
        ) : (
          person.is_active_member && (
            <Button variant="secondary" size="sm" onClick={() => setOpen({ kind: "account" })}>
              {person.workspace_email ? "Corriger l'adresse" : "Relier une adresse"}
            </Button>
          )
        )}
      </div>

      <div className="mb-2 mt-8 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Rôles</h2>
        {person.is_active_member && (
          <Button size="sm" onClick={() => setOpen({ kind: "assign", roleId: "" })}>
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
                  onClick={() => setOpen({ kind: "end", assignment: item })}
                >
                  Terminer
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="mb-2 mt-8 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Droits ponctuels</h2>
        {person.is_active_member && (
          <Button variant="secondary" size="sm" onClick={() => setOpen({ kind: "right" })}>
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
                onClick={() => setOpen({ kind: "revoke", right: item })}
              >
                Révoquer
              </Button>
            </li>
          ))}
        </ul>
      )}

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

      {open?.kind === "assign" && <AssignRoleModal person={person} initialRoleId={open.roleId} onClose={close} />}
      {open?.kind === "right" && <OneOffRightModal person={person} onClose={close} />}
      {open?.kind === "account" && <LinkAccountModal person={person} onClose={close} />}
      {open?.kind === "end" && (
        <ChangeModal
          title={`Terminer le rôle ${open.assignment.role_name}`}
          description={`${fullName(person)} perd tout de suite les droits de ce rôle. L'attribution reste dans l'historique.`}
          submitLabel="Terminer"
          danger
          change={() => ({ method: "post", path: `/attributions/${open.assignment.id}/fin` })}
          onClose={close}
        />
      )}
      {open?.kind === "revoke" && (
        <ChangeModal
          title="Révoquer le droit ponctuel"
          description={`${rightName(open.right)}. Le droit cesse tout de suite et reste dans l'historique.`}
          submitLabel="Révoquer"
          danger
          change={() => ({ method: "post", path: `/droits-ponctuels/${open.right.id}/revocation` })}
          onClose={close}
        />
      )}
    </section>
  );
}
