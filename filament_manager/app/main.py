"""Point d'entrée : create_app(data_dir) assemble l'API et l'interface."""
import asyncio
import logging
import os
import re
from contextlib import asynccontextmanager, suppress
from datetime import date
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import connect
from .errors import register_error_handlers
from .services.auto_backup import run_auto_backup
from .services.notify import notify_alerts
from .services import print_retention
from .services.prints import watch_prints
from .routers import alerts, backup, catalog, customers, installation, labels, lines, notifications, orders, photos, printers, prints, settings, spools, stats

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
CONFIG_FILE = APP_DIR.parent / "config.yaml"


def read_version() -> str:
    m = re.search(r'^version:\s*"?([^"\s]+)"?\s*$', CONFIG_FILE.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "inconnue"


def read_slug() -> str:
    m = re.search(r'^slug:\s*"?([^"\s]+)"?\s*$', CONFIG_FILE.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "filament_manager"


AUTO_BACKUP_EVERY_S = 3600
ALERTS_EVERY_S = 300
PRINTS_EVERY_S = 30
log = logging.getLogger(__name__)


async def _auto_backup_loop(app: FastAPI) -> None:
    """Au démarrage puis toutes les heures : sauvegarde du jour là où elle manque (voir services/auto_backup),
    puis impressions et images trop anciennes (voir services/print_retention)."""
    while True:
        try:
            await asyncio.to_thread(run_auto_backup, app.state.data_dir, app.state.share_dir, date.today())
        except Exception:  # la tâche ne doit jamais s'arrêter
            log.exception("Sauvegarde automatique : échec")
        try:  # après la sauvegarde du jour : ce qui part aujourd'hui y est encore
            await asyncio.to_thread(print_retention.apply, app.state.data_dir)
        except Exception:
            log.exception("Impressions : échec du nettoyage")
        await asyncio.sleep(AUTO_BACKUP_EVERY_S)


async def _alerts_loop(app: FastAPI) -> None:
    """Toutes les cinq minutes : alertes « À racheter » nouvellement déclenchées (voir services/notify)."""
    while True:
        await asyncio.sleep(ALERTS_EVERY_S)
        try:
            await asyncio.to_thread(notify_alerts, app.state.data_dir)
        except Exception:  # la tâche ne doit jamais s'arrêter
            log.exception("Alertes de stock : échec de la vérification")


async def _prints_loop(app: FastAPI) -> None:
    """Toutes les trente secondes, si des imprimantes sont suivies (voir services/prints)."""
    while True:
        await asyncio.sleep(PRINTS_EVERY_S)
        try:
            await asyncio.to_thread(watch_prints, app.state.data_dir)
        except Exception:  # la tâche ne doit jamais s'arrêter
            log.exception("Suivi des impressions : échec de la vérification")


def create_app(data_dir: Path, share_dir: Path | None = None, schedule: bool = False) -> FastAPI:
    """`share_dir` : dossier de l'add-on dans le dossier partagé de Home Assistant (None : aucun) ;
    `schedule` : lance la sauvegarde automatique, l'annonce des alertes et le suivi des impressions (désactivés dans les tests)."""
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        connect(app.state.data_dir).close()  # crée le schéma avant la première requête
        tasks = [asyncio.create_task(loop(app)) for loop in (_auto_backup_loop, _alerts_loop, _prints_loop)] if schedule else []
        yield
        for task in tasks:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="Gestion filaments", lifespan=lifespan)
    app.state.data_dir = Path(data_dir)
    app.state.share_dir = Path(share_dir) if share_dir is not None else None
    app.state.slug = read_slug()
    register_error_handlers(app)

    api = APIRouter(prefix="/api")

    @api.get("/health")
    def health():
        return {"ok": True, "version": read_version()}

    api.include_router(catalog.router)
    api.include_router(lines.router)
    api.include_router(settings.router)
    api.include_router(installation.router)
    api.include_router(printers.router)
    api.include_router(alerts.router)
    api.include_router(notifications.router)
    api.include_router(orders.router)
    api.include_router(spools.router)
    api.include_router(labels.router)
    api.include_router(customers.router)
    api.include_router(photos.router)
    api.include_router(prints.router)
    api.include_router(stats.router)
    api.include_router(backup.router)
    app.include_router(api)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.middleware("http")
    async def revalidate_interface(request, call_next):
        # Interface : le navigateur revérifie chaque fichier (ETag, réponse 304 s'il n'a pas changé).
        # Sans cela, après une mise à jour, d'anciens modules gardés en cache côtoient les nouveaux
        # et l'application ne démarre pas.
        response = await call_next(request)
        if not request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    return app


# dossier partagé : un sous-dossier par add-on (le module et sa bêta ne se mélangent jamais)
app = create_app(Path(os.environ.get("DATA_DIR", "/data")),
                 share_dir=Path(os.environ.get("SHARE_DIR", "/share")) / read_slug(), schedule=True)
