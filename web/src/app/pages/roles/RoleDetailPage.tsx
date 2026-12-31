import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { BACK_LINK, formatDay, fullName } from "@/app/pages/roles/labels";
import { PersonPicker } from "@/app/pages/roles/PersonPicker";
import { RightsGrid } from "@/app/pages/roles/RightsGrid";
import { RoleFormModal } from "@/app/pages/roles/RoleFormModal";
import { Badge, Banner, Button, ErrorState, LoadingState } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type RoleDetail, useCatalog, useRole } from "@/modules/socle/roles";

type RoleAction = "edit" | "archive" | "restore" | "assign";

function RoleHeader({ role, onOpen }: { role: RoleDetail; onOpen: (action: RoleAction) => void }) {
  const archived = role.archived_at !== null;
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-2 text-2xl font-semibold">{role.name}</h1>
        {role.scope === "commission" && <Badge>Par commission</Badge>}
        {archived && <Badge tone="warning">Archivé</Badge>}
      </div>
      {role.description && <p className="mt-1 text-ui-text-muted">{role.description}</p>}
      {role.public_title && (
        <p className="mt-1 text-sm">
          Fonction affichée sur la page Bureau de l'Espace Membre : <strong>{role.public_title}</strong>
        </p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        {archived ? (
          <Button onClick={() => onOpen("restore")}>Réactiver</Button>
        ) : (
          <>
            <Button onClick={() => onOpen("assign")}>Attribuer</Button>
            <Button variant="secondary" onClick={() => onOpen("edit")}>
              Modifier
            </Button>
            {!role.is_admin && (
              <Button variant="secondary" onClick={() => onOpen("archive")}>
                Archiver
              </Button>
            )}
          </>
        )}
      </div>
      {archived && (
        <Banner tone="info" title="Rôle archivé" className="mt-4">
          Il ne s'attribue plus et ses droits ne se modifient plus. Raison : {role.archive_reason}
        </Banner>
      )}
    </>
  );
}

function Holders({ holders }: Pick<RoleDetail, "holders">) {
  if (holders.length === 0) return <p className="text-sm text-ui-text-muted">Personne n'a ce rôle.</p>;
  return (
    <ul aria-label="Personnes" className="divide-y divide-ui-border rounded-ui border border-ui-border">
      {holders.map((holder) => (
        <li key={holder.assignment_id} className="flex flex-wrap items-center gap-x-3 px-4 py-1 text-sm">
          <Link
            to={`/roles/personnes/${holder.user_id}`}
            className="inline-flex min-h-target items-center font-semibold"
          >
            {fullName(holder)}
          </Link>
          {holder.commission_name && <span>{holder.commission_name}</span>}
          <span className="text-ui-text-muted">
            depuis le {formatDay(holder.starts_on)}
            {holder.ends_on && `, jusqu'au ${formatDay(holder.ends_on)}`}
          </span>
        </li>
      ))}
    </ul>
  );
}

function RoleModals({ role, open, onClose }: { role: RoleDetail; open: RoleAction | null; onClose: () => void }) {
  const navigate = useNavigate();
  return (
    <>
      {open === "edit" && <RoleFormModal role={role} onClose={onClose} />}
      {open === "archive" && (
        <ChangeModal
          title="Archiver le rôle"
          description="Il ne pourra plus être attribué. Rien n'est supprimé et tu pourras le réactiver."
          submitLabel="Archiver"
          danger
          change={() => ({ method: "post", path: `/roles/${role.id}/archivage` })}
          onClose={onClose}
        />
      )}
      {open === "restore" && (
        <ChangeModal
          title="Réactiver le rôle"
          submitLabel="Réactiver"
          change={() => ({ method: "post", path: `/roles/${role.id}/reactivation` })}
          onClose={onClose}
        />
      )}
      {open === "assign" && (
        <PersonPicker
          title={`Attribuer le rôle ${role.name}`}
          onPick={(userId) => navigate(`/roles/personnes/${userId}?attribuer=${role.id}`)}
          onClose={onClose}
        />
      )}
    </>
  );
}

export function RoleDetailPage() {
  const { roleId = "" } = useParams();
  const role = useRole(roleId);
  const catalog = useCatalog();
  const [open, setOpen] = useState<RoleAction | null>(null);

  const failed = role.isError ? role : catalog.isError ? catalog : null;
  if (failed) {
    return (
      <ErrorState
        description={apiErrorMessage(failed.error, "Le rôle n'a pas pu être chargé.")}
        onRetry={() => void failed.refetch()}
      />
    );
  }
  if (!role.data || !catalog.data) return <LoadingState />;
  const { data } = role;

  return (
    <section className="max-w-4xl">
      <Link to="/roles" className={BACK_LINK}>
        ← Tous les rôles
      </Link>
      <RoleHeader role={data} onOpen={setOpen} />
      <p className="mt-2">
        <Link to={`/journal?role=${data.id}`} className={BACK_LINK}>
          Voir dans le journal
        </Link>
      </p>

      <h2 className="mb-2 mt-8 text-lg font-semibold">Personnes</h2>
      <Holders holders={data.holders} />

      <h2 className="mb-2 mt-8 text-lg font-semibold">Droits</h2>
      {data.is_admin ? (
        <Banner tone="info">
          Le rôle Admin voit et modifie tout, y compris les rôles. Ses droits ne se modifient pas et il ne s'archive
          pas. Le responsable Process le reçoit à sa prise de fonction : c'est à un admin de le lui attribuer.
        </Banner>
      ) : (
        <RightsGrid key={data.id} role={data} parts={catalog.data.parts} />
      )}

      <RoleModals role={data} open={open} onClose={() => setOpen(null)} />
    </section>
  );
}
