"""Routes du module socle : accès, rôles, commissions, paramètres, journal, tâche planifiée."""

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["socle"])


class TickResponse(BaseModel):
    status: str


@router.post("/cron/tick", response_model=TickResponse)
def cron_tick(x_cron_secret: str | None = Header(default=None)) -> TickResponse:
    """Déclenché chaque jour par le cron Vercel (prod uniquement) ou GitHub Actions.

    En développement (`ENVIRONMENT=development`), accessible à la main sans secret, pour tester
    sans attendre le cron de production. Aucune tâche n'est encore câblée : chaque module l'ajoutera
    au fur et à mesure.
    """
    settings = get_settings()
    if settings.environment != "development":
        if not settings.cron_secret or x_cron_secret != settings.cron_secret:
            raise HTTPException(status_code=401, detail="secret_invalide")
    return TickResponse(status="ok")
