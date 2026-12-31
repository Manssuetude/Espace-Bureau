"""Routes du module socle : accès, rôles, commissions, paramètres, journal, tâche planifiée."""

import hmac
import logging
from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Header, Response
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.scheduler import DailyTask, RunReport, RunStore, TaskExecutor, registered_tasks, run_tasks
from app.core.security import (
    SESSION_COOKIE,
    CurrentUser,
    get_access_reader,
    get_current_user,
    get_login_store,
    get_now,
    right_missing,
    wrong_domain,
)
from app.modules.socle.email_service import (
    DeliveryMode,
    count_sent_email,
    delivery_mode,
    print_to_console,
    send_with_resend,
    sending_unavailable,
)
from app.modules.socle.login import (
    CODE_TTL,
    GENERIC_MESSAGE,
    SESSION_MAX_AGE,
    close_session,
    issue_code,
    mask_email,
    normalize_email,
    open_session,
    verify_code,
)
from app.modules.socle.login_repositories import LoginRepository
from app.modules.socle.notifications_repositories import NotificationRepository
from app.modules.socle.parametres_registry import visible_tabs
from app.modules.socle.schedule_repositories import ScheduleRepository
from app.modules.socle.scheduling import AlertSender, alert_on_failure, execute_in_transaction, paris_day, send_alert
from app.modules.socle.schemas import (
    CodeRequestIn,
    CodeRequestRead,
    CronRunIn,
    LoginIn,
    LoginRead,
    MyNotificationsRead,
    MyRightsRead,
    NotificationRead,
    RightRead,
    RunRead,
    TaskOutcomeRead,
)
from app.modules.socle.services import AccessReader, check_access, compute_navigation, is_workspace_email

logger = logging.getLogger(__name__)

router = APIRouter(tags=["socle"])


# -----------------------------------------------------------------------------
# Tâches planifiées (COM-015, EB-019, décision 0016)
# -----------------------------------------------------------------------------


def require_cron_secret(authorization: str | None = Header(default=None)) -> None:
    """`Authorization: Bearer <CRON_SECRET>`, comparé à temps constant. Toujours exigé : sans
    CRON_SECRET configuré, la route est fermée, même en local (le lancement manuel est /cron/run)."""
    secret = get_settings().cron_secret
    expected = f"Bearer {secret}".encode()
    if not secret or not authorization or not hmac.compare_digest(authorization.encode(), expected):
        raise ApiError(401, "secret_invalide", "Secret de la tâche planifiée absent ou invalide.")


def require_development() -> None:
    """Hors ENVIRONMENT=development, la route n'existe pas (404)."""
    if get_settings().environment != "development":
        raise ApiError(404, "introuvable", "Ressource introuvable.")


def get_run_store() -> RunStore:
    if database.engine is None:
        raise RuntimeError("DATABASE_URL n'est pas configurée")
    return ScheduleRepository(database.engine)


def get_task_executor() -> TaskExecutor:
    return execute_in_transaction


def get_tasks() -> list[DailyTask]:
    return registered_tasks()


def get_alert_sender() -> AlertSender:
    """À remplacer dans les tests (dependency_overrides) : faux envoi."""
    return send_alert


def to_read(report: RunReport) -> RunRead:
    return RunRead(
        run_id=report.run_id,
        trigger=report.trigger,
        run_day=report.run_day,
        tasks=[TaskOutcomeRead(**vars(task)) for task in report.tasks],
    )


@router.get("/cron/tick", response_model=RunRead)
def cron_tick(
    _secret: None = Depends(require_cron_secret),
    store: RunStore = Depends(get_run_store),
    execute: TaskExecutor = Depends(get_task_executor),
    tasks: list[DailyTask] = Depends(get_tasks),
    alert: AlertSender = Depends(get_alert_sender),
    now: datetime = Depends(get_now),
) -> RunRead:
    """Appelée chaque jour par le cron Vercel, en GET (Production seulement). Lance les tâches du
    registre, une fois par jour chacune ; une alerte part à ALERT_EMAIL si l'une échoue."""
    report = run_tasks(store, execute, tasks, "cron", now, paris_day(now))
    alert_on_failure(report, alert)
    return to_read(report)


@router.post("/cron/run", response_model=RunRead)
def cron_run(
    body: CronRunIn | None = None,
    _dev: None = Depends(require_development),
    user: CurrentUser = Depends(get_current_user),
    store: RunStore = Depends(get_run_store),
    execute: TaskExecutor = Depends(get_task_executor),
    tasks: list[DailyTask] = Depends(get_tasks),
    now: datetime = Depends(get_now),
) -> RunRead:
    """Lancement manuel en dev (EB-019), réservé à l'admin : toutes les tâches, ou `task` seule.
    Sans verrou du jour ; le passage garde son auteur."""
    if not user.is_admin:
        raise right_missing()
    task_filter = body.task if body else None
    selected = tasks
    if task_filter is not None:
        selected = [task for task in tasks if task.name == task_filter]
        if not selected:
            raise ApiError(404, "tache_inconnue", "Tâche planifiée inconnue.")
    report = run_tasks(store, execute, selected, "manuel", now, paris_day(now), user.user_id, task_filter)
    return to_read(report)


