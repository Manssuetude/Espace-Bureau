import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { Banner, Button, ErrorState, LoadingState } from "@/components/common";
import { type PresenceQr, type QrWindow, usePresenceQr } from "@/modules/seances/presence";
import { useSession } from "@/modules/seances/seances";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

const pad = (value: number) => String(value).padStart(2, "0");
const clock = (seconds: number) =>
  seconds >= 3600
    ? `${Math.floor(seconds / 3600)}:${pad(Math.floor((seconds % 3600) / 60))}:${pad(seconds % 60)}`
    : `${pad(Math.floor(seconds / 60))}:${pad(seconds % 60)}`;

/** Secondes écoulées depuis la dernière lecture : l'heure de l'ordinateur peut être fausse. */
function useElapsed(since: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return Math.max(0, Math.floor((now - since) / 1000));
}

function OpenQr({ qr, readAt, stale }: { qr: QrWindow; readAt: number; stale: boolean }) {
  const elapsed = useElapsed(readAt);
  const remaining = qr.remaining_seconds - elapsed;
  // Un code trop vieux serait refusé au scan : mieux vaut ne pas le montrer.
  const expired = remaining <= 0 || (stale && elapsed > qr.refresh_in_seconds);
  if (expired) {
    return (
      <Banner tone="warning" title="Code indisponible">
        {remaining <= 0 ? "Le temps est écoulé." : "La connexion est coupée. Le code revient dès qu'elle est rétablie."}
      </Banner>
    );
  }
  return (
    <>
      <QRCodeSVG value={qr.url} title="QR code de présence" marginSize={4} className="h-auto w-full max-w-[70vh]" />
      <p className="text-xl">Scanne ce code avec ton téléphone pour enregistrer ta présence.</p>
      <p className="text-2xl font-semibold" role="timer">
        Temps restant : {clock(remaining)}
      </p>
    </>
  );
}

function Controls({ sessionId, qr }: { sessionId: string; qr: PresenceQr }) {
  const [modal, setModal] = useState<"open" | "close" | null>(null);
  const path = `/seances/${sessionId}/qr`;
  const close = () => setModal(null);
  return (
    <div className="flex flex-wrap justify-center gap-3">
      <Button variant={qr.window ? "secondary" : "primary"} onClick={() => setModal("open")}>
        {qr.window ? "Nouveau code" : "Ouvrir le QR"}
      </Button>
      {qr.window && (
        <Button variant="danger" onClick={() => setModal("close")}>
          Fermer le QR
        </Button>
      )}
      {modal === "open" && (
        <ChangeModal
          title={qr.window ? "Nouveau code" : "Ouvrir le QR"}
          description={
            `Les personnes inscrites pourront scanner pendant ${qr.duration_minutes} minutes.` +
            (qr.window ? " Le code affiché ne marchera plus." : "")
          }
          submitLabel="Ouvrir"
          reasonField={false}
          change={() => ({ method: "post", path })}
          onClose={close}
        />
      )}
      {modal === "close" && (
        <ChangeModal
          title="Fermer le QR"
          description="Plus personne ne pourra scanner. Tu pourras le rouvrir, avec un nouveau code."
          submitLabel="Fermer le QR"
          danger
          reasonField={false}
          change={() => ({ method: "post", path: `${path}/fermeture` })}
          onClose={close}
        />
      )}
    </div>
  );
}

/** Écran à projeter pendant une séance (EB-028). Il couvre tout l'écran, menu compris. */
export function QrPage() {
  const { sessionId = "" } = useParams();
  const session = useSession(sessionId);
  const { data, isPending, isError, error, dataUpdatedAt, refetch } = usePresenceQr(sessionId);
  if (isPending) return <LoadingState />;
  if (!data) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState title={apiErrorMessage(error, "Le QR n'a pas pu être chargé.")} onRetry={() => void refetch()} />
    );
  }
  return (
    <section className="fixed inset-0 z-40 flex flex-col items-center gap-4 overflow-y-auto bg-ui-surface p-6 text-center">
      <Link to={`/seances/${sessionId}`} className="self-start text-sm">
        Quitter
      </Link>
      <h1 className="text-3xl font-semibold">{session.data?.title ?? "Présence"}</h1>
      {data.window ? (
        <OpenQr key={data.window.opened_at} qr={data.window} readAt={dataUpdatedAt} stale={isError} />
      ) : (
        <p className="text-xl">Le QR est fermé.</p>
      )}
      <Controls sessionId={sessionId} qr={data} />
    </section>
  );
}
