"""Point d'entrée de l'API Espace Bureau."""

from fastapi import FastAPI

from app.api.v1 import health
from app.core.config import get_settings
from app.modules.socle import routes as socle_routes

settings = get_settings()

app = FastAPI(
    title="API Espace Bureau",
    version="0.1.0",
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(socle_routes.router, prefix="/api/v1")