@router.get("/me/droits", response_model=MyRightsRead)
def get_my_rights(user: CurrentUser = Depends(get_current_user)) -> MyRightsRead:
    """Droits calculés de la personne connectée et entrées de la barre du bas (EB-007).

    Le front s'en sert pour afficher ou masquer, jamais pour autoriser : chaque route revérifie
    le droit avec `require_right`.
    """
    return MyRightsRead(
        user_id=user.user_id,
        email=user.email,
        is_admin=user.is_admin,
        rights=[RightRead(**vars(right)) for right in user.rights],
        navigation=compute_navigation(user),
        settings_tabs=visible_tabs(user),
    )


NOTIFICATIONS_LIMIT = 20


def get_notification_repository(db: Session = Depends(database.get_db)) -> NotificationRepository:
    """À remplacer dans les tests (dependency_overrides)."""
    return NotificationRepository(db)


@router.get("/me/notifications", response_model=MyNotificationsRead)
def get_my_notifications(
    user: CurrentUser = Depends(get_current_user),
    repository: NotificationRepository = Depends(get_notification_repository),
) -> MyNotificationsRead:
    """Cloche (EB-014) : les 20 dernières notifications de la personne connectée, en lecture seule."""
    return MyNotificationsRead(
        items=[NotificationRead(**vars(row)) for row in repository.list_latest(user.user_id, NOTIFICATIONS_LIMIT)],
        unread_count=repository.count_unread(user.user_id),
    )


# -----------------------------------------------------------------------------
# Connexion par code (EB-006, décision 0015)
# -----------------------------------------------------------------------------

CodeSender = Callable[[str, str], None]


def deliver_code(email: str, code: str) -> None:
    """Tâche de fond, après la réponse : Resend (et compteur du jour), ou la console en local."""
    mode = delivery_mode()
    if mode is DeliveryMode.CONSOLE:
        print_to_console(mask_email(email), code)
        return
    if mode is DeliveryMode.RESEND and send_with_resend(email, code):
        count_sent_email()


def get_code_sender() -> CodeSender:
    """À remplacer dans les tests (dependency_overrides) pour lire le code envoyé."""
    return deliver_code


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_MAX_AGE.total_seconds()),
        path="/api",
        secure=get_settings().session_cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.post("/connexion/code", response_model=CodeRequestRead)
def request_login_code(
    body: CodeRequestIn,
    background: BackgroundTasks,
    store: LoginRepository = Depends(get_login_store),
    access: AccessReader = Depends(get_access_reader),
    send: CodeSender = Depends(get_code_sender),
    now: datetime = Depends(get_now),
) -> CodeRequestRead:
    """Demande un code. Hors domaine : 403 « Utilise ton adresse Manssuétude ».

    Pour toute adresse du domaine, la réponse est la même ; le code n'est envoyé que si
    l'adresse a accès à l'EB (`check_access`). L'envoi part après la réponse.
    """
    if not is_workspace_email(body.email):
        raise wrong_domain()
    if delivery_mode() is DeliveryMode.UNAVAILABLE:
        raise sending_unavailable()
    email = normalize_email(body.email)
    code = issue_code(store, email, now)
    found = access.find_access(email)
    if found is not None and found.has_access:
        background.add_task(send, email, code)
    return CodeRequestRead(message=GENERIC_MESSAGE, expires_in=int(CODE_TTL.total_seconds()))


@router.post("/connexion", response_model=LoginRead)
def login_with_code(
    body: LoginIn,
    response: Response,
    store: LoginRepository = Depends(get_login_store),
    access: AccessReader = Depends(get_access_reader),
    now: datetime = Depends(get_now),
) -> LoginRead:
    """Vérifie le code, revérifie l'accès, ouvre la session et pose le cookie `eb_session`."""
    email = normalize_email(body.email)
    verify_code(store, email, body.code, now)
    found = check_access(access, email)
    token = open_session(store, found.user_id, now)
    store.record_login(found.user_id, now)
    store.commit()
    set_session_cookie(response, token)
    return LoginRead(email=found.workspace_email)


@router.post("/deconnexion", status_code=204)
def logout(
    response: Response,
    eb_session: str | None = Cookie(default=None),
    store: LoginRepository = Depends(get_login_store),
    now: datetime = Depends(get_now),
) -> None:
    """Révoque la session (sans DELETE) et efface le cookie."""
    if eb_session:
        close_session(store, eb_session, now)
    response.delete_cookie(
        SESSION_COOKIE, path="/api", secure=get_settings().session_cookie_secure, httponly=True, samesite="lax"
    )
