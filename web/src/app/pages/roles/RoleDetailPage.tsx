import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { BACK_LINK, formatDay, fullName } from "@/app/pages/roles/labels";
import { PersonPicker } from "@/app/pages/roles/PersonPicker";
import { RightsGrid } from "@/app/pages/roles/RightsGrid";
import { RoleFormModal } from "@/app/pages/roles/RoleFormModal";
import { Badge, Banner, Button, ErrorState, LoadingState } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { useCatalog, useRole } from "@/modules/socle/roles";

export function RoleDetailPage() {
  const { roleId = "" } = useParams();
  const navigate = useNavigate();
  const role = useRole(roleId);
  const catalog = useCatalog();
  const [open, setOpen] = useState<"edit" | "archive" | "restore" | "assign" | null>(null);
  const close = () => setOpen(null);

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
  const archived = data.archived_at !== null;

  return (
    <section className="max-w-4xl">
      <Link to="/roles" className={BACK_LINK}>
        ← Tous les rôles
      </Link>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-2 text-2xl font-semibold">{data.name}</h1>
        {data.scope === "commission" && <Badge>Par commission</Badge>}
        {archived && <Badge tone="warning">Archivé</Badge>}
      </div>
      {data.description && <p className="mt-1 text-ui-text-muted">{data.description}</p>}
      {data.public_title && (
        <p className="mt-1 text-sm">
          Fonction affichée sur la page Bureau de l'Espace Membre : <strong>{data.public_title}</strong>
        </p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        {archived ? (
          <Button onClick={() => setOpen("restore")}>Réactiver</Button>
        ) : (
          <>
            <Button onClick={() => setOpen("assign")}>Attribuer</Button>
            <Button variant="secondary" onClick={() => setOpen("edit")}>
              Modifier
            </Button>
            {!data.is_admin && (
              <Button variant="secondary" onClick={() => setOpen("archive")}>
                Archiver
              </Button>
            )}
          </>
        )}
      </div>
      {archived && (
        <Banner tone="info" title="Rôle archivé" className="mt-4">
          Il ne s'attribue plus et ses droits ne se modifient plus. Raison : {data.archive_reason}
        </Banner>
      )}

      <p className="mt-2">
        <Link to={`/journal?role=${data.id}`} className={BACK_LINK}>
          Voir dans le journal
        </Link>
      </p>

      <h2 className="mb-2 mt-8 text-lg font-semibold">Personnes</h2>
      {data.holders.length === 0 ? (
        <p className="text-sm text-ui-text-muted">Personne n'a ce rôle.</p>
      ) : (
        <ul aria-label="Personnes" className="divide-y divide-ui-border rounded-ui border border-ui-border">
          {data.holders.map((holder) => (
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
      )}

      <h2 className="mb-2 mt-8 text-lg font-semibold">Droits</h2>
      {data.is_admin ? (
        <Banner tone="info">
          Le rôle Admin voit et modifie tout, y compris les rôles. Ses droits ne se modifient pas et il ne s'archive
          pas. Le responsable Process le reçoit à sa prise de fonction : c'est à un admin de le lui attribuer.
        </Banner>
      ) : (
        <RightsGrid key={data.id} role={data} parts={catalog.data.parts} />
      )}

      {open === "edit" && <RoleFormModal role={data} onClose={close} />}
      {open === "archive" && (
        <ChangeModal
          title="Archiver le rôle"
          description="Il ne pourra plus être attribué. Rien n'est supprimé et tu pourras le réactiver."
          submitLabel="Archiver"
          danger
          change={() => ({ method: "post", path: `/roles/${data.id}/archivage` })}
          onClose={close}
        />
      )}
      {open === "restore" && (
        <ChangeModal
          title="Réactiver le rôle"
          submitLabel="Réactiver"
          change={() => ({ method: "post", path: `/roles/${data.id}/reactivation` })}
          onClose={close}
        />
      )}
      {open === "assign" && (
        <PersonPicker
          title={`Attribuer le rôle ${data.name}`}
          onPick={(userId) => navigate(`/roles/personnes/${userId}?attribuer=${data.id}`)}
          onClose={close}
        />
      )}
    </section>
  );
}
