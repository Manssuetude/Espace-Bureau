import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { formatDay, formatMomentDay } from "@/app/pages/roles/labels";
import { optionsOf, THEME_STATUSES } from "@/app/pages/seances/labels";
import { PollStateBadge } from "@/app/pages/seances/PollStateBadge";
import { ResultBars } from "@/app/pages/seances/ResultBars";
import { SessionFormModal } from "@/app/pages/seances/sessionModals";
import {
  CloseWindowModal,
  type Decision,
  DecisionModal,
  OpenWindowModal,
  StartVoteModal,
} from "@/app/pages/seances/themeModals";
import {
  Badge,
  Banner,
  Button,
  type DataColumn,
  DataView,
  ErrorState,
  LoadingState,
  type Tone,
} from "@/components/common";
import { type Theme, type ThemeStatus, type ThemeVote, useThemePeriod, useThemes } from "@/modules/seances/themes";
import { apiErrorMessage } from "@/modules/socle/api";

const TONES: Record<ThemeStatus, Tone> = {
  pending: "warning",
  approved: "success",
  rejected: "neutral",
  current: "info",
};

type Winner = { theme_id: string; title: string };
type OpenModal = "open" | "close" | "vote" | { theme: Theme; decision: Decision } | { plan: Winner } | null;

function Vote({
  vote,
  planned,
  onPlan,
}: {
  vote: ThemeVote;
  /** Thèmes qui ont déjà une séance. */
  planned: string[];
  onPlan?: (winner: Winner) => void;
}) {
  const winners = vote.options.filter((option) => vote.winner_ids.includes(option.theme_id));
  return (
    <section aria-label="Dernier vote" className="mt-6 rounded-ui border border-ui-border p-4">
      <h2 className="flex flex-wrap items-center gap-3 text-lg font-semibold">
        Dernier vote <PollStateBadge state={vote.state} />
      </h2>
      <p className="text-sm text-ui-text-muted">
        {vote.state === "open" ? "Jusqu'au" : "Fin prévue le"} {formatDay(vote.end_date)}. {vote.respondent_count} sur{" "}
        {vote.invited_count} ont voté. <Link to={`/seances/sondages/${vote.poll_id}`}>Voir le sondage</Link>
      </p>
      {vote.state === "closed" && (
        <Banner tone={winners.length === 1 ? "success" : "warning"} className="mt-3">
          {winners.length === 0 && "Personne n'a voté : il n'y a pas de thème gagnant."}
          {winners.length === 1 && `Thème gagnant : « ${winners[0]?.title} ».`}
          {winners.length > 1 && "Égalité : au Bureau de choisir parmi les thèmes en tête."}
        </Banner>
      )}
      {winners.some((winner) => planned.includes(winner.theme_id)) && (
        <p className="mt-3 text-sm">La séance de ce vote est créée.</p>
      )}
      {onPlan && !winners.some((winner) => planned.includes(winner.theme_id)) && winners.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {winners.map((winner) => (
            <Button key={winner.theme_id} onClick={() => onPlan(winner)}>
              {winners.length === 1 ? "Créer la séance" : `Créer la séance : ${winner.title}`}
            </Button>
          ))}
        </div>
      )}
      <ResultBars
        title="Votes par thème"
        multiple
        options={vote.options.map(({ theme_id, title, votes }) => ({ id: theme_id, label: title, votes }))}
        respondents={vote.respondent_count}
      />
    </section>
  );
}

