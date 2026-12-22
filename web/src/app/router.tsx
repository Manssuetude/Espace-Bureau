import { Route, Routes } from "react-router-dom";

import { RootLayout } from "@/app/RootLayout";
import { HomePage } from "@/app/pages/HomePage";

export function Router() {
  return (
    <RootLayout>
      <Routes>
        <Route path="/" element={<HomePage />} />
      </Routes>
    </RootLayout>
  );
}
