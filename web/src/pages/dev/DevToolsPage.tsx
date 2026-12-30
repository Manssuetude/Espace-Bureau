import { Icon } from "@/app/shell/Icon";
import { Badge, Banner, Button, EmptyState, LoadingState, type Tone } from "@/components/common";
import { apiErrorCode } from "@/modules/socle/api";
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

/** Outils de dev (EB-019) : admin seulement, jamais dans le build de production (src/app/devPages.ts). */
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
    </section>
  );
}
