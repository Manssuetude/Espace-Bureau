import { useState } from "react";
import { Link, Route, Routes, useNavigate } from "react-router-dom";

import { canWrite } from "@/app/navigation";
import { CommissionPage } from "@/app/pages/commissions/CommissionPage";
import { CreateCommissionModal } from "@/app/pages/commissions/modals";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { fullName } from "@/app/pages/roles/labels";
import { Badge, Button, Checkbox, type DataColumn, DataView } from "@/components/common";
import { type CommissionSummary, useCommissions } from "@/modules/seances/commissions";
import { apiErrorMessage, type MyRights } from "@/modules/socle/api";

const COLUMNS: DataColumn<CommissionSummary>[] = [
  {
    key: "name",
    header: "Commission",
    cardTitle: true,
    sortValue: (commission) => commission.name,
    render: (commission) => (
      <span className="inline-flex flex-wrap items-center gap-2">
        <Link to={`/commissions/${commission.id}`} className="inline-flex min-h-target items-center font-semibold">
          {commission.name}
        </Link>
        {commission.is_archived && <Badge tone="warning">Archivée</Badge>}
      </span>
    ),
  },
  {
    key: "leaders",
    header: "Responsables",
    render: ({ leaders }) =>
      leaders.length > 0 ? (
        leaders.map((leader) => fullName(leader) + (leader.has_role ? "" : " (à confirmer)")).join(", ")
      ) : (
        <span className="text-ui-text-muted">Aucun</span>
      ),
  },
  {
    key: "vice",
    header: "Vice-responsable",
    render: ({ vice }) => (vice ? fullName(vice) : <span className="text-ui-text-muted">Aucun</span>),
  },
  {
    key: "members",
    header: "Membres",
    sortValue: (commission) => commission.member_count,
    render: (commission) => commission.member_count,
  },
  {
    key: "applications",
    header: "Candidatures en attente",
    sortValue: (commission) => commission.pending_application_count,
    render: (commission) => commission.pending_application_count,
  },
];

function CommissionList({ canCreate }: { canCreate: boolean }) {
  const navigate = useNavigate();
  const { data, isPending, isError, error, refetch } = useCommissions();
  const [showArchived, setShowArchived] = useState(false);
  const [creating, setCreating] = useState(false);
  const rows = (data ?? []).filter((commission) => showArchived || !commission.is_archived);
  return (
    <section>
      <h1 className="mb-3 text-2xl font-semibold">Commissions</h1>
      <div className="my-4 flex flex-wrap items-center gap-x-6 gap-y-3">
        {canCreate && <Button onClick={() => setCreating(true)}>Nouvelle commission</Button>}
        <Checkbox
          label="Afficher les archivées"
          checked={showArchived}
          onChange={(event) => setShowArchived(event.target.checked)}
        />
      </div>
      <DataView
        id="commissions"
        caption="Commissions"
        rows={rows}
        columns={COLUMNS}
        getRowId={(commission) => commission.id}
        searchText={({ name, leaders, vice }) =>
          [name, ...leaders.map(fullName), vice && fullName(vice)].filter(Boolean).join(" ")
        }
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les commissions n'ont pas pu être chargées.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucune commission" }}
      />
      {creating && (
        <CreateCommissionModal
          onClose={() => setCreating(false)}
          onDone={(id) => id !== null && navigate(`/commissions/${id}`)}
        />
      )}
    </section>
  );
}

/** Écran Commissions (EB-010). Les droits de chaque fiche viennent de l'API, qui les revérifie. */
export function CommissionsPage({ rights }: { rights: MyRights }) {
  return (
    <Routes>
      <Route index element={<CommissionList canCreate={canWrite(rights, "seances", "commissions")} />} />
      <Route path=":commissionId" element={<CommissionPage rights={rights} />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
