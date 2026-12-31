import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { formatDay } from "@/app/pages/roles/labels";
import { hoursOf, optionsOf, placeOf, STATUS_LABELS } from "@/app/pages/seances/labels";
import { SessionCalendar } from "@/app/pages/seances/SessionCalendar";
import { SessionStatusBadge } from "@/app/pages/seances/SessionStatusBadge";
import { SessionFormModal } from "@/app/pages/seances/sessionModals";
import { Button, type DataColumn, DataView, TabPanel, Tabs } from "@/components/common";
import { type SessionSummary, useSessions } from "@/modules/seances/seances";
import { apiErrorMessage } from "@/modules/socle/api";

/** Filtre par type : seulement ceux des séances de la liste, retirés ou désactivés compris. */
const columnsOf = (sessions: SessionSummary[]): DataColumn<SessionSummary>[] => [
  {
    key: "title",
    header: "Séance",
    cardTitle: true,
    sortValue: (session) => session.title,
    render: (session) => (
      <Link to={`/seances/${session.id}`} className="inline-flex min-h-target items-center font-semibold">
        {session.title}
      </Link>
    ),
  },
  {
    key: "date",
    header: "Date",
    sortValue: (session) => `${session.date ?? ""} ${session.start_time ?? ""}`,
    render: (session) => (session.date ? `${formatDay(session.date)} ${hoursOf(session)}` : "Sans date"),
  },
  {
    key: "type",
    header: "Type",
    filter: {
      options: optionsOf(Object.fromEntries(sessions.map(({ type, type_label }) => [type, type_label]))),
      value: (session) => session.type,
    },
    render: (session) => session.type_label,
  },
  { key: "place", header: "Salle", render: placeOf },
  {
    key: "registered",
    header: "Inscrits",
    sortValue: (session) => session.registered_count,
    render: (session) => `${session.registered_count} / ${session.max_participants}`,
  },
  {
    key: "status",
    header: "État",
    filter: { options: optionsOf(STATUS_LABELS), value: (session) => session.status },
    render: (session) => <SessionStatusBadge status={session.status} />,
  },
];

/** Séances en liste ou en calendrier (EB-025). */
export function SessionList({ canCreate }: { canCreate: boolean }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { data, isPending, isError, error, refetch } = useSessions();
  const [creating, setCreating] = useState(false);
  const view = params.get("vue") === "calendrier" ? "calendrier" : "liste";
  const failure = isError ? apiErrorMessage(error, "Les séances n'ont pas pu être chargées.") : undefined;
  return (
    <section>
      <h2 className="sr-only">Séances</h2>
      {canCreate && (
        <Button className="mb-4" onClick={() => setCreating(true)}>
          Nouvelle séance
        </Button>
      )}
      <Tabs
        id="seances-vue"
        label="Affichage des séances"
        tabs={[
          { value: "liste", label: "Liste" },
          { value: "calendrier", label: "Calendrier" },
        ]}
        value={view}
        onChange={(value) => setParams(value === "liste" ? {} : { vue: value }, { replace: true })}
      />
      <TabPanel id="seances-vue" value={view}>
        {view === "calendrier" && data ? (
          <SessionCalendar sessions={data} />
        ) : (
          <DataView
            id="seances"
            className="mt-4"
            caption="Séances"
            rows={data ?? []}
            columns={columnsOf(data ?? [])}
            getRowId={(session) => session.id}
            searchText={({ title, theme, location_name }) => [title, theme, location_name].filter(Boolean).join(" ")}
            initialSort={{ key: "date", direction: "desc" }}
            loading={isPending}
            error={failure}
            onRetry={() => void refetch()}
            empty={{ title: "Aucune séance" }}
          />
        )}
      </TabPanel>
      {creating && (
        <SessionFormModal
          onClose={() => setCreating(false)}
          onDone={(id) => id !== null && navigate(`/seances/${id}`)}
        />
      )}
    </section>
  );
}
