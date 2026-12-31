import { type ReactNode, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatDay, formatMoment } from "@/app/pages/roles/labels";
import { AttendanceTab } from "@/app/pages/seances/AttendanceTab";
import { RegistrantsTab } from "@/app/pages/seances/RegistrantsTab";
import { hoursOf, placeOf } from "@/app/pages/seances/labels";
import { SessionStatusBadge } from "@/app/pages/seances/SessionStatusBadge";
import { CancelSessionModal, SessionFormModal } from "@/app/pages/seances/sessionModals";
import { Banner, Button, ErrorState, LoadingState, TabPanel, Tabs } from "@/components/common";
import { type SessionDetail, useSession } from "@/modules/seances/seances";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

function CancellationNotice({ cancellation }: { cancellation: NonNullable<SessionDetail["cancellation"]> }) {
  const { cancelled_at, cancelled_by_name, reason, not_mailed } = cancellation;
  return (
    <div className="mb-4 space-y-3">
      <Banner tone="info" title="Séance annulée">
        {cancelled_at
          ? `Le ${formatMoment(cancelled_at)}${cancelled_by_name ? ` par ${cancelled_by_name}` : ""}.`
          : "Annulée avant l'Espace Bureau, sans raison connue."}
        {reason && ` Raison : ${reason}`}
      </Banner>
      {not_mailed.length > 0 && (
        <Banner tone="warning" title="Mail non envoyé à certaines personnes">
          Elles ont la notification dans l'Espace Membre, mais préviens-les autrement : {not_mailed.join(", ")}.
        </Banner>
      )}
    </div>
  );
}

function Details({ session }: { session: SessionDetail }) {
  const rows: [string, ReactNode][] = [
    ["Date", session.date ? formatDay(session.date) : "Non renseignée"],
    ["Horaire", hoursOf(session) || "Non renseigné"],
    ["Type", session.type_label],
    ["Thème", session.theme ?? "Non renseigné"],
    ["Salle", placeOf(session)],
  ];
  if (!session.is_online && session.location_address && session.location_address !== session.location_name) {
    rows.push(["Adresse", session.location_address]);
  }
  if (!session.is_online && session.location_instructions) {
    rows.push(["Accès", session.location_instructions]);
  }
  rows.push([
    "Inscrits",
    `${session.registered_count} sur ${session.max_participants} places ` +
      `(membres : ${session.member_count}, invités : ${session.guest_count})`,
  ]);
  return (
    <>
      <dl className="mt-4 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[10rem_1fr]">
        {rows.map(([label, value]) => (
          <div key={label} className="sm:contents">
            <dt className="font-semibold">{label}</dt>
            <dd className="whitespace-pre-line">{value}</dd>
          </div>
        ))}
      </dl>
      {session.description && (
        <>
          <h2 className="mb-2 mt-6 text-lg font-semibold">Description</h2>
          <p className="whitespace-pre-line text-sm">{session.description}</p>
        </>
      )}
    </>
  );
}

function SessionActions({ id, onOpen }: { id: string; onOpen: (modal: "edit" | "cancel") => void }) {
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-3">
        <Button variant="secondary" onClick={() => onOpen("edit")}>
          Modifier
        </Button>
        <Button variant="danger" onClick={() => onOpen("cancel")}>
          Annuler la séance
        </Button>
      </div>
      <p className="mb-4">
        <Link to={`/seances/${id}/qr`}>QR de présence</Link>
      </p>
    </>
  );
}

/** Fiche d'une séance (EB-025) et ses inscrits (EB-026). */
export function SessionPage() {
  const { sessionId = "" } = useParams();
  const { data, isPending, isError, error, refetch } = useSession(sessionId);
  const [params, setParams] = useSearchParams();
  const [modal, setModal] = useState<"edit" | "cancel" | null>(null);
  if (isPending) return <LoadingState />;
  if (isError) {
    // 422 : l'adresse ne contient pas un identifiant.
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState title={apiErrorMessage(error, "La séance n'a pas pu être chargée.")} onRetry={() => void refetch()} />
    );
  }
  const tabs = [
    { value: "informations", label: "Informations" },
    { value: "inscrits", label: `Inscrits (${data.registered_count})` },
    ...(data.status === "cancelled" ? [] : [{ value: "presences", label: "Présences" }]),
  ];
  const tab = tabs.find((item) => item.value === params.get("onglet"))?.value ?? "informations";
  return (
    <section>
      <Link to="/seances" className={BACK_LINK}>
        Toutes les séances
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {data.title}
        <SessionStatusBadge status={data.status} />
      </h1>
      {data.cancellation && <CancellationNotice cancellation={data.cancellation} />}
      {data.permissions.edit && <SessionActions id={data.id} onOpen={setModal} />}
      <Tabs
        id="seance"
        label="Séance"
        tabs={tabs}
        value={tab}
        onChange={(value) => setParams(value === "informations" ? {} : { onglet: value }, { replace: true })}
      />
      <TabPanel id="seance" value={tab}>
        {tab === "informations" && <Details session={data} />}
        {tab === "inscrits" && <RegistrantsTab sessionId={data.id} />}
        {tab === "presences" && <AttendanceTab sessionId={data.id} />}
      </TabPanel>
      {modal === "edit" && <SessionFormModal session={data} onClose={() => setModal(null)} />}
      {modal === "cancel" && <CancelSessionModal session={data} onClose={() => setModal(null)} />}
    </section>
  );
}
