import { Link } from "react-router-dom";

import { formatDay, fullName } from "@/app/pages/roles/labels";
import { Badge, type DataColumn, DataView } from "@/components/common";
import { type NewMember, useNewMembers } from "@/modules/integration/newMembers";
import { apiErrorMessage } from "@/modules/socle/api";

const MISSING: Record<NewMember["missing_fields"][number], string> = {
  telephone: "téléphone",
  date_naissance: "date de naissance",
  contact_urgence: "contact d'urgence",
  photo: "photo",
  bio: "bio",
};

function StepBadge({ done }: { done: boolean }) {
  return done ? <Badge tone="success">Fait</Badge> : <Badge tone="neutral">À faire</Badge>;
}

const step = (key: "first_login" | "first_session" | "commission", header: string): DataColumn<NewMember> => ({
  key,
  header,
  sortValue: (member) => Number(member[key]),
  render: (member) => <StepBadge done={member[key]} />,
});

const columnsOf = (linked: boolean): DataColumn<NewMember>[] => [
  {
    key: "name",
    header: "Membre",
    cardTitle: true,
    sortValue: (member) => `${member.last_name} ${member.first_name}`,
    render: (member) =>
      linked ? (
        <Link to={`/membres/${member.id}`} className="inline-flex min-h-target items-center font-semibold">
          {fullName(member)}
        </Link>
      ) : (
        <span className="font-semibold">{fullName(member)}</span>
      ),
  },
  {
    key: "since",
    header: "Membre depuis",
    sortValue: ({ member_since }) => member_since,
    render: ({ member_since }) => formatDay(member_since),
  },
  step("first_login", "Première connexion"),
  {
    key: "profile",
    header: "Profil rempli",
    sortValue: ({ missing_fields }) => -missing_fields.length,
    render: ({ profile, missing_fields }) => (
      <span className="inline-flex flex-wrap items-center gap-2">
        <StepBadge done={profile} />
        {!profile && <span>Manque : {missing_fields.map((field) => MISSING[field]).join(", ")}</span>}
      </span>
    ),
  },
  step("first_session", "Première séance"),
  step("commission", "Commission rejointe"),
  {
    key: "progress",
    header: "Dernier progrès",
    sortValue: ({ last_progress_on }) => last_progress_on,
    render: ({ last_progress_on, is_stalled }) => (
      <span className="inline-flex flex-wrap items-center gap-2">
        {formatDay(last_progress_on)}
        {is_stalled && <Badge tone="warning">Sans progrès</Badge>}
      </span>
    ),
  },
];

/** Nouveaux membres et leurs étapes d'arrivée (EB-042), en lecture. */
export function NewMembersTable({ canOpenMembers }: { canOpenMembers: boolean }) {
  const { data, isPending, isError, error, refetch } = useNewMembers();
  return (
    <>
      {data && (
        <p className="mb-3">
          Membres entrés depuis moins de {data.months} mois. Les étapes se cochent toutes seules. « Sans progrès » :
          aucune étape de plus depuis {data.alert_days} jours.
        </p>
      )}
      <DataView
        id="nouveaux-membres"
        caption="Nouveaux membres"
        rows={data?.items ?? []}
        columns={columnsOf(canOpenMembers)}
        getRowId={(member) => member.id}
        searchText={fullName}
        initialSort={{ key: "since", direction: "desc" }}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les nouveaux membres n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Aucun nouveau membre" }}
      />
    </>
  );
}
