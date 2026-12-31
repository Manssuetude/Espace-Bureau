import { Icon } from "@/app/shell/Icon";
import { Badge, Banner, Button, EmptyState, LoadingState, type Tone } from "@/components/common";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";
import { type PushReport, useSendTestPush } from "@/modules/socle/appareils";
import { MAIL_RESULTS, useSendTestMail } from "@/modules/socle/mails";
import { type TaskOutcome, type TimedRun, useRunScheduledTasks } from "@/modules/socle/scheduledTasks";

const STATUS: Record<TaskOutcome["status"], { label: string; tone: Tone }> = {
  succeeded: { label: "Réussie", tone: "success" },
  failed: { label: "En erreur", tone: "danger" },
  skipped: { label: "Sautée", tone: "neutral" },
};

const ERRORS: Record<string, string> = {
  non_connecte: "Ta session est terminée. Reconnecte-toi.",
  droit_insuffisant: "Seul un admin peut lancer les tâches.",
  introuvable: "Le lancement manuel n'existe qu'en dev : l'API n'est pas réglée sur development.",
};
const DEFAULT_ERROR = "L'appel n'a pas abouti. Des tâches ont pu démarrer : vérifie les journaux de l'API.";

const SECONDS = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function detail(task: TaskOutcome): string {
  if (task.status === "failed") {
    return task.error_type ?? "Erreur inconnue";
  }
  return Object.entries(task.result ?? {})
    .map(([name, count]) => `${name} : ${count}`)
    .join(", ");
}

function RunResult({ run }: { run: TimedRun }) {
  if (run.tasks.length === 0) {
    return <EmptyState title="Aucune tâche planifiée" description="Le registre des tâches est vide." />;
  }
  const count = (status: TaskOutcome["status"]) => run.tasks.filter((task) => task.status === status).length;
  const failed = count("failed");
  const skipped = count("skipped");
  return (
    <>
      <Banner
        tone={failed > 0 ? "danger" : "success"}
        title={failed > 0 ? "Passage terminé avec des erreurs" : "Passage terminé"}
      >
        Lancées : {run.tasks.length - skipped}. Réussies : {count("succeeded")}. En erreur : {failed}.
        {skipped > 0 && ` Sautées : ${skipped}.`} Durée : {SECONDS.format(run.durationMs / 1000)} s.
      </Banner>
      <ul
        aria-label="Détail des tâches"
        className="mt-4 divide-y divide-ui-border rounded-ui border border-ui-border text-sm"
      >
        {run.tasks.map((task) => (
          <li key={task.name} className="flex items-center gap-3 px-4 py-3">
            <span className="min-w-0 flex-1">
              <span className="block break-words font-semibold">{task.name}</span>
              <span className="block break-words text-ui-text-muted">{detail(task)}</span>
            </span>
            <Badge tone={STATUS[task.status].tone}>{STATUS[task.status].label}</Badge>
          </li>
        ))}
      </ul>
    </>
  );
}

function PushResult({ report }: { report: PushReport }) {
  const total = report.sent + report.failed + report.removed;
  if (total === 0) {
    return (
      <Banner tone="warning" title="Aucun appareil">
        Active d'abord les notifications dans la cloche, sur l'appareil à tester.
      </Banner>
    );
  }
  return (
    <Banner
      tone={report.sent > 0 ? "success" : "danger"}
      title={report.sent > 0 ? "Envoi réussi" : "Aucun envoi réussi"}
    >
      Appareils prévenus : {report.sent}. En échec : {report.failed}. Expirés et retirés : {report.removed}.
    </Banner>
  );
}

function PushTest() {
  const test = useSendTestPush();
  return (
    <>
      <h2 className="mt-10 text-lg font-semibold">Notifications</h2>
      <p className="mb-4 mt-1 text-sm text-ui-text-muted">
        Envoie une notification de test à tous tes appareils où tu les as activées, et à personne d'autre.
      </p>
      <Button loading={test.isPending} leftIcon={<Icon name="bell" />} onClick={() => test.mutate()}>
        M'envoyer une notification
      </Button>
      <div className="mt-6">
        {test.isError && (
          <Banner tone="danger" title="La notification n'est pas partie">
            {apiErrorMessage(test.error, "L'API n'a pas répondu. Réessaie.")}
          </Banner>
        )}
        {test.isSuccess && <PushResult report={test.data} />}
      </div>
    </>
  );
}

function MailTest() {
  const test = useSendTestMail();
  return (
    <>
      <h2 className="mt-10 text-lg font-semibold">Mails</h2>
      <p className="mb-4 mt-1 text-sm text-ui-text-muted">
        Envoie un mail de test à ton adresse, avec le modèle de l'association, et à personne d'autre.
      </p>
      <Button loading={test.isPending} onClick={() => test.mutate()}>
        M'envoyer un mail
      </Button>
      <div className="mt-6">
        {test.isError && (
          <Banner tone="danger" title="Le mail n'est pas parti">
            {apiErrorMessage(test.error, "L'API n'a pas répondu. Réessaie.")}
          </Banner>
        )}
        {test.isSuccess && (
          <Banner tone={MAIL_RESULTS[test.data].tone} title={MAIL_RESULTS[test.data].title}>
            {MAIL_RESULTS[test.data].detail}
          </Banner>
        )}
      </div>
    </>
  );
}

/** Outils de dev (EB-019, EB-016, EB-018) : admin seulement, jamais dans le build de production (src/app/devPages.ts). */
export default function DevToolsPage() {
  const run = useRunScheduledTasks();
  return (
    <section className="max-w-2xl">
      <h1 className="text-2xl font-semibold">Outils de dev</h1>
      <h2 className="mt-6 text-lg font-semibold">Tâches planifiées</h2>
      <p className="mb-4 mt-1 text-sm text-ui-text-muted">
        En production, elles se lancent seules chaque matin. Ici, ce bouton les lance toutes, sur la base de dev, autant
        de fois que nécessaire.
      </p>
      <Button loading={run.isPending} leftIcon={<Icon name="play" />} onClick={() => run.mutate()}>
        Lancer les tâches du jour
      </Button>
      <div className="mt-6">
        {run.isPending && <LoadingState label="Tâches en cours…" />}
        {run.isError && (
          <Banner tone="danger" title="Les tâches n'ont pas pu être lancées">
            {ERRORS[apiErrorCode(run.error) ?? ""] ?? DEFAULT_ERROR}
          </Banner>
        )}
        {run.isSuccess && <RunResult run={run.data} />}
      </div>
      <PushTest />
      <MailTest />
    </section>
  );
}
