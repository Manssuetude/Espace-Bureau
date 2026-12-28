import { Route, Routes } from "react-router-dom";

import { RequireSession } from "@/app/RequireSession";
import { RootLayout } from "@/app/RootLayout";
import { HomePage } from "@/app/pages/HomePage";
import { LoginPage } from "@/app/pages/LoginPage";

export function Router() {
  return (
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
  );
}
