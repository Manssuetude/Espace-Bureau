import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { canRead, canWrite } from "@/app/navigation";
import { GuestPage } from "@/app/pages/integration/GuestPage";
import { AcceptedTable, GuestTable } from "@/app/pages/integration/GuestTables";
import { RequestsPage } from "@/app/pages/integration/RequestsPage";
import { WaitingPage } from "@/app/pages/integration/WaitingPage";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { SectionLinks } from "@/app/shell/SectionLinks";
import type { MyRights } from "@/modules/socle/api";

const REQUESTS = { path: "/integration/demandes", label: "Demandes" };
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

/** Écran Intégration (EB-035, EB-037, EB-038, EB-112). Le front masque ; l'API revérifie chaque droit. */
export function IntegrationPage({ rights }: { rights: MyRights }) {
  const guests = canRead(rights, "integration", ["invitations"]);
  const requests = canRead(rights, "integration", ["demandes"]);
  const overview = (page: ReactNode) => (
    <Overview sections={[...(guests ? GUESTS : []), ...(requests ? [REQUESTS] : [])]}>{page}</Overview>
  );
  const requestsRoute = (
    <Route
      path="demandes"
      element={overview(<RequestsPage canAnswer={canWrite(rights, "integration", "demandes")} />)}
    />
  );
  if (!guests) {
    if (!requests) return <ForbiddenPage />;
    return (
      <Routes>
        <Route index element={<Navigate to={REQUESTS.path} replace />} />
        {requestsRoute}
        <Route path="*" element={<ForbiddenPage />} />
      </Routes>
    );
  }
  return (
    <Routes>
      {requests && requestsRoute}
      <Route index element={overview(<WaitingPage canInvite={canWrite(rights, "integration", "invitations")} />)} />
      <Route path="a-valider" element={overview(<GuestTable state="to_decide" title="Invités à valider" />)} />
      <Route
        path="valides"
        element={overview(<AcceptedTable canOpenMembers={canRead(rights, "secretariat", ["membres"])} />)}
      />
      <Route path="refuses" element={overview(<GuestTable state="refused" title="Invités refusés" />)} />
      <Route path=":guestId" element={<GuestPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
