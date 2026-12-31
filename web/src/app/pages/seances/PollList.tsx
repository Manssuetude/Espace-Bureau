import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { formatDay } from "@/app/pages/roles/labels";
import { optionsOf, POLL_STATES } from "@/app/pages/seances/labels";
import { CreatePollModal } from "@/app/pages/seances/pollModals";
import { PollStateBadge } from "@/app/pages/seances/PollStateBadge";
import { Badge, Button, type DataColumn, DataView } from "@/components/common";
import { type PollSummary, usePolls } from "@/modules/seances/sondages";
import { apiErrorMessage } from "@/modules/socle/api";

const COLUMNS: DataColumn<PollSummary>[] = [
  {
    key: "title",
    header: "Sondage",
    cardTitle: true,
    sortValue: (poll) => poll.title,
    render: (poll) => (
      <span className="inline-flex flex-wrap items-center gap-2">
        <Link to={`/seances/sondages/${poll.id}`} className="inline-flex min-h-target items-center font-semibold">
          {poll.title}
        </Link>
        {poll.is_theme_vote && <Badge tone="primary">Vote de thèmes</Badge>}
      </span>
    ),
  },
  { key: "audience", header: "Pour", render: (poll) => poll.session_title ?? "Tous les membres" },
  {
    key: "end",
    header: "Répondre jusqu'au",
    sortValue: (poll) => poll.end_date,
    render: (poll) => formatDay(poll.end_date),
  },
  {
    key: "respondents",
    header: "Ont répondu",
    sortValue: (poll) => poll.respondent_count,
    render: (poll) => `${poll.respondent_count} sur ${poll.invited_count}`,
  },
  {
    key: "state",
    header: "État",
    filter: { options: optionsOf(POLL_STATES), value: (poll) => poll.state },
    render: (poll) => <PollStateBadge state={poll.state} />,
  },
];

/** Liste des sondages (EB-032). */
export function PollList({ canCreate }: { canCreate: boolean }) {
  const navigate = useNavigate();
  const { data, isPending, isError, error, refetch } = usePolls();
  const [creating, setCreating] = useState(false);
  return (
    <section>
      <h2 className="sr-only">Sondages</h2>
      {canCreate && (
        <Button className="mb-4" onClick={() => setCreating(true)}>
          Nouveau sondage
        </Button>
      )}
      <DataView
        id="sondages"
        caption="Sondages"
        rows={data ?? []}
        columns={COLUMNS}
        getRowId={(poll) => poll.id}
        searchText={(poll) => `${poll.title} ${poll.session_title ?? ""}`}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les sondages n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucun sondage" }}
      />
      {creating && (
        <CreatePollModal
          onClose={() => setCreating(false)}
          onDone={(id) => id !== null && navigate(`/seances/sondages/${id}`)}
        />
      )}
    </section>
  );
}
