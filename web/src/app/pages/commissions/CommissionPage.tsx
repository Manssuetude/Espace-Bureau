import { type ReactNode, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { ApplicationsTab } from "@/app/pages/commissions/ApplicationsTab";
import { CapabilitiesTab } from "@/app/pages/commissions/CapabilitiesTab";
import {
  AddMemberModal,
  ArchiveModal,
  RemoveMemberModal,
  SettingsModal,
  ViceModal,
} from "@/app/pages/commissions/modals";
import { LeaderModal } from "@/app/pages/commissions/LeaderModal";
import { ObjectivesTab } from "@/app/pages/commissions/ObjectivesTab";
import { ActionsTab } from "@/app/pages/commissions/readTabs";
import { ShowcaseTab } from "@/app/pages/commissions/ShowcaseTab";
import { type TeamChange, TeamTab } from "@/app/pages/commissions/TeamTab";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatMoment } from "@/app/pages/roles/labels";
import { Badge, Banner, Button, ErrorState, LoadingState, TabPanel, Tabs } from "@/components/common";
import { type CommissionDetail, useCommission } from "@/modules/seances/commissions";
import { apiErrorCode, apiErrorMessage, type MyRights } from "@/modules/socle/api";

type Open = "settings" | "archive" | TeamChange | null;

interface TabProps {
  commission: CommissionDetail;
  open: (modal: Open) => void;
}

function ExternalLink({ href }: { href: string | null }) {
  if (!href) return <>Aucun</>;
  // Les anciens liens ne sont pas passés par le contrôle de l'API.
  if (!href.startsWith("https://")) return <>{href}</>;
  return (
    <a href={href} target="_blank" rel="noreferrer" className="break-all">
      {href}
    </a>
  );
}

function SettingsTab({ commission, open }: TabProps) {
  const { settings, permissions } = commission;
  const lines: [string, ReactNode][] = [
    ["Nom", commission.name],
    ["Candidatures", commission.applications_open ? "Ouvertes" : "Fermées"],
    ["Lien WhatsApp", <ExternalLink key="whatsapp" href={settings?.whatsapp_url ?? null} />],
    ["Lien Drive", <ExternalLink key="drive" href={settings?.drive_url ?? null} />],
    ["Groupe Google", settings?.google_group_email ?? "Aucun"],
  ];
  return (
    <>
      <dl className="mt-4 space-y-3 text-sm">
        {lines.map(([label, value]) => (
          <div key={label}>
            <dt className="font-semibold">{label}</dt>
            <dd className="whitespace-pre-line break-words">{value}</dd>
          </div>
        ))}
      </dl>
      {permissions.edit && !commission.is_archived && (
        <div className="mt-6 flex flex-wrap gap-3">
          <Button onClick={() => open("settings")}>Modifier</Button>
          <Button variant="danger" onClick={() => open("archive")}>
            Archiver
          </Button>
        </div>
      )}
    </>
  );
}

/** Onglets montrés : ceux dont la personne a le droit. */
function tabsOf(commission: CommissionDetail) {
  const { permissions } = commission;
  return [
    { value: "equipe", label: "Équipe et historique", shown: true },
    {
      value: "candidatures",
      label:
        commission.pending_application_count > 0
          ? `Candidatures (${commission.pending_application_count})`
          : "Candidatures",
      shown: permissions.follow,
    },
    { value: "actions", label: "Actions", shown: permissions.actions },
    { value: "objectifs", label: "Objectifs", shown: permissions.follow },
    { value: "vitrine", label: "Vitrine", shown: true },
    { value: "reglages", label: "Réglages", shown: permissions.follow },
    { value: "capacites", label: "Capacités", shown: permissions.capabilities },
  ].filter((item) => item.shown);
}

function ArchivedNotice({ commission }: { commission: CommissionDetail }) {
  return (
    <Banner tone="info" className="mb-4">
      {commission.archived_at
        ? `Archivée le ${formatMoment(commission.archived_at)}${commission.archived_by_name ? ` par ${commission.archived_by_name}` : ""}.`
        : "Archivée depuis l'Espace Membre."}
      {commission.archive_reason && ` Raison : ${commission.archive_reason}`}
    </Banner>
  );
}

function CommissionModals({
  modal,
  commission,
  onClose,
}: {
  modal: Open;
  commission: CommissionDetail;
  onClose: () => void;
}) {
  return (
    <>
      {modal === "member" && <AddMemberModal commission={commission} onClose={onClose} />}
      {modal === "vice" && <ViceModal commission={commission} onClose={onClose} />}
      {modal === "settings" && <SettingsModal commission={commission} onClose={onClose} />}
      {modal === "archive" && <ArchiveModal commission={commission} onClose={onClose} />}
      {modal !== null && typeof modal === "object" && "action" in modal && (
        <LeaderModal commission={commission} change={modal} onClose={onClose} />
      )}
      {modal !== null && typeof modal === "object" && !("action" in modal) && (
        <RemoveMemberModal commission={commission} member={modal} onClose={onClose} />
      )}
    </>
  );
}

/** Fiche d'une commission. Un onglet dont la personne n'a pas le droit n'est pas montré. */
export function CommissionPage({ rights }: { rights: MyRights }) {
  const { commissionId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const [modal, setModal] = useState<Open>(null);
  const { data, isPending, isError, error, refetch } = useCommission(commissionId);

  if (isPending) return <LoadingState />;
  if (isError) {
    if (apiErrorCode(error) === "introuvable") return <NotFoundPage />;
    return (
      <ErrorState
        description={apiErrorMessage(error, "La commission n'a pas pu être chargée.")}
        onRetry={() => void refetch()}
      />
    );
  }

  const tabs = tabsOf(data);
  const tab = tabs.find((item) => item.value === params.get("onglet"))?.value ?? "equipe";

  return (
    <section>
      <Link to="/commissions" className={BACK_LINK}>
        Toutes les commissions
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {data.name}
        {data.is_archived && <Badge tone="warning">Archivée</Badge>}
      </h1>
      {data.is_archived && <ArchivedNotice commission={data} />}
      <Tabs
        id="commission"
        label="Commission"
        tabs={tabs.map(({ value, label }) => ({ value, label }))}
        value={tab}
        onChange={(value) => setParams(value === "equipe" ? {} : { onglet: value }, { replace: true })}
      />
      <TabPanel id="commission" value={tab}>
        {tab === "equipe" && <TeamTab commission={data} open={setModal} rights={rights} />}
        {tab === "candidatures" && <ApplicationsTab commission={data} />}
        {tab === "actions" && <ActionsTab id={data.id} />}
        {tab === "objectifs" && <ObjectivesTab commission={data} />}
        {tab === "vitrine" && <ShowcaseTab commission={data} />}
        {tab === "reglages" && <SettingsTab commission={data} open={setModal} />}
        {tab === "capacites" && <CapabilitiesTab commission={data} />}
      </TabPanel>

      <CommissionModals modal={modal} commission={data} onClose={() => setModal(null)} />
    </section>
  );
}
