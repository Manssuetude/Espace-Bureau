"""Passage des tâches planifiées et alerte d'échec (COM-015, EB-019, décision 0016)."""

import logging
from collections.abc import Callable
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.scheduler import DailyTask, RunReport
from app.modules.socle.email_service import MailStatus, send_mail
from app.modules.socle.mails import alert_mail

logger = logging.getLogger(__name__)

AlertSender = Callable[[str, str, str], bool]


def paris_day(now: datetime) -> date:
    """Jour du passage en Europe/Paris (TIMEZONE ; Europe/Paris si vide)."""
    return now.astimezone(ZoneInfo(get_settings().timezone or "Europe/Paris")).date()


def execute_in_transaction(task: DailyTask, now: datetime) -> dict[str, int] | None:
    """Lance la tâche dans sa propre transaction : validée si elle réussit, annulée sinon."""
    from app.core import database
    from app.modules.socle.schedule_repositories import set_task_session

    if database.engine is None:
        raise RuntimeError("DATABASE_URL n'est pas configurée")
    with database.engine.begin() as connection:
        set_task_session(connection, None)
        return task.run(connection, now)


def alert_body(report: RunReport) -> tuple[str, str]:
    """Le jour, les tâches en échec et leur classe d'erreur. Aucune donnée personnelle."""
    lines = "\n".join(f"- {task.name} : {task.error_type}" for task in report.failed)
    subject = f"[Espace Bureau] Tâches planifiées en échec le {report.run_day.isoformat()}"
    text = (
        f"Passage du cron du {report.run_day.isoformat()} ({get_settings().environment}).\n\n"
        f"Tâches en échec :\n{lines}\n\n"
        "Détail : table bureau.scheduled_task_runs et logs du service api dans Vercel."
    )
    return subject, text


def send_alert(to: str, subject: str, text: str) -> bool:
    return send_mail(alert_mail(to, subject, text), "de l'alerte des tâches planifiées") is MailStatus.SENT


def alert_on_failure(report: RunReport, send: AlertSender) -> bool:
    """Après un passage cron : un mail court à ALERT_EMAIL si au moins une tâche a échoué.

    Rien si ALERT_EMAIL est vide, si tout a réussi, ou pour un lancement manuel.
    """
    to = get_settings().alert_email.strip()
    if report.trigger != "cron" or not report.failed or not to:
        return False
    subject, text = alert_body(report)
    sent = send(to, subject, text)
    logger.info("alerte des tâches planifiées : %s", "envoyée" if sent else "non envoyée")
    return sent
