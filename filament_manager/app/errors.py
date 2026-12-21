"""Exceptions métier, traduites en réponses HTTP `{"detail": "..."}`."""
import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFound(AppError):
    status_code = 404


class Conflict(AppError):
    status_code = 409


class Invalid(AppError):
    status_code = 400


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        parts = []
        for err in exc.errors():
            loc = [str(p) for p in err["loc"] if p not in ("body", "query", "path")]
            msg = err["msg"].removeprefix("Value error, ")
            parts.append(f"Champ « {'.'.join(loc) or 'corps'} » invalide : {msg}")
        return JSONResponse({"detail": " ; ".join(parts)}, status_code=400)

    @app.exception_handler(sqlite3.OperationalError)
    async def _handle_busy(_: Request, exc: sqlite3.OperationalError) -> JSONResponse:
        # « database is locked » : une autre action (restauration, sauvegarde) écrit en même temps
        if "locked" in str(exc) or "busy" in str(exc):
            return JSONResponse({"detail": "Base de données occupée : réessayez dans un instant"}, status_code=409)
        log.exception("Erreur SQLite")
        return JSONResponse({"detail": "Erreur de la base de données"}, status_code=500)

    @app.exception_handler(sqlite3.IntegrityError)
    async def _handle_integrity(_: Request, exc: sqlite3.IntegrityError) -> JSONResponse:
        # deux actions simultanées (par ex. deux bobines sur la même place) : la seconde est refusée
        log.warning("Contrainte SQLite : %s", exc)
        return JSONResponse({"detail": "Modification refusée (conflit avec une autre action) : réessayez dans un instant"},
                            status_code=409)
