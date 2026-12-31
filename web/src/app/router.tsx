import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";

import { ConnectedApp } from "@/app/ConnectedApp";
import { SHOW_DEV_PAGES } from "@/app/devPages";
import { RequireSession } from "@/app/RequireSession";
import { RootLayout } from "@/app/RootLayout";
import { LoginPage } from "@/app/pages/LoginPage";
import { UpdateNotice } from "@/app/shell/AppNotices";

// Démonstration des composants communs (EB-013), sans connexion. Absente du build de production.
const ComposantsDemo = SHOW_DEV_PAGES ? lazy(() => import("@/pages/dev/ComposantsDemo")) : null;

export function Router() {
  return (
    <>
      <UpdateNotice />
      <Routes>
        {ComposantsDemo && (
          <Route
            path="/dev/composants"
            element={
              <Suspense fallback={null}>
                <ComposantsDemo />
              </Suspense>
            }
          />
        )}
        <Route
          path="/connexion"
          element={
            <RootLayout>
              <LoginPage />
            </RootLayout>
          }
        />
        <Route path="*" element={<RequireSession>{(rights) => <ConnectedApp rights={rights} />}</RequireSession>} />
      </Routes>
    </>
  );
}
