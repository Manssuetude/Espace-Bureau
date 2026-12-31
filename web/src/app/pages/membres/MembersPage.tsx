import { useState } from "react";
import { Link, Route, Routes } from "react-router-dom";

import { MemberPage } from "@/app/pages/membres/MemberPage";
import { CommissionBadges, StatusBadge } from "@/app/pages/membres/labels";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { formatMomentDay, fullName } from "@/app/pages/roles/labels";
import { Avatar } from "@/app/shell/Avatar";
import { Badge, Banner, Button, type DataColumn, DataView, Select, TextField } from "@/components/common";
import type { Member, MemberFilter } from "@/modules/secretariat/api";
import { useDownloadMembers, useMembers, useSettled } from "@/modules/secretariat/hooks";
import { apiErrorMessage, type MyRights } from "@/modules/socle/api";

const FILTERS: { value: MemberFilter; label: string }[] = [
  { value: "tous", label: "Tous les membres" },
  { value: "actifs", label: "Actifs" },
  { value: "suspendus", label: "Suspendus" },
  { value: "administrateurs", label: "Administrateurs" },
  { value: "responsables", label: "Responsables de commission" },
];

const COLUMNS: DataColumn<Member>[] = [
  {
    key: "name",
    header: "Membre",
    cardTitle: true,
    render: (member) => (
      <span className="flex items-center gap-3">
        <Avatar member={member} />
        <Link to={`/membres/${member.id}`} className="inline-flex min-h-target items-center font-semibold">
          {fullName(member)}
        </Link>
        {member.is_admin && <Badge tone="info">Administrateur</Badge>}
      </span>
    ),
  },
  { key: "status", header: "Statut", render: (member) => <StatusBadge status={member.status} /> },
  {
    key: "commissions",
    header: "Commissions",
    render: (member) => <CommissionBadges commissions={member.commissions} />,
  },
  {
    key: "since",
    header: "Membre depuis",
    render: (member) => (member.member_since ? formatMomentDay(member.member_since) : "Non renseigné"),
  },
];

interface Filters {
  text: string;
  filtre: MemberFilter;
  ordre: "asc" | "desc";
}

function MemberFilters({ text, filtre, ordre, onChange }: Filters & { onChange: (change: Partial<Filters>) => void }) {
  return (
    <>
      <TextField
        type="search"
        label="Rechercher par nom"
        autoComplete="off"
        maxLength={100}
        value={text}
        onChange={(event) => onChange({ text: event.target.value })}
      />
      <Select
        label="Afficher"
        options={FILTERS}
        value={filtre}
        onChange={(event) => onChange({ filtre: event.target.value as MemberFilter })}
      />
      <Select
        label="Trier par nom"
        options={[
          { value: "asc", label: "De A à Z" },
          { value: "desc", label: "De Z à A" },
        ]}
        value={ordre}
        onChange={(event) => onChange({ ordre: event.target.value as "asc" | "desc" })}
      />
    </>
  );
}

function Pager({ page, pages, onChange }: { page: number; pages: number; onChange: (page: number) => void }) {
  return (
    <nav aria-label="Pages" className="mt-4 flex flex-wrap items-center gap-3">
      <Button variant="secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        Page précédente
      </Button>
      <span className="text-sm">
        Page {page} sur {pages}
      </span>
      <Button variant="secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Page suivante
      </Button>
    </nav>
  );
}

/** Liste des membres (EB-020) : recherche, filtre, tri et pages sont faits par l'API. */
function MemberList() {
  const [filters, setFilters] = useState<Filters>({ text: "", filtre: "tous", ordre: "asc" });
  const [page, setPage] = useState(1);
  const criteria = { q: useSettled(filters.text.trim()), filtre: filters.filtre, ordre: filters.ordre };
  const { data, isPending, isError, error, refetch } = useMembers({ ...criteria, page });
  const download = useDownloadMembers();
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <section>
      <h1 className="mb-3 text-2xl font-semibold">Membres</h1>
      <div className="my-4 grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MemberFilters
          {...filters}
          onChange={(change) => {
            setFilters({ ...filters, ...change });
            setPage(1);
          }}
        />
        <Button variant="secondary" loading={download.isPending} onClick={() => download.mutate(criteria)}>
          Exporter en Excel
        </Button>
      </div>
      {download.isError && (
        <Banner tone="danger" className="mb-4">
          L'export n'a pas abouti. Réessaie.
        </Banner>
      )}
      {data && (
        <p role="status" className="mb-3 text-sm text-ui-text-muted">
          {data.total} membre{data.total > 1 ? "s" : ""}
        </p>
      )}
      <DataView
        id="membres"
        caption="Membres"
        rows={data?.items ?? []}
        columns={COLUMNS}
        getRowId={(member) => member.id}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les membres n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucun membre trouvé", description: "Change la recherche ou le filtre." }}
      />
      {pages > 1 && <Pager page={page} pages={pages} onChange={setPage} />}
    </section>
  );
}

export function MembersPage({ rights }: { rights: MyRights }) {
  return (
    <Routes>
      <Route index element={<MemberList />} />
      <Route path=":memberId" element={<MemberPage rights={rights} />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
