import { Link } from "react-router-dom";

import { formatDay } from "@/app/pages/roles/labels";
import { formatAverage } from "@/app/pages/seances/labels";
import { type DataColumn, DataView } from "@/components/common";
import { type RatedSession, useRatedSessions } from "@/modules/seances/apresSeance";
import { apiErrorMessage } from "@/modules/socle/api";

const COLUMNS: DataColumn<RatedSession>[] = [
  {
    key: "title",
    header: "Séance",
    cardTitle: true,
    sortValue: (session) => session.title,
    render: (session) => (
      <Link to={`/seances/avis/${session.id}`} className="inline-flex min-h-target items-center font-semibold">
        {session.title}
      </Link>
    ),
  },
  {
    key: "date",
    header: "Date",
    sortValue: (session) => session.date ?? "",
    render: (session) => (session.date ? formatDay(session.date) : "Sans date"),
  },
  {
    key: "average",
    header: "Moyenne",
    sortValue: (session) => session.average_rating ?? 0,
    render: (session) => (session.average_rating === null ? "" : `${formatAverage(session.average_rating)} sur 5`),
  },
  { key: "count", header: "Avis", sortValue: (session) => session.rating_count, render: (s) => s.rating_count },
];

/** Séances terminées et leur moyenne (EB-033). */
export function OpinionList() {
  const { data, isPending, isError, error, refetch } = useRatedSessions();
  return (
    <section>
      <h2 className="sr-only">Avis</h2>
      <DataView
        id="avis"
        caption="Avis par séance"
        rows={data ?? []}
        columns={COLUMNS}
        getRowId={(session) => session.id}
        searchText={(session) => session.title}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les avis n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucune séance terminée" }}
      />
    </section>
  );
}
