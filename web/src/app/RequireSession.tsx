import { isAxiosError } from "axios";
import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { ErrorState } from "@/components/common";
import { apiErrorCode, type MyRights } from "@/modules/socle/api";
import { useMyRights } from "@/modules/socle/hooks";

/**
 * Écrans réservés aux personnes connectées. Sans session (401) : écran de connexion. Accès retiré
 * (403 acces_refuse, rôle retiré ou compte suspendu) : écran de connexion avec le message.
 * Ce n'est qu'un confort d'affichage : chaque route de l'API revérifie l'accès et le droit.
 */
export function RequireSession({ children }: { children: (rights: MyRights) => ReactNode }) {
  const { data, isPending, isError, error, fetchStatus, refetch } = useMyRights();

  // Sans réseau, la requête attend le retour de la connexion, puis repart seule.
  if (data === undefined && (fetchStatus === "paused" || (isError && isAxiosError(error) && !error.response))) {
    return (
      <ErrorState
        title="Tu es hors ligne"
        description="L'Espace Bureau a besoin d'une connexion pour afficher tes données."
        onRetry={() => void refetch()}
      />
    );
  }
  if (isPending) {
    return <p className="page muted">Chargement…</p>;
  }
  if (isError) {
    const code = apiErrorCode(error);
    if (code === "non_connecte") {
      return <Navigate to="/connexion" replace />;
    }
    if (code === "acces_refuse" || code === "adresse_non_manssuetude") {
      return <Navigate to="/connexion?refus=acces" replace />;
    }
    // Coupure passagère pendant une revérification : l'écran reste affiché.
    if (data === undefined) {
      return <p className="page muted">API injoignable.</p>;
    }
  }
  return <>{children(data)}</>;
}
