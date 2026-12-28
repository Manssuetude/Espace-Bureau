"""Routes du module socle : accès, rôles, commissions, paramètres, journal, tâche planifiée."""

import hmac
import logging
from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Header, HTTPException, Response
from pydantic import BaseModel

from app.core import database
from app.core.config import get_settings
from app.core.security import (
    SESSION_COOKIE,
    CurrentUser,
    get_access_reader,
    get_current_user,
    get_login_store,
    get_now,
    wrong_domain,
)
from app.modules.socle.email_service import (
    DeliveryMode,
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
from app.modules.socle.repositories import LoginRepository
from app.modules.socle.schemas import CodeRequestIn, CodeRequestRead, LoginIn, LoginRead, MyRightsRead, RightRead
from app.modules.socle.services import AccessReader, check_access, compute_navigation, is_workspace_email

logger = logging.getLogger(__name__)

router = APIRouter(tags=["socle"])


class TickResponse(BaseModel):
    status: str


@router.get("/cron/tick", response_model=TickResponse, operation_id="cron_tick_get")
@router.post("/cron/tick", response_model=TickResponse, operation_id="cron_tick_post")
def cron_tick(authorization: str | None = Header(default=None)) -> TickResponse:
    """Déclenché chaque jour par le cron Vercel en GET (prod uniquement), ou à la main en POST.

    En-tête attendu : `Authorization: Bearer <CRON_SECRET>` (docs/conventions.md), celui qu'envoie
    le cron Vercel. Le secret est exigé dès que `CRON_SECRET` est défini, y compris sur l'API de dev déployée
    (`ENVIRONMENT=development`). Sans secret, la route n'est ouverte qu'en local
    (`ENVIRONMENT=development` et `CRON_SECRET` vide), pour tester sans attendre le cron. Aucune
    tâche n'est encore câblée : chaque module l'ajoutera au fur et à mesure.
    """
    settings = get_settings()
    if settings.cron_secret:
        expected = f"Bearer {settings.cron_secret}"
        if not authorization or not hmac.compare_digest(authorization, expected):
            raise HTTPException(status_code=401, detail="secret_invalide")
    elif settings.environment != "development":
        raise HTTPException(status_code=401, detail="secret_invalide")
    return TickResponse(status="ok")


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
    if mode is not DeliveryMode.RESEND or not send_with_resend(email, code):
        return
    if database.engine is None:
        return
    try:
        with database.engine.begin() as connection:
            LoginRepository(connection).count_sent_email()
    except Exception:  # noqa: BLE001 : le compteur ne doit jamais faire échouer l'envoi
        logger.warning("Compteur de mails du jour non incrémenté.")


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
