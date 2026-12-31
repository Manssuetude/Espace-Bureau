import { Link } from "react-router-dom";

import { InvitationCount, StateBadge } from "@/app/pages/integration/badges";
import { sessionFilter, sessionText } from "@/app/pages/integration/sessionText";
import { formatMoment, fullName } from "@/app/pages/roles/labels";
import { type DataColumn, DataView } from "@/components/common";
import { type AcceptedGuest, type GuestSummary, useAcceptedGuests, useGuests } from "@/modules/integration/invites";
import { apiErrorMessage } from "@/modules/socle/api";

const columnsOf = (guests: GuestSummary[]): DataColumn<GuestSummary>[] => [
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
    key: "session",
    header: "Dernière séance",
    sortValue: ({ session_date }) => session_date,
    filter: sessionFilter(guests),
    render: (guest) => sessionText(guest.session_title, guest.session_date),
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

/** Invités d'un même état, rangés par séance, la plus récente d'abord. */
export function GuestTable({ state, title }: { state: GuestSummary["state"]; title: string }) {
  const { data, isPending, isError, error, refetch } = useGuests();
  const guests = (data ?? []).filter((guest) => guest.state === state);
  return (
    <DataView
      id={`invites-${state}`}
      caption={title}
      rows={guests}
      columns={columnsOf(guests)}
      getRowId={(guest) => guest.id}
      searchText={fullName}
      initialSort={{ key: "session", direction: "desc" }}
      loading={isPending}
      error={isError ? apiErrorMessage(error, "Les invités n'ont pas pu être chargés.") : undefined}
      onRetry={() => void refetch()}
      empty={{ title: "Aucun invité" }}
    />
  );
}

const acceptedColumns = (linked: boolean): DataColumn<AcceptedGuest>[] => [
  {
    key: "name",
    header: "Membre",
    cardTitle: true,
    sortValue: (guest) => `${guest.last_name} ${guest.first_name}`,
    render: (guest) =>
      linked ? (
        <Link to={`/membres/${guest.id}`} className="inline-flex min-h-target items-center font-semibold">
          {fullName(guest)}
        </Link>
      ) : (
        <span className="font-semibold">{fullName(guest)}</span>
      ),
  },
  {
    key: "decided",
    header: "Validé le",
    sortValue: ({ decided_at }) => decided_at,
    render: ({ decided_at }) => formatMoment(decided_at),
  },
  { key: "by", header: "Par", render: ({ decided_by_name }) => decided_by_name ?? "Inconnu" },
];

/** Invités validés dans l'EB. Leur fiche est celle d'un membre. */
export function AcceptedTable({ canOpenMembers }: { canOpenMembers: boolean }) {
  const { data, isPending, isError, error, refetch } = useAcceptedGuests();
  return (
    <DataView
      id="invites-valides"
      caption="Invités validés"
      rows={data ?? []}
      columns={acceptedColumns(canOpenMembers)}
      getRowId={(guest) => guest.id}
      searchText={fullName}
      initialSort={{ key: "decided", direction: "desc" }}
      loading={isPending}
      error={isError ? apiErrorMessage(error, "Les invités validés n'ont pas pu être chargés.") : undefined}
      onRetry={() => void refetch()}
      empty={{ title: "Aucun invité validé" }}
    />
  );
}
