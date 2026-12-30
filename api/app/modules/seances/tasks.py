"""Tâches quotidiennes du module séances. Importé par app/tasks.py pour le registre."""

from datetime import datetime

from sqlalchemy.engine import Connection

from app.core.scheduler import daily_task
from app.modules.seances.candidatures_services import remind_pending
from app.modules.socle.push_service import get_push_sender


@daily_task("rappels_candidatures", order=50)
def remind_pending_applications(db: Connection, now: datetime) -> dict[str, int]:
    """Candidatures sans réponse (EB-023) : le responsable et le vice, puis le Bureau."""
    return remind_pending(db, now, get_push_sender())
