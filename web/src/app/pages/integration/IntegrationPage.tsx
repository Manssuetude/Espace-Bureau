import type { ReactNode } from "react";
import { Route, Routes } from "react-router-dom";

import { canRead, canWrite } from "@/app/navigation";
import { GuestPage } from "@/app/pages/integration/GuestPage";
import { AcceptedTable, GuestTable } from "@/app/pages/integration/GuestTables";
import { WaitingPage } from "@/app/pages/integration/WaitingPage";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { SectionLinks } from "@/app/shell/SectionLinks";
import type { MyRights } from "@/modules/socle/api";

const SECTIONS = [
  { path: "/integration", label: "En attente" },
  { path: "/integration/a-valider", label: "À valider" },
  { path: "/integration/valides", label: "Validés" },
  { path: "/integration/refuses", label: "Refusés" },
];

function Overview({ children }: { children: ReactNode }) {
  return (
    <>
      <h1 className="mb-3 text-2xl font-semibold">Intégration</h1>
      <SectionLinks label="Rubriques de l'Intégration" sections={SECTIONS} />
      {children}
    </>
  );
}

/** Écran Intégration (EB-035, EB-037, EB-038). Le front masque ; l'API revérifie chaque droit. */
export function IntegrationPage({ rights }: { rights: MyRights }) {
  if (!canRead(rights, "integration", ["invitations"])) return <ForbiddenPage />;
  const overview = (page: ReactNode) => <Overview>{page}</Overview>;
  return (
    <Routes>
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
