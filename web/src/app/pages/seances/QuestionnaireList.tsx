import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { formatDay } from "@/app/pages/roles/labels";
import { optionsOf, POLL_STATES } from "@/app/pages/seances/labels";
import { PollStateBadge } from "@/app/pages/seances/PollStateBadge";
import { PublishQuestionnaireModal } from "@/app/pages/seances/questionnaireModals";
import { Button, type DataColumn, DataView } from "@/components/common";
import { type QuestionnaireSummary, useQuestionnaires } from "@/modules/seances/apresSeance";
import { apiErrorMessage } from "@/modules/socle/api";

const COLUMNS: DataColumn<QuestionnaireSummary>[] = [
  {
    key: "title",
    header: "Questionnaire",
    cardTitle: true,
    sortValue: (item) => item.title,
    render: (item) => (
      <Link to={`/seances/questionnaires/${item.id}`} className="inline-flex min-h-target items-center font-semibold">
        {item.title}
      </Link>
    ),
  },
  {
    key: "end",
    header: "Répondre jusqu'au",
    sortValue: (item) => item.end_date ?? "",
    render: (item) => (item.end_date ? formatDay(item.end_date) : "Sans limite"),
  },
  {
    key: "responses",
    header: "Ont répondu",
    sortValue: (item) => item.response_count,
    render: (item) => `${item.response_count} sur ${item.invited_count}`,
  },
  {
    key: "anonymous",
    header: "Réponses",
    render: (item) => (item.is_anonymous ? "Anonymes" : "Nominatives"),
  },
  {
    key: "state",
    header: "État",
    filter: { options: optionsOf(POLL_STATES), value: (item) => item.state },
    render: (item) => <PollStateBadge state={item.state} />,
  },
];

/** Liste des questionnaires (EB-033). */
export function QuestionnaireList({ canCreate }: { canCreate: boolean }) {
  const navigate = useNavigate();
  const { data, isPending, isError, error, refetch } = useQuestionnaires();
  const [creating, setCreating] = useState(false);
  return (
    <section>
      <h2 className="sr-only">Questionnaires</h2>
      {canCreate && (
        <Button className="mb-4" onClick={() => setCreating(true)}>
          Nouveau questionnaire
        </Button>
      )}
      <DataView
        id="questionnaires"
        caption="Questionnaires"
        rows={data ?? []}
        columns={COLUMNS}
        getRowId={(item) => item.id}
        searchText={(item) => item.title}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les questionnaires n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucun questionnaire" }}
      />
      {creating && (
        <PublishQuestionnaireModal
          onClose={() => setCreating(false)}
          onDone={(id) => id !== null && navigate(`/seances/questionnaires/${id}`)}
        />
      )}
    </section>
  );
}