/** Thèmes (EB-031) : ouvrir les propositions, trier, faire voter, créer la séance du thème gagnant. */
export function ThemesPage({ canManage, canPlan }: { canManage: boolean; canPlan: boolean }) {
  const navigate = useNavigate();
  const period = useThemePeriod();
  const { data, isPending, isError, error, refetch } = useThemes();
  const [modal, setModal] = useState<OpenModal>(null);
  const close = () => setModal(null);

  if (period.isPending) return <LoadingState />;
  if (period.isError)
    return (
      <ErrorState
        title={apiErrorMessage(period.error, "Les thèmes n'ont pas pu être chargés.")}
        onRetry={() => void period.refetch()}
      />
    );
  const { window, vote } = period.data;
  const voting = vote?.state === "open" ? vote.options.map((option) => option.theme_id) : [];
  const approved = (data ?? []).filter((theme) => theme.status === "approved" && theme.session_count === 0);
  const planned = (data ?? []).filter((theme) => theme.session_count > 0).map((theme) => theme.id);

  const columns: DataColumn<Theme>[] = [
    {
      key: "title",
      header: "Thème",
      cardTitle: true,
      sortValue: (theme) => theme.title,
      render: (theme) => (
        <div>
          <span className="font-semibold">{theme.title}</span>
          <p className="whitespace-pre-line text-sm font-normal text-ui-text-muted">{theme.description}</p>
        </div>
      ),
    },
    {
      key: "author",
      header: "Proposé par",
      sortValue: (theme) => theme.submitted_at ?? "",
      render: (theme) =>
        [theme.submitted_by_name ?? "Inconnu", theme.submitted_at && `le ${formatMomentDay(theme.submitted_at)}`]
          .filter(Boolean)
          .join(", "),
    },
    { key: "sessions", header: "Séances", sortValue: (theme) => theme.session_count, render: (t) => t.session_count },
    {
      key: "status",
      header: "État",
      filter: { options: optionsOf(THEME_STATUSES), value: (theme) => theme.status },
      render: (theme) => (
        <div>
          <Badge tone={TONES[theme.status]}>{THEME_STATUSES[theme.status]}</Badge>
          {theme.review_notes && <p className="mt-1 text-sm">{theme.review_notes}</p>}
        </div>
      ),
    },
  ];
  if (canManage)
    columns.push({
      key: "actions",
      header: "Actions",
      render: (theme) =>
        voting.includes(theme.id) ? (
          "Soumis au vote"
        ) : (
          <div className="flex flex-wrap gap-2">
            {theme.status !== "approved" && (
              <Button
                size="sm"
                variant="secondary"
                aria-label={`Accepter ${theme.title}`}
                onClick={() => setModal({ theme, decision: "approved" })}
              >
                Accepter
              </Button>
            )}
            {theme.status !== "rejected" && (
              <Button
                size="sm"
                variant="ghost"
                aria-label={`Écarter ${theme.title}`}
                onClick={() => setModal({ theme, decision: "rejected" })}
              >
                Écarter
              </Button>
            )}
          </div>
        ),
    });

  return (
    <section>
      <h2 className="sr-only">Thèmes</h2>
      <p className="text-sm">
        {window?.is_open
          ? `Propositions ouvertes jusqu'au ${formatMomentDay(window.ends_at)} inclus. ${window.proposal_count} reçue${window.proposal_count > 1 ? "s" : ""}.`
          : "Propositions fermées."}
      </p>
      {canManage && (
        <div className="mt-3 flex flex-wrap gap-2">
          {window?.is_open ? (
            <Button variant="secondary" onClick={() => setModal("close")}>
              Fermer les propositions
            </Button>
          ) : (
            <Button variant="secondary" onClick={() => setModal("open")}>
              Ouvrir les propositions
            </Button>
          )}
          {window && voting.length === 0 && approved.length >= 2 && (
            <Button onClick={() => setModal("vote")}>Lancer le vote</Button>
          )}
        </div>
      )}
      {vote && <Vote vote={vote} planned={planned} onPlan={canPlan ? (plan) => setModal({ plan }) : undefined} />}
      <DataView
        id="themes"
        className="mt-6"
        caption="Thèmes proposés"
        rows={data ?? []}
        columns={columns}
        getRowId={(theme) => theme.id}
        searchText={(theme) => [theme.title, theme.category, theme.submitted_by_name].filter(Boolean).join(" ")}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les thèmes n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucun thème proposé" }}
      />
      {modal === "open" && <OpenWindowModal onClose={close} />}
      {modal === "close" && <CloseWindowModal onClose={close} />}
      {modal === "vote" && <StartVoteModal themes={approved} windowOpen={window?.is_open ?? false} onClose={close} />}
      {modal && typeof modal === "object" && "theme" in modal && <DecisionModal {...modal} onClose={close} />}
      {modal && typeof modal === "object" && "plan" in modal && (
        <SessionFormModal
          winner={modal.plan}
          onClose={close}
          onDone={(id) => id !== null && navigate(`/seances/${id}`)}
        />
      )}
    </section>
  );
}
