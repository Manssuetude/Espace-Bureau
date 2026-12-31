"""Tâches quotidiennes du module Intégration. Importé par app/tasks.py pour le registre."""

from datetime import datetime

from sqlalchemy.engine import Connection

from app.core.scheduler import daily_task
from app.modules.integration.new_members import follow_new_members
from app.modules.integration.reminders import remind_waiting_guests
from app.modules.integration.website_requests_services import erase_old_requests


@daily_task("rappel_invites", order=60)
def remind_guests(db: Connection, now: datetime) -> dict[str, int]:
    """Invités sans décision (EB-039) : une notification groupée à l'Intégration."""
    return remind_waiting_guests(db, now)


@daily_task("suivi_nouveaux_membres", order=65)
def follow_members(db: Connection, now: datetime) -> dict[str, int]:
    """Nouveaux membres (EB-042) : progrès du jour, puis une alerte groupée pour ceux qui n'avancent plus."""
    return follow_new_members(db, now)


@daily_task("effacement_demandes_site", order=110)
def erase_website_requests(db: Connection, now: datetime) -> dict[str, int]:
    """Demandes du site (EB-044) : données personnelles effacées 3 ans après le dernier contact."""
    return erase_old_requests(db, now)
