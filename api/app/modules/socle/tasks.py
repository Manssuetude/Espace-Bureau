"""Tâches quotidiennes du module socle (COM-015). Importé par app/tasks.py pour le registre."""

import logging
from datetime import datetime

from sqlalchemy.engine import Connection

from app.core.scheduler import daily_task
from app.modules.socle.login import SESSION_IDLE_TIMEOUT
from app.modules.socle.login_repositories import LoginRepository

logger = logging.getLogger(__name__)


@daily_task("test_journal", order=10)
def write_test_line(db: Connection, now: datetime) -> dict[str, int]:
    """Tâche de test (critère de COM-015) : une ligne de log ; sa ligne de suivi, auditée, en est
    la trace dans bureau.audit_log."""
    logger.info("tâche de test : exécutée à %s", now.isoformat(timespec="seconds"))
    return {"lignes": 1}


@daily_task("sessions_expirees", order=100)
def revoke_expired_sessions(db: Connection, now: datetime) -> dict[str, int]:
    """Révoque (revoked_at) les sessions expirées ou inactives depuis 24 h, sans suppression."""
    revoked = LoginRepository(db).revoke_expired_sessions(now, now - SESSION_IDLE_TIMEOUT)
    return {"revoquees": revoked}
