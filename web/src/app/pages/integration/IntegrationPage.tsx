import { Link, Route, Routes } from "react-router-dom";

import { canRead } from "@/app/navigation";
import { GuestPage } from "@/app/pages/integration/GuestPage";
import { InvitationCount, StateBadge } from "@/app/pages/integration/badges";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { fullName } from "@/app/pages/roles/labels";
import { type DataColumn, DataView } from "@/components/common";
import { type GuestSummary, useGuests } from "@/modules/integration/invites";
import { apiErrorMessage, type MyRights } from "@/modules/socle/api";

const COLUMNS: DataColumn<GuestSummary>[] = [
  {
    key: "name",
    header: "Invité",
    cardTitle: true,
    sortValue: (guest) => `${guest.last_name} ${guest.first_name}`,
    render: (guest) => (
      <Link to={`/integration/${guest.id}`} className="inline-flex min-h-target items-center font-semibold">
        {fullName(guest)}
      </Link>
    ),
  },
  {
    key: "state",
    header: "État",
    sortValue: ({ state }) => state,
    render: ({ state }) => <StateBadge state={state} />,
  },
  {
    key: "received",
    header: "Invitations reçues",
    sortValue: (guest) => guest.received,
    render: (guest) => <InvitationCount guest={guest} />,
  },
  {
    key: "attended",
    header: "Séances suivies",
    sortValue: (guest) => guest.attended_count,
    render: (guest) => guest.attended_count,
  },
];

function GuestList() {
  const { data, isPending, isError, error, refetch } = useGuests();
  return (
    <section>
      <h1 className="mb-3 text-2xl font-semibold">Invités</h1>
      <DataView
        id="invites"
        caption="Invités"
        rows={data ?? []}
        columns={COLUMNS}
        getRowId={(guest) => guest.id}
        searchText={fullName}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les invités n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucun invité" }}
      />
    </section>
  );
}

/** Écran Intégration : les invités (EB-035). Le parcours complet viendra avec le lot 2. */
export function IntegrationPage({ rights }: { rights: MyRights }) {
  if (!canRead(rights, "integration", ["invitations"])) return <ForbiddenPage />;
  return (
    <Routes>
      <Route index element={<GuestList />} />
      <Route path=":guestId" element={<GuestPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
