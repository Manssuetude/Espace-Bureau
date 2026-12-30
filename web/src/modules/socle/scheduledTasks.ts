import { useMutation } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Lancement manuel des tâches planifiées (EB-019) : admin seulement, 404 hors dev. */
export interface TaskOutcome {
  name: string;
  status: "succeeded" | "failed" | "skipped";
  result: Record<string, number> | null;
  error_type: string | null;
}

interface ScheduledRun {
  run_id: string;
  trigger: "cron" | "manuel";
  run_day: string;
  tasks: TaskOutcome[];
}

/** `durationMs` : temps mesuré par le navigateur, du clic à la réponse. */
export interface TimedRun extends ScheduledRun {
  durationMs: number;
}

async function runScheduledTasks(): Promise<TimedRun> {
  const start = performance.now();
  const response = await apiClient.post<ScheduledRun>("/api/v1/cron/run");
  return { ...response.data, durationMs: performance.now() - start };
}

export function useRunScheduledTasks() {
  return useMutation({ mutationFn: runScheduledTasks });
}
