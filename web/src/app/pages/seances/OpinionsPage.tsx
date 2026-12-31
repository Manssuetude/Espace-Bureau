import { Link, useParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatDay } from "@/app/pages/roles/labels";
import { formatAverage } from "@/app/pages/seances/labels";
import { ResultBars } from "@/app/pages/seances/ResultBars";
import { ErrorState, LoadingState } from "@/components/common";
import { useOpinions } from "@/modules/seances/apresSeance";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

/** Avis sur une séance (EB-033), sans auteur ni date. */
export function OpinionsPage() {
  const { sessionId = "" } = useParams();
  const { data, isPending, isError, error, refetch } = useOpinions(sessionId);
  if (isPending) return <LoadingState />;
  if (isError) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState
        title={apiErrorMessage(error, "Les avis n'ont pas pu être chargés.")}
        onRetry={() => void refetch()}
      />
    );
  }
  return (
    <section>
      <Link to="/seances/avis" className={BACK_LINK}>
        Tous les avis
      </Link>
      <h1 className="mb-1 text-2xl font-semibold">Avis : {data.title}</h1>
      <p className="text-sm text-ui-text-muted">
        {data.date && `Séance du ${formatDay(data.date)}. `}Avis anonymes, de 1 à 5.
      </p>
      {data.average_rating === null ? (
        <p className="mt-4 text-sm">Aucun avis pour cette séance.</p>
      ) : (
        <>
          <p className="mt-4 text-lg font-semibold">
            {formatAverage(data.average_rating)} sur 5, {data.rating_count} avis
          </p>
          <ResultBars
            title="Notes"
            multiple={false}
            options={data.ratings.map(({ rating, count }) => ({
              id: String(rating),
              label: `${rating} sur 5`,
              votes: count,
            }))}
            respondents={data.rating_count}
          />
          <h2 className="mb-3 mt-6 text-lg font-semibold">Commentaires</h2>
          {data.comments.length === 0 ? (
            <p className="text-sm">Aucun commentaire.</p>
          ) : (
            <ul aria-label="Commentaires" className="space-y-3">
              {data.comments.map(({ rating, comment }, index) => (
                <li key={index} className="rounded-ui border border-ui-border p-4 text-sm">
                  <p className="font-semibold">{rating} sur 5</p>
                  <p className="whitespace-pre-line break-words">{comment}</p>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
