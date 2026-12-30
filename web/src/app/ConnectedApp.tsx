import { Route, Routes } from "react-router-dom";

import { canOpen, NAVIGATION } from "@/app/navigation";
import { ComingSoonPage } from "@/app/pages/ComingSoonPage";
import { HomePage } from "@/app/pages/HomePage";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { PlusPage } from "@/app/pages/PlusPage";
import { AppLayout } from "@/app/shell/AppLayout";
import type { MyRights } from "@/modules/socle/api";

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
            element={canOpen(rights, entry) ? <ComingSoonPage entry={entry} /> : <ForbiddenPage />}
          />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </AppLayout>
  );
}
