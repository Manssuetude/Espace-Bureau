import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatDay } from "@/app/pages/roles/labels";
import { ClosePollModal } from "@/app/pages/seances/pollModals";
import { PollStateBadge } from "@/app/pages/seances/PollStateBadge";
import { ResultBars } from "@/app/pages/seances/ResultBars";
import { Badge, Button, ErrorState, LoadingState } from "@/components/common";
import { usePoll } from "@/modules/seances/sondages";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

/** Résultats d'un sondage (EB-032) : des totaux, jamais qui a répondu. */
export function PollPage() {
  const { pollId = "" } = useParams();
  const { data, isPending, isError, error, refetch } = usePoll(pollId);
  const [closing, setClosing] = useState(false);
  if (isPending) return <LoadingState />;
  if (isError) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState title={apiErrorMessage(error, "Le sondage n'a pas pu être chargé.")} onRetry={() => void refetch()} />
    );
  }
  return (
    <section>
      <Link to="/seances/sondages" className={BACK_LINK}>
        Tous les sondages
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {data.title}
        <PollStateBadge state={data.state} />
        {data.is_theme_vote && <Badge tone="primary">Vote de thèmes</Badge>}
      </h1>
      {data.description && <p className="mb-3 whitespace-pre-line text-sm">{data.description}</p>}
      <p className="text-sm text-ui-text-muted">
        Du {formatDay(data.start_date)} au {formatDay(data.end_date)}. Pour :{" "}
        {data.session_title ? `personnes inscrites à « ${data.session_title} »` : "tous les membres"}. Résultats
        visibles par les membres {data.live_results ? "pendant le vote" : "après la clôture"}.
      </p>
      <p className="mt-1 text-sm font-semibold">
        {data.respondent_count} {data.respondent_count > 1 ? "personnes ont" : "personne a"} répondu sur{" "}
        {data.invited_count}. Réponses anonymes.
      </p>
      {data.permissions.close && (
        <Button variant="danger" className="mt-4" onClick={() => setClosing(true)}>
          Clore le sondage
        </Button>
      )}
      {data.questions.map((question) => (
        <ResultBars
          key={question.id}
          title={question.question}
          description={question.description}
          multiple={!question.single_response}
          options={question.options}
          respondents={question.respondent_count}
        />
      ))}
      {closing && <ClosePollModal poll={data} onClose={() => setClosing(false)} />}
    </section>
  );
}
