"""Point d'entrée : create_app(data_dir) assemble l'API et l'interface."""
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import connect
from .errors import register_error_handlers
from .routers import alerts, backup, catalog, installation, orders, photos, settings, spools, stats

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
CONFIG_FILE = APP_DIR.parent / "config.yaml"


def read_version() -> str:
    m = re.search(r'^version:\s*"?([^"\s]+)"?\s*$', CONFIG_FILE.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "inconnue"


def create_app(data_dir: Path) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        connect(app.state.data_dir).close()  # crée le schéma avant la première requête
        yield

    app = FastAPI(title="Gestion filaments", lifespan=lifespan)
    app.state.data_dir = Path(data_dir)
    register_error_handlers(app)

    api = APIRouter(prefix="/api")

    @api.get("/health")
    def health():
        return {"ok": True, "version": read_version()}

    api.include_router(catalog.router)
    api.include_router(settings.router)
    api.include_router(installation.router)
    api.include_router(alerts.router)
    api.include_router(orders.router)
    api.include_router(spools.router)
    api.include_router(photos.router)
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


app = create_app(Path(os.environ.get("DATA_DIR", "/data")))
