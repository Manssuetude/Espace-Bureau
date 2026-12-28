"""Point d'entrée de l'API Espace Bureau."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

# Seul le front de l'environnement appelle l'API (CORS_ORIGINS, séparées par des virgules).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# /health pour la supervision et la vérification d'un déploiement, /api/v1/health selon les conventions.
app.include_router(health.router)
app.include_router(health.router, prefix="/api/v1")
app.include_router(socle_routes.router, prefix="/api/v1")
