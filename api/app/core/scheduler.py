"""Tâches planifiées de l'Espace Bureau (COM-015, décision 0016).

Le cron Vercel appelle `GET /api/v1/cron/tick` une fois par jour ; l'API lance alors les tâches
du registre, dans l'ordre. Chaque module ajoute la sienne dans son `tasks.py` :

    @daily_task("sessions_expirees", order=100)
    def revoke_expired_sessions(db: Connection, now: datetime) -> dict[str, int]:
        ...
        return {"revoked": count}

Règles :
- chaque tâche tourne dans sa propre transaction : une tâche qui échoue est annulée, notée, et
  n'empêche pas les suivantes ;
- le cron ne lance une tâche qu'une fois par jour (Europe/Paris), même appelé deux fois : la tâche
  est réservée en base avant de tourner. Une tâche en échec n'est pas relancée le même jour ;
- un lancement manuel (dev, EB-019) ne prend pas ce verrou et garde son auteur ;
- une tâche ne renvoie que des compteurs. Les logs et la base ne gardent que le nom de la classe
  d'une erreur, jamais son message (il peut contenir une adresse ou une valeur).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

logger = logging.getLogger(__name__)

Trigger = Literal["cron", "manuel"]
TaskStatus = Literal["succeeded", "failed", "skipped"]
TaskFunction = Callable[[Any, datetime], dict[str, int] | None]


@dataclass(frozen=True)
class DailyTask:
    name: str
    order: int
    run: TaskFunction


_REGISTRY: dict[str, DailyTask] = {}


def daily_task(name: str, order: int) -> Callable[[TaskFunction], TaskFunction]:
    """Ajoute une tâche au registre. `order` croissant : ordre de passage."""

    def register(function: TaskFunction) -> TaskFunction:
        if name in _REGISTRY:
            raise ValueError(f"Tâche planifiée déjà enregistrée : {name}")
        _REGISTRY[name] = DailyTask(name=name, order=order, run=function)
        return function

    return register


def registered_tasks() -> list[DailyTask]:
    return sorted(_REGISTRY.values(), key=lambda task: (task.order, task.name))


class RunStore(Protocol):
    """Suivi en base (bureau.scheduled_runs, bureau.scheduled_task_runs). Chaque appel s'enregistre aussitôt.

    Début et fin sont posés par la base à l'instant réel (clock_timestamp()), pas par l'heure du
    passage : les durées sont justes, même dans une seule transaction.
    """

    def start_run(
        self, trigger: Trigger, run_day: date, requested_by: UUID | None, task_filter: str | None
    ) -> UUID: ...

    def claim_task(self, run_id: UUID, task_name: str, run_day: date, trigger: Trigger) -> UUID | None:
        """Réserve la tâche. None : le cron l'a déjà lancée ce jour-là (verrou)."""
        ...

    def finish_task(
        self,
        task_run_id: UUID,
        status: Literal["succeeded", "failed"],
        result: dict[str, int] | None,
        error_type: str | None,
    ) -> None: ...

    def finish_run(self, run_id: UUID, succeeded: int, failed: int, skipped: int) -> None: ...


# Lance une tâche dans sa propre transaction (validée si elle réussit, annulée sinon).
TaskExecutor = Callable[[DailyTask, datetime], dict[str, int] | None]


@dataclass(frozen=True)
class TaskOutcome:
    name: str
    status: TaskStatus
    result: dict[str, int] | None = None
    error_type: str | None = None


@dataclass
class RunReport:
    run_id: UUID
    trigger: Trigger
    run_day: date
    tasks: list[TaskOutcome] = field(default_factory=list)

    @property
    def failed(self) -> list[TaskOutcome]:
        return [task for task in self.tasks if task.status == "failed"]


def run_tasks(
    store: RunStore,
    execute: TaskExecutor,
    tasks: list[DailyTask],
    trigger: Trigger,
    now: datetime,
    run_day: date,
    requested_by: UUID | None = None,
    task_filter: str | None = None,
) -> RunReport:
    run_id = store.start_run(trigger, run_day, requested_by, task_filter)
    report = RunReport(run_id=run_id, trigger=trigger, run_day=run_day)
    logger.info("tâches planifiées : début du passage %s (%s, %s, %d tâches)", run_id, trigger, run_day, len(tasks))
    for task in tasks:
        task_run_id = store.claim_task(run_id, task.name, run_day, trigger)
        if task_run_id is None:
            report.tasks.append(TaskOutcome(task.name, "skipped"))
            logger.info("tâche %s : déjà lancée le %s, sautée", task.name, run_day)
            continue
        try:
            result = execute(task, now)
        except Exception as exc:  # noqa: BLE001 : une tâche en échec n'arrête pas les autres
            error_type = type(exc).__name__
            store.finish_task(task_run_id, "failed", None, error_type)
            report.tasks.append(TaskOutcome(task.name, "failed", error_type=error_type))
            logger.warning("tâche %s : échec (%s)", task.name, error_type)
            continue
        store.finish_task(task_run_id, "succeeded", result, None)
        report.tasks.append(TaskOutcome(task.name, "succeeded", result=result))
        logger.info("tâche %s : terminée %s", task.name, result or {})
    counts = {
        status: sum(1 for t in report.tasks if t.status == status) for status in ("succeeded", "failed", "skipped")
    }
    store.finish_run(run_id, counts["succeeded"], counts["failed"], counts["skipped"])
    logger.info(
        "tâches planifiées : fin du passage %s (%d terminées, %d en échec, %d sautées)",
        run_id,
        counts["succeeded"],
        counts["failed"],
        counts["skipped"],
    )
    return report
