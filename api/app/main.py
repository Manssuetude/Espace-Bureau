"""Point d'entrée de l'API Espace Bureau.

Sur Vercel, l'API est le service « api » du projet espace-bureau (décision 0013) : la
réécriture /api/(.*) lui transmet la requête avec son chemin d'origine, préfixe /api compris.
Toutes les routes vivent donc sous /api, en local comme sur Vercel.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import tasks as _tasks  # noqa: F401 : remplit le registre des tâches quotidiennes
from app.api.v1 import health
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logs import hide_query_strings
from app.core.origin import OriginCheckMiddleware
from app.modules.integration import (
    invitations_routes,
    new_members_routes,
    requests_routes,
    website_requests_routes,
    welcome_routes,
)
from app.modules.integration import routes as integration_routes
from app.modules.seances import (
    avis_routes,
    awards_routes,
    candidatures_routes,
    commissions_routes,
    emargement_routes,
    lieux_routes,
    presence_routes,
    questionnaires_routes,
    seances_routes,
    sondages_routes,
    themes_routes,
    vitrine_routes,
)
from app.modules.secretariat import membres_routes
from app.modules.secretariat import routes as secretariat_routes
from app.modules.socle import (
    appareils_routes,
    journal_routes,
    mails_routes,
    notifications_routes,
    parametres_routes,
    roles_routes,
)
from app.modules.socle import routes as socle_routes

API_PREFIX = "/api"

# Logs de l'application (niveau INFO) dans la sortie standard, lue par Vercel. Jamais d'adresse
# complète, de code ni de message d'exception.
app_logger = logging.getLogger("app")
if not app_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s : %(message)s"))
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)
hide_query_strings()

settings = get_settings()
is_production = settings.environment == "production"

app = FastAPI(
    title="API Espace Bureau",
    version="0.1.0",
    docs_url=None if is_production else f"{API_PREFIX}/docs",
    openapi_url=None if is_production else f"{API_PREFIX}/openapi.json",
    redoc_url=None,
)
register_error_handlers(app)

# Requêtes qui écrivent : origine égale à l'hôte de la requête, ou dans CORS_ORIGINS (EB-006).
app.add_middleware(OriginCheckMiddleware, allowed_origins=settings.cors_origin_list)

# Sur Vercel, front et API partagent la même adresse : pas de CORS. CORS_ORIGINS ne sert qu'en
# local, quand le front (port 5173) appelle uvicorn (port 8000) sans le proxy de Vite. Ajouté en
# dernier, il passe en premier : la requête préliminaire OPTIONS reçoit sa réponse CORS.
if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

# Santé : /api/health pour la supervision, /api/v1/health selon les conventions.
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(health.router, prefix=f"{API_PREFIX}/v1")
app.include_router(socle_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(roles_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(journal_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(parametres_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(appareils_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(notifications_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(mails_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(secretariat_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(membres_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(commissions_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(candidatures_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(vitrine_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(seances_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(emargement_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(lieux_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(presence_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(sondages_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(themes_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(awards_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(avis_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(questionnaires_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(integration_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(welcome_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(invitations_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(requests_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(website_requests_routes.router, prefix=f"{API_PREFIX}/v1")
app.include_router(new_members_routes.router, prefix=f"{API_PREFIX}/v1")
