import { useState } from "react";
import { Link, Route, Routes, useNavigate, useSearchParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { fullName, refusalLabel } from "@/app/pages/roles/labels";
import { PersonDetailPage } from "@/app/pages/roles/PersonDetailPage";
import { PersonPicker } from "@/app/pages/roles/PersonPicker";
import { RoleDetailPage } from "@/app/pages/roles/RoleDetailPage";
import { RoleFormModal } from "@/app/pages/roles/RoleFormModal";
import { Badge, Banner, Button, type DataColumn, DataView, TabPanel, Tabs } from "@/components/common";
import { apiErrorMessage } from "@/modules/socle/api";
import { type People, type PersonSummary, type RoleSummary, usePeople, useRoles } from "@/modules/socle/roles";

const TITLE_LINK = "inline-flex min-h-target items-center font-semibold";

const ROLE_COLUMNS: DataColumn<RoleSummary>[] = [
  {
    key: "name",
    header: "Rôle",
    cardTitle: true,
    sortValue: (role) => role.name,
    render: (role) => (
      <Link to={`/roles/${role.id}`} className={TITLE_LINK}>
        {role.name}
      </Link>
    ),
  },
  { key: "description", header: "Description", hideOnCard: true, render: (role) => role.description ?? "" },
  {
    key: "holders",
    header: "Personnes",
    sortValue: (role) => role.holder_count,
    render: (role) => role.holder_count,
  },
  {
    key: "state",
    header: "État",
    filter: {
      allLabel: "Tous",
      options: [
        { value: "actif", label: "Actifs" },
        { value: "archive", label: "Archivés" },
      ],
      value: (role) => (role.archived_at ? "archive" : "actif"),
    },
    render: (role) => (role.archived_at ? <Badge tone="warning">Archivé</Badge> : <Badge tone="success">Actif</Badge>),
  },
];

const PERSON_COLUMNS: DataColumn<PersonSummary>[] = [
  {
    key: "name",
    header: "Personne",
    cardTitle: true,
    sortValue: (person) => `${person.last_name} ${person.first_name}`,
    render: (person) => (
      <Link to={`/roles/personnes/${person.user_id}`} className={TITLE_LINK}>
        {fullName(person)}
      </Link>
    ),
  },
  {
    key: "email",
    header: "Adresse",
    render: (person) => <span className="break-all">{person.workspace_email ?? "Aucune"}</span>,
  },
  { key: "roles", header: "Rôles", render: (person) => person.roles.join(", ") || "Aucun" },
  { key: "one_off", header: "Droits ponctuels", render: (person) => person.one_off_count },
  {
    key: "access",
    header: "Accès",
    filter: {
      allLabel: "Tous",
      options: [
        { value: "oui", label: "Avec accès" },
        { value: "non", label: "Sans accès" },
      ],
      value: (person) => (person.has_access ? "oui" : "non"),
    },
    render: (person) =>
      person.has_access ? (
        <Badge tone="success">Oui</Badge>
      ) : (
        <span className="text-ui-text-muted">{refusalLabel(person.refusal)}</span>
      ),
  },
];

function LeaderMismatches({ mismatches }: { mismatches: People["mismatches"] }) {
  if (mismatches.length === 0) return null;
  return (
    <Banner tone="warning" title="Responsables de commission à vérifier" className="mb-4">
      <ul className="list-disc space-y-1 pl-5">
        {mismatches.map((item) => (
          <li key={`${item.problem}-${item.commission_name}-${item.user_id}`}>
            <Link to={`/roles/personnes/${item.user_id}`}>{fullName(item)}</Link>
            {item.problem === "leader_sans_attribution"
              ? ` est responsable de ${item.commission_name}, sans le rôle.`
              : ` a le rôle pour ${item.commission_name}, sans en être responsable.`}
          </li>
        ))}
      </ul>
    </Banner>
  );
}

function RolesTab() {
  const navigate = useNavigate();
  const { data, isPending, isError, error, refetch } = useRoles();
  const [creating, setCreating] = useState(false);
  return (
    <>
      <div className="my-4">
        <Button onClick={() => setCreating(true)}>Nouveau rôle</Button>
      </div>
      <DataView
        id="roles"
        caption="Rôles"
        rows={data ?? []}
        columns={ROLE_COLUMNS}
        getRowId={(role) => role.id}
        searchText={(role) => `${role.name} ${role.description ?? ""}`}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les rôles n'ont pas pu être chargés.") : undefined}
        onRetry={() => void refetch()}
      />
      {creating && (
        <RoleFormModal onClose={() => setCreating(false)} onDone={(id) => id !== null && navigate(`/roles/${id}`)} />
      )}
    </>
  );
}

function PeopleTab() {
  const navigate = useNavigate();
  const { data, isPending, isError, error, refetch } = usePeople();
  const [picking, setPicking] = useState(false);
  return (
    <>
      <div className="my-4">
        <Button onClick={() => setPicking(true)}>Donner un accès</Button>
      </div>
      {data && <LeaderMismatches mismatches={data.mismatches} />}
      <DataView
        id="personnes"
        caption="Personnes"
        rows={data?.items ?? []}
        columns={PERSON_COLUMNS}
        getRowId={(person) => person.user_id}
        searchText={(person) => `${fullName(person)} ${person.workspace_email ?? ""} ${person.roles.join(" ")}`}
        loading={isPending}
        error={isError ? apiErrorMessage(error, "Les personnes n'ont pas pu être chargées.") : undefined}
        onRetry={() => void refetch()}
        empty={{ title: "Personne n'a encore d'accès" }}
      />
      {picking && (
        <PersonPicker
          title="Donner un accès"
          onPick={(userId) => navigate(`/roles/personnes/${userId}`)}
          onClose={() => setPicking(false)}
        />
      )}
    </>
  );
}

function RolesHome() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("onglet") === "personnes" ? "personnes" : "roles";
  return (
    <section>
      <h1 className="mb-3 text-2xl font-semibold">Rôles et droits</h1>
      <Tabs
        id="roles-et-droits"
        label="Rôles et droits"
        tabs={[
          { value: "roles", label: "Rôles" },
          { value: "personnes", label: "Personnes" },
        ]}
        value={tab}
        onChange={(value) => setParams(value === "personnes" ? { onglet: value } : {}, { replace: true })}
      />
      <TabPanel id="roles-et-droits" value={tab}>
        {tab === "roles" ? <RolesTab /> : <PeopleTab />}
      </TabPanel>
    </section>
  );
}

/** Écran Rôles (EB-009), réservé à l'admin. Chaque route de l'API le revérifie. */
export function RolesPage({ myUserId }: { myUserId: string }) {
  return (
    <Routes>
      <Route index element={<RolesHome />} />
      <Route path="personnes/:userId" element={<PersonDetailPage myUserId={myUserId} />} />
      <Route path=":roleId" element={<RoleDetailPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
