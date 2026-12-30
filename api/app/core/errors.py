"""Erreurs de l'API au format unique `{ "code": ..., "message": ... }` (docs/conventions.md, §2)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """Erreur renvoyée telle quelle au client : un code stable et un message en français."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": exc.message})

    @app.exception_handler(RequestValidationError)
    async def handle_invalid_request(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        """Même format que les autres erreurs, sans recopier les valeurs reçues."""
        return JSONResponse(status_code=422, content={"code": "donnees_invalides", "message": "Données invalides."})
