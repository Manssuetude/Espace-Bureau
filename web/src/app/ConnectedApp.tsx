import { lazy, type ReactNode, Suspense } from "react";
import { Route, Routes } from "react-router-dom";

import { SHOW_DEV_PAGES } from "@/app/devPages";
import { canOpen, NAVIGATION, type NavigationEntry } from "@/app/navigation";
import { ComingSoonPage } from "@/app/pages/ComingSoonPage";
import { HomePage } from "@/app/pages/HomePage";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { PlusPage } from "@/app/pages/PlusPage";
import { AppLayout } from "@/app/shell/AppLayout";
import { LoadingState } from "@/components/common";
import type { MyRights } from "@/modules/socle/api";

const DevToolsPage = SHOW_DEV_PAGES ? lazy(() => import("@/pages/dev/DevToolsPage")) : null;

function pageOf(entry: NavigationEntry): ReactNode {
  if (DevToolsPage && entry.id === "outils_dev") {
    return (
      <Suspense fallback={<LoadingState />}>
        <DevToolsPage />
      </Suspense>
    );
  }
  return <ComingSoonPage entry={entry} />;
}

/** Écrans connectés. Chaque page de module est refusée sans le droit de son entrée. */
export function ConnectedApp({ rights }: { rights: MyRights }) {
  return (
    <AppLayout rights={rights}>
      <Routes>
        <Route path="/" element={<HomePage rights={rights} />} />
        <Route path="/plus" element={<PlusPage rights={rights} />} />
        {NAVIGATION.filter((entry) => entry.path !== "/").map((entry) => (
          <Route
            key={entry.id}
            path={`${entry.path}/*`}
            element={canOpen(rights, entry) ? pageOf(entry) : <ForbiddenPage />}
          />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </AppLayout>
  );
}
