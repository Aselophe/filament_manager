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


def _french(err: dict) -> str:
    """Message de validation en français pour les cas courants (bornes, entier attendu)."""
    ctx = {k: (f"{v:g}" if isinstance(v, float) else v) for k, v in (err.get("ctx") or {}).items()}
    kind = err.get("type", "")
    if kind == "less_than_equal":
        return f"{ctx.get('le')} au plus"
    if kind == "greater_than_equal":
        return f"{ctx.get('ge')} au moins"
    if kind == "greater_than":
        return f"plus que {ctx.get('gt')} attendu"
    if kind == "less_than":
        return f"moins que {ctx.get('lt')} attendu"
    if kind in ("int_parsing", "int_from_float"):
        return "nombre entier attendu"
    if kind in ("float_parsing",):
        return "nombre attendu"
    if kind == "string_too_long":
        return f"{ctx.get('max_length')} caractères au plus"
    return err["msg"].removeprefix("Value error, ")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        parts = []
        for err in exc.errors():
            loc = [str(p) for p in err["loc"] if p not in ("body", "query", "path")]
            msg = _french(err)
            # erreur sur l'ensemble (par ex. minimum > maximum) : le message se suffit
            parts.append(f"Champ « {'.'.join(loc)} » invalide : {msg}" if loc else msg)
        return JSONResponse({"detail": " ; ".join(parts)}, status_code=400)

    @app.exception_handler(sqlite3.OperationalError)
    async def _handle_busy(_: Request, exc: sqlite3.OperationalError) -> JSONResponse:
        # « database is locked » : une autre action (restauration, sauvegarde) écrit en même temps
        if "locked" in str(exc) or "busy" in str(exc):
            return JSONResponse({"detail": "Base de données occupée. Réessayez dans un instant"}, status_code=409)
        log.exception("Erreur SQLite")
        return JSONResponse({"detail": "Erreur de la base de données"}, status_code=500)

    @app.exception_handler(sqlite3.IntegrityError)
    async def _handle_integrity(_: Request, exc: sqlite3.IntegrityError) -> JSONResponse:
        # deux actions simultanées (par ex. deux bobines sur la même place) : la seconde est refusée
        log.warning("Contrainte SQLite : %s", exc)
        return JSONResponse({"detail": "Modification refusée (conflit avec une autre action). Réessayez dans un instant"},
                            status_code=409)
