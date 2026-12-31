import { Banner, Button } from "@/components/common";
import { useOnline, useUpdateReady } from "@/pwa/serviceWorker";

/** Nouvelle version (EB-016) : la page ne se recharge jamais seule, une saisie en cours serait perdue. */
export function UpdateNotice() {
  if (!useUpdateReady()) return null;
  return (
    <Banner
      tone="info"
      className="m-4"
      title="Nouvelle version disponible"
      action={
        <Button size="sm" onClick={() => window.location.reload()}>
          Recharger
        </Button>
      }
    >
      Enregistre ta saisie en cours avant de recharger.
    </Banner>
  );
}

export function OfflineNotice() {
  if (useOnline()) return null;
  return (
    <Banner tone="warning" className="mb-4" title="Tu es hors ligne">
      Ce qui est affiché peut dater, et rien ne s'enregistre avant le retour de la connexion.
    </Banner>
  );
}
