import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { canRead, canWrite } from "@/app/navigation";
import { GuestPage } from "@/app/pages/integration/GuestPage";
import { AcceptedTable, GuestTable } from "@/app/pages/integration/GuestTables";
import { NewMembersTable } from "@/app/pages/integration/NewMembersTable";
import { RequestsPage } from "@/app/pages/integration/RequestsPage";
import { WaitingPage } from "@/app/pages/integration/WaitingPage";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { SectionLinks } from "@/app/shell/SectionLinks";
import type { MyRights } from "@/modules/socle/api";

const REQUESTS = { path: "/integration/demandes", label: "Demandes" };
const NEW_MEMBERS = { path: "/integration/nouveaux-membres", label: "Nouveaux membres" };
const GUESTS = [
  { path: "/integration", label: "En attente" },
  { path: "/integration/a-valider", label: "À valider" },
  { path: "/integration/valides", label: "Validés" },
  { path: "/integration/refuses", label: "Refusés" },
];

function Overview({ sections, children }: { sections: typeof GUESTS; children: ReactNode }) {
  return (
    <>
      <h1 className="mb-3 text-2xl font-semibold">Intégration</h1>
      <SectionLinks label="Rubriques de l'Intégration" sections={sections} />
      {children}
    </>
  );
}

function guestRoutes(rights: MyRights, canOpenMembers: boolean, overview: (page: ReactNode) => ReactNode) {
  return (
    <>
      <Route index element={overview(<WaitingPage canInvite={canWrite(rights, "integration", "invitations")} />)} />
      <Route path="a-valider" element={overview(<GuestTable state="to_decide" title="Invités à valider" />)} />
      <Route path="valides" element={overview(<AcceptedTable canOpenMembers={canOpenMembers} />)} />
      <Route path="refuses" element={overview(<GuestTable state="refused" title="Invités refusés" />)} />
      <Route path=":guestId" element={<GuestPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </>
  );
}

/** Sans le droit sur les invités : la première rubrique permise, et aucune fiche. */
function otherRoutes(firstPath: string) {
  return (
    <>
      <Route index element={<Navigate to={firstPath} replace />} />
      <Route path="*" element={<ForbiddenPage />} />
    </>
  );
}

/** Écran Intégration (EB-035, EB-037, EB-038, EB-042, EB-112). Le front masque ; l'API revérifie chaque droit. */
export function IntegrationPage({ rights }: { rights: MyRights }) {
  const guests = canRead(rights, "integration", ["invitations"]);
  const requests = canRead(rights, "integration", ["demandes"]);
  const newMembers = canRead(rights, "integration", ["nouveaux_membres"]);
  const canOpenMembers = canRead(rights, "secretariat", ["membres"]);
  const sections = [...(guests ? GUESTS : []), ...(requests ? [REQUESTS] : []), ...(newMembers ? [NEW_MEMBERS] : [])];
  const [first] = sections;
  if (!first) return <ForbiddenPage />;
  const overview = (page: ReactNode) => <Overview sections={sections}>{page}</Overview>;
  return (
    <Routes>
      {requests && (
        <Route
          path="demandes"
          element={overview(<RequestsPage canAnswer={canWrite(rights, "integration", "demandes")} />)}
        />
      )}
      {newMembers && (
        <Route path="nouveaux-membres" element={overview(<NewMembersTable canOpenMembers={canOpenMembers} />)} />
      )}
      {guests ? guestRoutes(rights, canOpenMembers, overview) : otherRoutes(first.path)}
    </Routes>
  );
}
