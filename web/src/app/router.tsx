import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";

import { RequireSession } from "@/app/RequireSession";
import { RootLayout } from "@/app/RootLayout";
import { HomePage } from "@/app/pages/HomePage";
import { LoginPage } from "@/app/pages/LoginPage";

// Démonstration des composants communs (EB-013) : en local, et en ligne si VITE_SHOW_DEV_PAGES=true
// (Preview seulement, jamais Production). Derrière une constante : absente du build de production.
const SHOW_DEV_PAGES = import.meta.env.DEV || import.meta.env.VITE_SHOW_DEV_PAGES === "true";
const ComposantsDemo = SHOW_DEV_PAGES ? lazy(() => import("@/pages/dev/ComposantsDemo")) : null;

export function Router() {
  return (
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
        path="*"
        element={
          <RootLayout>
            <Routes>
              <Route path="/connexion" element={<LoginPage />} />
              <Route
                path="*"
                element={
                  <RequireSession>
                    <Routes>
                      <Route path="/" element={<HomePage />} />
                    </Routes>
                  </RequireSession>
                }
              />
            </Routes>
          </RootLayout>
        }
      />
    </Routes>
  );
}
