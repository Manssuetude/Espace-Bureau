import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { Router } from "@/app/router";
import { startServiceWorker } from "@/pwa/serviceWorker";

// Icônes servies par l'EB lui-même (EB-014) : même version que l'EM, style « solid » seulement.
import "@fortawesome/fontawesome-free/css/fontawesome.min.css";
import "@fortawesome/fontawesome-free/css/solid.min.css";
import "@/styles/globals.css";

const queryClient = new QueryClient();

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("Élément #root introuvable");
}

// Absent en dev : /sw.js n'existe que dans un build (npm run build, puis npm run preview).
if (import.meta.env.PROD) {
  startServiceWorker();
}

createRoot(rootElement).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Router />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
