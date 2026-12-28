"""Route de santé : supervision, vérification d'un déploiement, tick quotidien.

Montée deux fois (app/main.py) : /api/health pour la supervision et /api/v1/health selon les
conventions. Elle vérifie la connexion à la base par une lecture simple sur bureau et
tresorerie. La réponse ne donne jamais de détail : la cause d'un échec n'est que dans les logs,
sans l'URL de la base.
"""

import logging

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import text

from app.core import database

logger = logging.getLogger(__name__)

router = APIRouter(tags=["santé"])

HEALTH_QUERIES = (
    "select 1 from bureau.settings limit 1",
    "select 1 from tresorerie.exercice limit 1",
)


class HealthResponse(BaseModel):
    status: str
    database: str


def database_is_reachable() -> bool:
    if database.engine is None:
        logger.warning("santé : DATABASE_URL n'est pas configurée")
        return False
    try:
        with database.engine.connect() as connection:
            for query in HEALTH_QUERIES:
                connection.execute(text(query))
    except Exception as exc:  # noqa: BLE001 : toute erreur de base rend la santé « error »
        logger.warning("santé : base injoignable (%s)", type(exc).__name__)
        return False
    return True


@router.get("/health", response_model=HealthResponse)
def health(response: Response, database_ok: bool = Depends(database_is_reachable)) -> HealthResponse:
    if database_ok:
        return HealthResponse(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="error", database="error")
