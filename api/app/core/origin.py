"""Contrôle de l'en-tête Origin des requêtes qui écrivent (EB-006, décision 0015).

Le cookie de session est SameSite=Lax ; ce contrôle s'y ajoute contre les requêtes forgées depuis
un autre site. Une requête POST, PUT, PATCH ou DELETE est acceptée si :
- elle n'a pas d'en-tête Origin (outil en ligne de commande, cron, webhook : pas de cookie de
  navigateur en jeu) ;
- son origine a le même hôte que la requête : front et API sont servis à la même adresse, quelle
  qu'elle soit (espace-bureau-dusky.vercel.app, dev.bureau.manssuetude.com, adresse de Preview) ;
- ou son origine est dans CORS_ORIGINS (en local : le front Vite sur un autre port).
Sinon : 403 `origine_refusee`.
"""

from urllib.parse import urlsplit

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import ApiError

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def origin_refused() -> ApiError:
    return ApiError(403, "origine_refusee", "Requête refusée.")


def request_host(request: Request) -> str:
    """Hôte vu par le navigateur. Sur Vercel, le proxy pose x-forwarded-host."""
    forwarded = request.headers.get("x-forwarded-host", "")
    host = forwarded.split(",")[0].strip() or request.headers.get("host", "")
    return host.lower()


def is_origin_allowed(origin: str | None, host: str, allowed_origins: list[str]) -> bool:
    if origin is None:
        return True
    if origin.rstrip("/") in {allowed.rstrip("/") for allowed in allowed_origins}:
        return True
    parts = urlsplit(origin)
    return parts.scheme in ("http", "https") and bool(host) and parts.netloc.lower() == host


class OriginCheckMiddleware:
    def __init__(self, app: ASGIApp, allowed_origins: list[str]) -> None:
        self.app = app
        self.allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in UNSAFE_METHODS:
            request = Request(scope)
            if not is_origin_allowed(request.headers.get("origin"), request_host(request), self.allowed_origins):
                error = origin_refused()
                content = {"code": error.code, "message": error.message}
                response = JSONResponse(status_code=error.status_code, content=content)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
