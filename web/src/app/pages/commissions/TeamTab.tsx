import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { canRead } from "@/app/navigation";
import type { LeaderChange } from "@/app/pages/commissions/LeaderModal";
import { formatMoment, fullName } from "@/app/pages/roles/labels";
import { Badge, Banner, Button } from "@/components/common";
import {
  type CommissionDetail,
  type CommissionLeader,
  type CommissionPerson,
  MAX_LEADERS,
  type TeamMember,
  type TeamRole,
} from "@/modules/seances/commissions";
import type { MyRights } from "@/modules/socle/api";

const ROLE_LABELS: Record<TeamRole, string> = {
  leader: "Responsable",
  vice: "Vice-responsable",
  member: "Membre",
};
const LIST = "divide-y divide-ui-border rounded-ui border border-ui-border";
const LINE = "flex min-h-target flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm";
const HEADING = "text-lg font-semibold";
const EMPTY = "text-sm text-ui-text-muted";

/** Fenêtre à ouvrir depuis l'équipe. */
export type TeamChange = "member" | "vice" | LeaderChange | TeamMember;

interface TeamProps {
  commission: CommissionDetail;
  open: (change: TeamChange) => void;
  rights: MyRights;
}

function Heading({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-2 mt-6 flex flex-wrap items-center justify-between gap-3">
      <h2 className={HEADING}>{title}</h2>
      {children}
    </div>
  );
}

function PersonName({ person, rights }: { person: CommissionPerson; rights: MyRights }) {
  const name = fullName(person);
  return (
    <span className="font-semibold">
      {canRead(rights, "secretariat", ["membres"]) ? <Link to={`/membres/${person.user_id}`}>{name}</Link> : name}
    </span>
  );
}

function LeaderAccess({ leader, isAdmin }: { leader: CommissionLeader; isAdmin: boolean }) {
  if (!leader.has_role) return <Badge tone="warning">Accès EB à ouvrir</Badge>;
  if (leader.has_access) return null;
  return (
    <>
      <Badge tone="warning">Sans accès à l'EB</Badge>
      <span className="text-ui-text-muted">Un admin doit vérifier son adresse @manssuetude.com.</span>
      {isAdmin && <Link to={`/roles/personnes/${leader.user_id}`}>Voir ses accès</Link>}
    </>
  );
}

function LeaderButtons({
  leader,
  alone,
  open,
}: { leader: CommissionLeader; alone: boolean } & Pick<TeamProps, "open">) {
  const name = fullName(leader);
  return (
    <span className="ml-auto flex flex-wrap gap-2">
      {!leader.has_role && (
        <Button
          variant="secondary"
          aria-label={`Confirmer ${name}`}
          onClick={() => open({ action: "confirm", leader })}
        >
          Confirmer
        </Button>
      )}
      <Button variant="ghost" aria-label={`Remplacer ${name}`} onClick={() => open({ action: "replace", leader })}>
        Remplacer
      </Button>
      {/* Le dernier responsable se remplace, il ne se retire pas. */}
      {!alone && (
        <Button
          variant="ghost"
          aria-label={`Retirer ${name} des responsables`}
          onClick={() => open({ action: "remove", leader })}
        >
          Retirer
        </Button>
      )}
    </span>
  );
}

function LeadersBlock({ commission, open, rights }: TeamProps) {
  const { leaders, permissions, is_archived: archived } = commission;
  const editable = permissions.edit && !archived;
  return (
    <>
      <Heading title={`Responsables (${leaders.length} sur ${MAX_LEADERS})`}>
        {editable && leaders.length < MAX_LEADERS && (
          <Button variant="secondary" onClick={() => open({ action: "add" })}>
            Ajouter un responsable
          </Button>
        )}
      </Heading>
      {leaders.length === 0 &&
        (archived ? (
          <p className={EMPTY}>Aucun.</p>
        ) : (
          <Banner tone="warning">Cette commission n'a pas de responsable.</Banner>
        ))}
      {leaders.length > 0 && (
        <ul aria-label="Responsables" className={LIST}>
          {leaders.map((leader) => (
            <li key={leader.user_id} className={LINE}>
              <PersonName person={leader} rights={rights} />
              {!archived && <LeaderAccess leader={leader} isAdmin={rights.is_admin} />}
              {editable && <LeaderButtons leader={leader} alone={leaders.length === 1} open={open} />}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function ViceBlock({ commission, open, rights }: TeamProps) {
  const { vice, permissions, is_archived: archived } = commission;
  return (
    <>
      <Heading title="Vice-responsable">
        {permissions.manage_team && !archived && (
          <Button variant="secondary" onClick={() => open("vice")}>
            {vice ? "Changer le vice-responsable" : "Nommer un vice-responsable"}
          </Button>
        )}
      </Heading>
      {vice ? (
        <div className={`${LINE} rounded-ui border border-ui-border`}>
          <PersonName person={vice} rights={rights} />
          <span className="text-ui-text-muted">Gère depuis l'Espace Membre, sans accès à l'Espace Bureau.</span>
        </div>
      ) : (
        <p className={EMPTY}>Aucun. Facultatif.</p>
      )}
    </>
  );
}

function MembersBlock({ commission, open, rights }: TeamProps) {
  const { permissions, is_archived: archived } = commission;
  const members = commission.team.filter((member) => member.role === "member");
  const editable = permissions.manage_team && !archived;
  return (
    <>
      <Heading title={`Membres (${members.length})`}>
        {editable && (
          <Button variant="secondary" onClick={() => open("member")}>
            Ajouter un membre
          </Button>
        )}
      </Heading>
      {members.length === 0 ? (
        <p className={EMPTY}>Aucun autre membre.</p>
      ) : (
        <ul aria-label="Membres" className={LIST}>
          {members.map((member) => (
            <li key={member.id} className={LINE}>
              <PersonName person={member} rights={rights} />
              <span className="text-ui-text-muted">depuis le {formatMoment(member.joined_at)}</span>
              {editable && (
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
    </>
  );
}

function FormerMembers({ members }: { members: TeamMember[] }) {
  if (members.length === 0) return <p className={EMPTY}>Aucun départ ni changement de rôle.</p>;
  return (
    <ul aria-label="Historique" className={LIST}>
      {members.map((member) => (
        <li key={member.id} className="px-4 py-2 text-sm">
          <span className="font-semibold">{fullName(member)}</span>, {ROLE_LABELS[member.role].toLowerCase()}
          <span className="block text-ui-text-muted">
            du {formatMoment(member.joined_at)} au {member.left_at && formatMoment(member.left_at)}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Équipe (EB-116) : un ou deux responsables, un vice facultatif, puis les membres. */
export function TeamTab(props: TeamProps) {
  return (
    <>
      <LeadersBlock {...props} />
      <ViceBlock {...props} />
      <MembersBlock {...props} />
      <Heading title="Historique" />
      <FormerMembers members={props.commission.former_members} />
    </>
  );
}
