import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { DATE_FIELDS, PHASES, STATUS_BADGES } from "@/app/pages/seances/awardLabels";
import {
  CalendarModal,
  CategoryModal,
  EditionModal,
  type SimpleAction,
  SimpleActionModal,
} from "@/app/pages/seances/awardModals";
import { formatDay, formatMoment } from "@/app/pages/roles/labels";
import {
  Badge,
  Banner,
  Button,
  cx,
  type DataColumn,
  DataView,
  ErrorState,
  LoadingState,
  Select,
} from "@/components/common";
import { type AwardCategory, type Awards, useAwards } from "@/modules/seances/awards";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

type Opened = SimpleAction | "calendar" | "create" | "edition" | null;

const COLUMNS: DataColumn<AwardCategory>[] = [
  {
    key: "name",
    header: "Prix",
    cardTitle: true,
    sortValue: (category) => category.name,
    render: (category) => (
      <Link to={`/seances/awards/${category.id}`} className="inline-flex min-h-target items-center font-semibold">
        {`${category.icon} ${category.name}`.trim()}
      </Link>
    ),
  },
  {
    key: "status",
    header: "État",
    sortValue: ({ status }) => STATUS_BADGES[status].label,
    render: ({ status }) => <Badge tone={STATUS_BADGES[status].tone}>{STATUS_BADGES[status].label}</Badge>,
  },
  { key: "nominations", header: "Propositions", render: (category) => category.nomination_count },
  { key: "finalists", header: "Finalistes", render: (category) => category.finalist_count },
  { key: "voters", header: "Votants", render: (category) => category.voter_count },
];

function PhaseSteps({ awards }: { awards: Awards }) {
  return (
    <ol aria-label="Phases de l'édition" className="mb-4 flex flex-wrap gap-2 text-sm">
      {PHASES.map(({ id, label }) => (
        <li
          key={id}
          aria-current={id === awards.phase ? "step" : undefined}
          className={cx(
            "rounded-ui border px-3 py-1",
            id === awards.phase
              ? "border-ui-primary bg-ui-primary/10 font-semibold text-ui-primary"
              : "border-ui-border text-ui-text-muted",
          )}
        >
          {label}
        </li>
      ))}
    </ol>
  );
}

function CalendarSummary({ awards }: { awards: Awards }) {
  const session = awards.sessions.find(({ id }) => id === awards.ceremony_session_id);
  return (
    <dl className="mb-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[14rem_1fr]">
      {DATE_FIELDS.map(({ name, label }) => {
        const value = awards[name];
        return (
          <div key={name} className="contents">
            <dt className="font-semibold">{label}</dt>
            <dd>{value ? formatMoment(value) : "Pas encore réglé"}</dd>
          </div>
        );
      })}
      <dt className="font-semibold">Séance de la cérémonie</dt>
      <dd>{session ? `${session.title} (${formatDay(session.date)})` : "Pas encore choisie"}</dd>
      <dt className="font-semibold">Participation</dt>
      <dd>
        {awards.nominator_count} membres ont proposé et {awards.voter_count} ont voté, sur {awards.active_member_count}{" "}
        membres actifs
      </dd>
    </dl>
  );
}

function Actions({ awards, onOpen }: { awards: Awards; onOpen: (opened: Opened) => void }) {
  const has = (status: AwardCategory["status"]) => awards.categories.some((category) => category.status === status);
  return (
    <div className="mb-6 flex flex-wrap gap-3">
      <Button onClick={() => onOpen("calendar")}>Régler le calendrier</Button>
      <Button variant="secondary" onClick={() => onOpen("create")}>
        Nouveau prix
      </Button>
      {awards.teasing_start_at && awards.nomination_start_at && awards.phase !== "published" && (
        <Button variant="secondary" onClick={() => onOpen("reveals")}>
          Répartir les révélations
        </Button>
      )}
      {["not_started", "published"].includes(awards.phase) && !has("awaiting_ceremony") && (
        <Button variant="secondary" onClick={() => onOpen("edition")}>
          Ouvrir une nouvelle édition
        </Button>
      )}
      {has("nomination") && (
        <Button variant="secondary" onClick={() => onOpen("close")}>
          Clore les nominations
        </Button>
      )}
      {has("curation") && (
        <Button variant="secondary" onClick={() => onOpen("reopen")}>
          Rouvrir les nominations
        </Button>
      )}
      {has("awaiting_ceremony") && (
        <>
          <Link
            to="/seances/awards/ceremonie"
            className="inline-flex min-h-target items-center rounded-ui border border-ui-border px-4 text-sm font-semibold"
          >
            Préparer la cérémonie
          </Link>
          <Button variant="secondary" onClick={() => onOpen("publish")}>
            Publier les résultats
          </Button>
        </>
      )}
    </div>
  );
}

function AwardModals({
  awards,
  opened,
  onClose,
  onNewEdition,
}: {
  awards: Awards;
  opened: Opened;
  onClose: () => void;
  onNewEdition: () => void;
}) {
  return (
    <>
      {opened === "calendar" && <CalendarModal awards={awards} onClose={onClose} />}
      {opened === "create" && <CategoryModal onClose={onClose} />}
      {opened === "edition" && (
        <EditionModal
          awards={awards}
          onClose={() => {
            onClose();
            onNewEdition();
          }}
        />
      )}
      {opened && opened !== "calendar" && opened !== "create" && opened !== "edition" && (
        <SimpleActionModal action={opened} onClose={onClose} />
      )}
    </>
  );
}

/** Awards (EB-036) : édition en cours, calendrier et prix. Une édition passée se consulte seulement. */
export function AwardsPage() {
  const [params, setParams] = useSearchParams();
  const { data, isPending, isError, error, refetch } = useAwards(params.get("edition"));
  const [opened, setOpened] = useState<Opened>(null);
  if (isPending) return <LoadingState />;
  if (isError) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState
        title={apiErrorMessage(error, "Les Awards n'ont pas pu être chargés.")}
        onRetry={() => void refetch()}
      />
    );
  }
  return (
    <section>
      <h2 className="mb-3 text-xl font-semibold">Awards {data.edition_year}</h2>
      {data.editions.length > 1 && (
        <Select
          label="Édition"
          className="mb-4 max-w-xs"
          value={String(data.edition_year)}
          onChange={(event) => setParams({ edition: event.target.value }, { replace: true })}
          options={data.editions.map((year) => ({ value: String(year), label: String(year) }))}
        />
      )}
      {data.is_current ? (
        <>
          <PhaseSteps awards={data} />
          <CalendarSummary awards={data} />
        </>
      ) : (
        <Banner tone="info" className="mb-4">
          Édition passée, en lecture seule. {data.nominator_count} membres ont proposé et {data.voter_count} ont voté.
        </Banner>
      )}
      {data.can_manage && <Actions awards={data} onOpen={setOpened} />}
      <DataView
        id="awards"
        caption="Prix"
        rows={data.categories}
        columns={COLUMNS}
        getRowId={(category) => category.id}
        empty={{ title: "Aucun prix" }}
      />
      <AwardModals
        awards={data}
        opened={opened}
        onClose={() => setOpened(null)}
        onNewEdition={() => setParams({}, { replace: true })}
      />
    </section>
  );
}
