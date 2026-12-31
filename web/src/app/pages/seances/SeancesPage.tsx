import { useState } from "react";
import { Link, Route, Routes, useNavigate, useSearchParams } from "react-router-dom";

import { canWrite } from "@/app/navigation";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { formatDay } from "@/app/pages/roles/labels";
import { hoursOf, optionsOf, placeOf, STATUS_LABELS, TYPE_LABELS } from "@/app/pages/seances/labels";
import { SessionCalendar } from "@/app/pages/seances/SessionCalendar";
import { SessionStatusBadge } from "@/app/pages/seances/SessionStatusBadge";
import { SessionFormModal } from "@/app/pages/seances/sessionModals";
import { SessionPage } from "@/app/pages/seances/SessionPage";
import { Button, type DataColumn, DataView, TabPanel, Tabs } from "@/components/common";
import { type SessionSummary, useSessions } from "@/modules/seances/seances";
import { apiErrorMessage, type MyRights } from "@/modules/socle/api";

const COLUMNS: DataColumn<SessionSummary>[] = [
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
    filter: { options: optionsOf(TYPE_LABELS), value: (session) => session.type },
    render: (session) => TYPE_LABELS[session.type],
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

function SessionList({ canCreate }: { canCreate: boolean }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { data, isPending, isError, error, refetch } = useSessions();
  const [creating, setCreating] = useState(false);
  const view = params.get("vue") === "calendrier" ? "calendrier" : "liste";
  const failure = isError ? apiErrorMessage(error, "Les séances n'ont pas pu être chargées.") : undefined;
  return (
    <section>
      <h1 className="mb-3 text-2xl font-semibold">Séances</h1>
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
            columns={COLUMNS}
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

/** Écran Séances (EB-025). L'API revérifie chaque droit. */
export function SeancesPage({ rights }: { rights: MyRights }) {
  return (
    <Routes>
      <Route index element={<SessionList canCreate={canWrite(rights, "seances", "seances")} />} />
      <Route path=":sessionId" element={<SessionPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
