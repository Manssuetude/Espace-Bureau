"""Routes du module socle : accès, rôles, commissions, paramètres, journal, tâche planifiée."""

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import CurrentUser, get_current_user
from app.modules.socle.schemas import MyRightsRead, RightRead
from app.modules.socle.services import compute_navigation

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
