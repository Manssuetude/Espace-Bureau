import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";

import { canRead } from "@/app/navigation";
import { StatusBadge } from "@/app/pages/membres/labels";
import { StatusSection } from "@/app/pages/membres/StatusSection";
import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatMomentDay, fullName } from "@/app/pages/roles/labels";
import { Avatar } from "@/app/shell/Avatar";
import { Badge, ErrorState, LoadingState, TabPanel, Tabs } from "@/components/common";
import type { MemberCommission, MemberContact, MemberDetail } from "@/modules/secretariat/api";
import { useMember } from "@/modules/secretariat/hooks";
import { apiErrorCode, apiErrorMessage, type MyRights } from "@/modules/socle/api";

const ROLE_LABELS: Record<MemberCommission["role"], string> = {
  leader: "Responsable",
  vice: "Vice-responsable",
  member: "Membre",
};

const HEADING = "mb-2 mt-6 text-lg font-semibold";
const LIST = "divide-y divide-ui-border rounded-ui border border-ui-border";

function Lines({ lines }: { lines: [label: string, value: ReactNode][] }) {
  return (
    <dl className="space-y-3 text-sm">
      {lines.map(([label, value]) => (
        <div key={label}>
          <dt className="font-semibold">{label}</dt>
          <dd className="break-words">{value || "Non renseigné"}</dd>
        </div>
      ))}
    </dl>
  );
}

function Contact({ contact }: { contact: MemberContact }) {
  const place = [contact.address, [contact.postal_code, contact.city].filter(Boolean).join(" ")].filter(Boolean);
  return (
    <>
      <h2 className={HEADING}>Coordonnées</h2>
      <p className="mb-3 text-sm text-ui-text-muted">
        En lecture seule : seul le membre les modifie, dans l'Espace Membre.
      </p>
      <Lines
        lines={[
          ["Mail de connexion", contact.email],
          ["Mail personnel", contact.personal_email],
          ["Téléphone", contact.phone],
          ["Adresse", place.join(", ")],
        ]}
      />
    </>
  );
}

function ProfileTab({ member, rights }: { member: MemberDetail; rights: MyRights }) {
  const canOpenCommission = canRead(rights, "seances", ["commissions"]);
  const commission = (id: string, name: string) =>
    canOpenCommission ? <Link to={`/commissions/${id}`}>{name}</Link> : name;
  return (
    <>
      <h2 className={HEADING}>Identité</h2>
      <Lines
        lines={[
          ["Prénom", member.first_name],
          ["Nom", member.last_name],
          ["Membre depuis", member.member_since && formatMomentDay(member.member_since)],
        ]}
      />
      <h2 className={HEADING}>Commissions</h2>
      {member.commissions.length === 0 ? (
        <p className="text-sm text-ui-text-muted">Aucune commission.</p>
      ) : (
        <ul aria-label="Commissions" className={LIST}>
          {member.commissions.map((item) => (
            <li key={item.id} className="px-4 py-3 text-sm">
              <span className="font-semibold">{commission(item.id, item.name)}</span>, {ROLE_LABELS[item.role]}
            </li>
          ))}
        </ul>
      )}
      {member.former_commissions.length > 0 && (
        <>
          <h2 className={HEADING}>Anciennes commissions et anciens rôles</h2>
          <ul aria-label="Anciennes commissions" className={LIST}>
            {member.former_commissions.map((item) => (
              <li key={item.id} className="px-4 py-3 text-sm">
                {commission(item.commission_id, item.name)}, {ROLE_LABELS[item.role]}
                <span className="block text-ui-text-muted">
                  du {formatMomentDay(item.joined_at)} au {formatMomentDay(item.left_at)}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {member.suspensions && <StatusSection member={member} suspensions={member.suspensions} />}
      {member.contact && <Contact contact={member.contact} />}
    </>
  );
}

/** Fiche d'un membre (EB-021). Les autres onglets arriveront avec leurs lots. */
export function MemberPage({ rights }: { rights: MyRights }) {
  const { memberId = "" } = useParams();
  const { data, isPending, isError, error, refetch } = useMember(memberId);
  if (isPending) return <LoadingState />;
  if (isError) {
    // Un identifiant mal formé donne `donnees_invalides`.
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState
        description={apiErrorMessage(error, "La fiche n'a pas pu être chargée.")}
        onRetry={() => void refetch()}
      />
    );
  }
  return (
    <section>
      <Link to="/membres" className={BACK_LINK}>
        Tous les membres
      </Link>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <Avatar member={data} />
        <h1 className="text-2xl font-semibold">{fullName(data)}</h1>
        <StatusBadge status={data.status} />
        {data.is_admin && <Badge tone="info">Administrateur</Badge>}
      </div>
      {rights.is_admin && (
        <p className="mb-4 text-sm">
          <Link to={`/roles/personnes/${data.id}`}>Changer ses rôles, voir son historique</Link>
        </p>
      )}
      <Tabs
        id="membre"
        label="Fiche du membre"
        tabs={[{ value: "profil", label: "Profil" }]}
        value="profil"
        onChange={() => undefined}
      />
      <TabPanel id="membre" value="profil">
        <ProfileTab member={data} rights={rights} />
      </TabPanel>
    </section>
  );
}
