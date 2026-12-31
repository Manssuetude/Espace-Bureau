"""Tâches quotidiennes du module Intégration. Importé par app/tasks.py pour le registre."""

from datetime import datetime

from sqlalchemy.engine import Connection

from app.core.scheduler import daily_task
from app.modules.integration.reminders import remind_waiting_guests


@daily_task("rappel_invites", order=60)
def remind_guests(db: Connection, now: datetime) -> dict[str, int]:
    """Invités sans décision (EB-039) : une notification groupée à l'Intégration."""
    return remind_waiting_guests(db, now)
