import { type ReactNode, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { STATUS_BADGES } from "@/app/pages/seances/awardLabels";
import { CategoryModal, FinalistsModal } from "@/app/pages/seances/awardModals";
import { BACK_LINK, formatMoment } from "@/app/pages/roles/labels";
import { Badge, Button, ErrorState, LoadingState } from "@/components/common";
import { type AwardDetail, useAward } from "@/modules/seances/awards";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

function People({ title, empty, children }: { title: string; empty: string; children: ReactNode[] }) {
  return (
    <>
      <h2 className="mb-2 mt-6 text-lg font-semibold">{title}</h2>
      {children.length === 0 ? (
        <p className="text-sm text-ui-text-muted">{empty}</p>
      ) : (
        <ul aria-label={title} className="divide-y divide-ui-border rounded-ui border border-ui-border text-sm">
          {children}
        </ul>
      )}
    </>
  );
}

const ROW = "flex flex-wrap items-center gap-3 px-4 py-2";

function canChooseFinalists(award: AwardDetail): boolean {
  return (
    award.target_type === "member" &&
    award.nominees.some((item) => !item.is_finalist) &&
    award.voter_count === 0 &&
    ["curation", "vote_scheduled", "vote_open"].includes(award.status)
  );
}

/** Fiche d'un prix (EB-036) : personnes proposées, finalistes, résultat. */
export function AwardPage() {
  const { categoryId = "" } = useParams();
  const { data, isPending, isError, error, refetch } = useAward(categoryId);
  const [opened, setOpened] = useState<"edit" | "finalists" | null>(null);
  if (isPending) return <LoadingState />;
  if (isError) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState title={apiErrorMessage(error, "Le prix n'a pas pu être chargé.")} onRetry={() => void refetch()} />
    );
  }
  const badge = STATUS_BADGES[data.status];
  return (
    <section>
      <Link to={`/seances/awards?edition=${data.edition_year}`} className={BACK_LINK}>
        Tous les prix {data.edition_year}
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {`${data.icon} ${data.name}`.trim()}
        <Badge tone={badge.tone}>{badge.label}</Badge>
      </h1>
      {data.description && <p className="mb-3 whitespace-pre-line text-sm">{data.description}</p>}
      {data.reveal_at && <p className="mb-3 text-sm">Dévoilé aux membres le {formatMoment(data.reveal_at)}</p>}
      {data.can_manage && data.status !== "results_published" && (
        <div className="flex flex-wrap gap-3">
          {canChooseFinalists(data) && <Button onClick={() => setOpened("finalists")}>Choisir les finalistes</Button>}
          <Button variant="secondary" onClick={() => setOpened("edit")}>
            Modifier
          </Button>
        </div>
      )}
      <People title="Finalistes" empty="Aucun finaliste pour l'instant.">
        {data.finalists.map((item) => (
          <li key={item.id} className={ROW}>
            {item.name}
            {item.votes !== null && <span className="text-ui-text-muted">{item.votes} voix</span>}
            {item.is_winner && <Badge tone="success">Lauréat</Badge>}
          </li>
        ))}
      </People>
      {data.target_type === "member" ? (
        <People title="Personnes proposées" empty="Personne n'a encore été proposé.">
          {data.nominees.map((item) => (
            <li key={item.user_id} className={ROW}>
              {item.name}
              <span className="text-ui-text-muted">
                {item.count} {item.count > 1 ? "propositions" : "proposition"}
              </span>
            </li>
          ))}
        </People>
      ) : (
        <p className="mt-6 text-sm text-ui-text-muted">Toutes les commissions actives sont finalistes d'office.</p>
      )}
      {opened === "edit" && <CategoryModal category={data} onClose={() => setOpened(null)} />}
      {opened === "finalists" && <FinalistsModal category={data} onClose={() => setOpened(null)} />}
    </section>
  );
}
