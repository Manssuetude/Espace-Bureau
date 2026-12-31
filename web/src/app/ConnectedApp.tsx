import { lazy, type ReactNode, Suspense } from "react";
import { Route, Routes } from "react-router-dom";

import { SHOW_DEV_PAGES } from "@/app/devPages";
import { canOpen, NAVIGATION, type NavigationEntry } from "@/app/navigation";
import { ComingSoonPage } from "@/app/pages/ComingSoonPage";
import { CommissionsPage } from "@/app/pages/commissions/CommissionsPage";
import { HomePage } from "@/app/pages/HomePage";
import { JournalPage } from "@/app/pages/journal/JournalPage";
import { MembersPage } from "@/app/pages/membres/MembersPage";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { ParametresPage } from "@/app/pages/parametres/ParametresPage";
import { PlusPage } from "@/app/pages/PlusPage";
import { RolesPage } from "@/app/pages/roles/RolesPage";
import { usePwa } from "@/app/usePwa";
import { IntegrationPage } from "@/app/pages/integration/IntegrationPage";
import { SeancesPage } from "@/app/pages/seances/SeancesPage";
import { AppLayout } from "@/app/shell/AppLayout";
import { LoadingState } from "@/components/common";
import type { MyRights } from "@/modules/socle/api";

const DevToolsPage = SHOW_DEV_PAGES ? lazy(() => import("@/pages/dev/DevToolsPage")) : null;

function pageOf(entry: NavigationEntry, rights: MyRights): ReactNode {
  if (DevToolsPage && entry.id === "outils_dev") {
    return (
      <Suspense fallback={<LoadingState />}>
        <DevToolsPage />
      </Suspense>
    );
  }
  if (entry.id === "roles") {
    return <RolesPage myUserId={rights.user_id} />;
  }
  if (entry.id === "seances") {
    return <SeancesPage rights={rights} />;
  }
  if (entry.id === "commissions") {
    return <CommissionsPage rights={rights} />;
  }
  if (entry.id === "membres") {
    return <MembersPage rights={rights} />;
  }
  if (entry.id === "integration") {
    return <IntegrationPage rights={rights} />;
  }
  if (entry.id === "journal") {
    return <JournalPage />;
  }
  if (entry.id === "parametres") {
    return <ParametresPage rights={rights} />;
  }
  return <ComingSoonPage entry={entry} />;
}

/** Écrans connectés. Chaque page de module est refusée sans le droit de son entrée. */
export function ConnectedApp({ rights }: { rights: MyRights }) {
  usePwa(rights.user_id);
  return (
    <AppLayout rights={rights}>
      <Routes>
        <Route path="/" element={<HomePage rights={rights} />} />
        <Route path="/plus" element={<PlusPage rights={rights} />} />
        {NAVIGATION.filter((entry) => entry.path !== "/").map((entry) => (
          <Route
            key={entry.id}
            path={`${entry.path}/*`}
            element={canOpen(rights, entry) ? pageOf(entry, rights) : <ForbiddenPage />}
          />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </AppLayout>
  );
}
