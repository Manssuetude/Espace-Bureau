import { type ReactNode, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { ApplicationsTab } from "@/app/pages/commissions/ApplicationsTab";
import { CapabilitiesTab } from "@/app/pages/commissions/CapabilitiesTab";
import {
  AddMemberModal,
  ArchiveModal,
  LeaderModal,
  RemoveMemberModal,
  SettingsModal,
  ViceModal,
} from "@/app/pages/commissions/modals";
import { ActionsTab, ObjectivesTab } from "@/app/pages/commissions/readTabs";
import { canRead } from "@/app/navigation";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatMoment, fullName } from "@/app/pages/roles/labels";
import { Badge, Banner, Button, ErrorState, LoadingState, TabPanel, Tabs } from "@/components/common";
import { type CommissionDetail, type TeamMember, type TeamRole, useCommission } from "@/modules/seances/commissions";
import { apiErrorCode, apiErrorMessage, type MyRights } from "@/modules/socle/api";

const ROLE_LABELS: Record<TeamRole, string> = {
  leader: "Responsable",
  vice: "Vice-responsable",
  member: "Membre",
};

const LIST = "divide-y divide-ui-border rounded-ui border border-ui-border";
const HEADING = "mb-2 mt-6 text-lg font-semibold";

type Open = "member" | "leader" | "vice" | "settings" | "archive" | TeamMember | null;

interface TabProps {
  commission: CommissionDetail;
  open: (modal: Open) => void;
}

function LeaderNotice({ commission, isAdmin }: { commission: CommissionDetail; isAdmin: boolean }) {
  const { leader } = commission;
  if (commission.is_archived) return null;
  if (leader === null) return <Banner tone="warning">Cette commission n'a pas de responsable.</Banner>;
  if (!leader.confirmed) {
    return (
      <Banner tone="warning" title="Responsable à confirmer">
        {fullName(leader)} vient de l'ancien réglage de l'Espace Membre.
        {commission.permissions.edit && " Nomme cette personne, ou une autre, pour lui ouvrir l'Espace Bureau."}
      </Banner>
    );
  }
  if (commission.leader_has_access) return null;
  return (
    <Banner tone="warning" title="Responsable sans accès">
      {fullName(leader)} n'a pas encore accès à l'Espace Bureau : un admin doit vérifier son adresse @manssuetude.com.
      {isAdmin && (
        <>
          {" "}
          <Link to={`/roles/personnes/${leader.user_id}`}>Voir ses accès</Link>
        </>
      )}
    </Banner>
  );
}

function TeamTab({ commission, open, rights }: TabProps & { rights: MyRights }) {
  const canOpenMember = canRead(rights, "secretariat", ["membres"]);
  const { team, former_members: former, permissions, leader } = commission;
  const editable = !commission.is_archived;
  return (
    <>
      <div className="mt-4 space-y-3">
        <LeaderNotice commission={commission} isAdmin={rights.is_admin} />
        {editable && (permissions.edit || permissions.manage_team) && (
          <div className="flex flex-wrap gap-3">
            {permissions.edit && (
              <Button variant="secondary" onClick={() => open("leader")}>
                Nommer le responsable
              </Button>
            )}
            {permissions.manage_team && (
              <>
                <Button variant="secondary" onClick={() => open("vice")}>
                  Nommer le vice-responsable
                </Button>
                <Button variant="secondary" onClick={() => open("member")}>
                  Ajouter un membre
                </Button>
              </>
            )}
          </div>
        )}
      </div>

      <h2 className={HEADING}>Équipe ({team.length})</h2>
      {team.length === 0 ? (
        <p className="text-sm text-ui-text-muted">Aucun membre.</p>
      ) : (
        <ul aria-label="Équipe" className={LIST}>
          {team.map((member) => (
            <li key={member.id} className="flex min-h-target flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm">
              <span className="font-semibold">
                {canOpenMember ? <Link to={`/membres/${member.user_id}`}>{fullName(member)}</Link> : fullName(member)}
              </span>
              {member.role !== "member" && <Badge tone="primary">{ROLE_LABELS[member.role]}</Badge>}
              <span className="text-ui-text-muted">depuis le {formatMoment(member.joined_at)}</span>
              {editable && permissions.manage_team && member.user_id !== leader?.user_id && (
                <Button
                  variant="ghost"
                  className="ml-auto"
                  aria-label={`Retirer ${fullName(member)}`}
                  onClick={() => open(member)}
                >
                  Retirer
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      <h2 className={HEADING}>Historique</h2>
      {former.length === 0 ? (
        <p className="text-sm text-ui-text-muted">Aucun départ ni changement de rôle.</p>
      ) : (
        <ul aria-label="Historique" className={LIST}>
          {former.map((member) => (
            <li key={member.id} className="px-4 py-2 text-sm">
              <span className="font-semibold">{fullName(member)}</span>, {ROLE_LABELS[member.role].toLowerCase()}
              <span className="block text-ui-text-muted">
                du {formatMoment(member.joined_at)} au {member.left_at && formatMoment(member.left_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function ShowcaseTab({ commission }: { commission: CommissionDetail }) {
  return (
    <>
      <h2 className={HEADING}>Description</h2>
      <p className="whitespace-pre-line break-words">{commission.description?.trim() || "Aucune description."}</p>
    </>
  );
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
    ["Description", commission.description?.trim() || "Aucune"],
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

  const { permissions } = data;
  const tabs = [
    { value: "equipe", label: "Équipe et historique", shown: true },
    {
      value: "candidatures",
      label: data.pending_application_count > 0 ? `Candidatures (${data.pending_application_count})` : "Candidatures",
      shown: permissions.follow,
    },
    { value: "actions", label: "Actions", shown: permissions.actions },
    { value: "objectifs", label: "Objectifs", shown: permissions.follow },
    { value: "vitrine", label: "Vitrine", shown: true },
    { value: "reglages", label: "Réglages", shown: permissions.follow },
    { value: "capacites", label: "Capacités", shown: permissions.capabilities },
  ].filter((item) => item.shown);
  const tab = tabs.find((item) => item.value === params.get("onglet"))?.value ?? "equipe";
  const close = () => setModal(null);

  return (
    <section>
      <Link to="/commissions" className={BACK_LINK}>
        Toutes les commissions
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {data.name}
        {data.is_archived && <Badge tone="warning">Archivée</Badge>}
      </h1>
      {data.is_archived && (
        <Banner tone="info" className="mb-4">
          {data.archived_at
            ? `Archivée le ${formatMoment(data.archived_at)}${data.archived_by_name ? ` par ${data.archived_by_name}` : ""}.`
            : "Archivée depuis l'Espace Membre."}
          {data.archive_reason && ` Raison : ${data.archive_reason}`}
        </Banner>
      )}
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
        {tab === "objectifs" && <ObjectivesTab id={data.id} />}
        {tab === "vitrine" && <ShowcaseTab commission={data} />}
        {tab === "reglages" && <SettingsTab commission={data} open={setModal} />}
        {tab === "capacites" && <CapabilitiesTab commission={data} />}
      </TabPanel>

      {modal === "leader" && <LeaderModal commission={data} onClose={close} />}
      {modal === "member" && <AddMemberModal commission={data} onClose={close} />}
      {modal === "vice" && <ViceModal commission={data} onClose={close} />}
      {modal === "settings" && <SettingsModal commission={data} onClose={close} />}
      {modal === "archive" && <ArchiveModal commission={data} onClose={close} />}
      {modal !== null && typeof modal === "object" && (
        <RemoveMemberModal commission={data} member={modal} onClose={close} />
      )}
    </section>
  );
}
