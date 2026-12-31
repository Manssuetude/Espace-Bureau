"""Accès au suivi des tâches planifiées."""

import json
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

TASK_REASON = "Tâche planifiée"


def set_task_session(conn: Connection, requested_by: UUID | None) -> None:
    """Réglages lus par le trigger d'audit : app eb, motif, auteur (vide pour le cron)."""
    conn.execute(
        text(
            "select set_config('app.name', 'eb', true), set_config('app.reason', :reason, true), "
            "set_config('app.actor_user_id', :actor, true)"
        ),
        {"reason": TASK_REASON, "actor": str(requested_by) if requested_by else ""},
    )


class ScheduleRepository:
    """Suivi des passages. Chaque méthode valide sa propre transaction : la trace reste même si une
    tâche échoue ensuite. Début et fin : clock_timestamp(), l'instant réel (now() est figé pendant
    une transaction)."""

    def __init__(self, engine: Engine, requested_by: UUID | None = None) -> None:
        self.engine = engine
        self.requested_by = requested_by

    def _begin(self):  # noqa: ANN202 : gestionnaire de contexte de SQLAlchemy
        return self.engine.begin()

    def start_run(self, trigger: str, run_day: date, requested_by: UUID | None, task_filter: str | None) -> UUID:
        self.requested_by = requested_by
        with self._begin() as conn:
            set_task_session(conn, requested_by)
            return conn.execute(
                text(
                    "insert into bureau.scheduled_runs (trigger, run_day, requested_by, task_filter, started_at) "
                    "values (:t, :d, :u, :f, clock_timestamp()) returning id"
                ),
                {"t": trigger, "d": run_day, "u": requested_by, "f": task_filter},
            ).scalar_one()

    def claim_task(self, run_id: UUID, task_name: str, run_day: date, trigger: str) -> UUID | None:
        with self._begin() as conn:
            set_task_session(conn, self.requested_by)
            return conn.execute(
                text(
                    "insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger, started_at) "
                    "values (:r, :n, :d, :t, clock_timestamp()) "
                    "on conflict (task_name, run_day) where trigger = 'cron' do nothing returning id"
                ),
                {"r": run_id, "n": task_name, "d": run_day, "t": trigger},
            ).scalar_one_or_none()

    def finish_task(
        self, task_run_id: UUID, status: str, result: dict[str, int] | None, error_type: str | None
    ) -> None:
        with self._begin() as conn:
            set_task_session(conn, self.requested_by)
            conn.execute(
                text(
                    "update bureau.scheduled_task_runs set status = :s, result = cast(:r as jsonb), "
                    "error_type = :e, finished_at = clock_timestamp() where id = :id"
                ),
                {
                    "id": task_run_id,
                    "s": status,
                    "r": json.dumps(result) if result is not None else None,
                    "e": error_type,
                },
            )

    def finish_run(self, run_id: UUID, succeeded: int, failed: int, skipped: int) -> None:
        with self._begin() as conn:
            set_task_session(conn, self.requested_by)
            conn.execute(
                text(
                    "update bureau.scheduled_runs set tasks_succeeded = :ok, tasks_failed = :ko, "
                    "tasks_skipped = :skip, finished_at = clock_timestamp() where id = :id"
                ),
                {"id": run_id, "ok": succeeded, "ko": failed, "skip": skipped},
            )
