import { useEffect } from "react";
import { useNavigate } from "react-router-dom";

import { syncPush } from "@/pwa/push";

/** Personne connectée (EB-016) : abonnement remis à jour, et écran demandé par une notification touchée. */
export function usePwa(userId: string): void {
  const navigate = useNavigate();

  useEffect(() => {
    // Un échec (hors ligne, API sans clé) ne gêne pas l'app : nouvel essai à la prochaine ouverture.
    syncPush(userId).catch(() => undefined);
  }, [userId]);

  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    const container = navigator.serviceWorker;
    const onMessage = ({ data }: MessageEvent<{ type?: string; url?: string } | null>) => {
      if (data?.type === "ouvrir" && data.url?.startsWith("/")) navigate(data.url);
    };
    container.addEventListener("message", onMessage);
    return () => container.removeEventListener("message", onMessage);
  }, [navigate]);
}
