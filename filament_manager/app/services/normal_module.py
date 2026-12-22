"""Bêta : lire les données du module normal, sans jamais rien y changer.

Deux chemins, dans cet ordre :
- le module normal lui-même, s'il tourne : sur le réseau interne de Home Assistant, un module répond à l'adresse
  <dépôt>-<slug> (tirets) ; la bêta s'appelle <dépôt>-filament-manager-beta, le module normal donc pareil sans « -beta » ;
- sinon sa sauvegarde automatique la plus récente dans le dossier partagé (si elle y est écrite).
"""
import json
import os
import shutil
import socket
import urllib.request
from pathlib import Path

from ..errors import Invalid, NotFound
from .auto_backup import auto_files

SUFFIX = "_beta"
PORT = 8099
FIND_TIMEOUT_S = 2
COPY_TIMEOUT_S = 60
# réseau interne : jamais par un proxy
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def is_beta(slug: str) -> bool:
    return slug.endswith(SUFFIX)


def address(hostname: str | None = None) -> str | None:
    """Adresse interne du module normal ; None hors de Home Assistant."""
    if os.environ.get("NORMAL_URL"):
        return os.environ["NORMAL_URL"]
    name = hostname or socket.gethostname()
    return f"http://{name.removesuffix('-beta')}:{PORT}" if name.endswith("-beta") else None


def _version(url: str | None) -> str | None:
    if url is None:
        return None
    try:
        with _opener.open(f"{url}/api/health", timeout=FIND_TIMEOUT_S) as r:
            data = json.load(r)
        return str(data["version"]) if data.get("ok") else None
    except (OSError, ValueError, KeyError, AttributeError):
        return None


def _shared_backups(share_dir: Path | None) -> list:
    if share_dir is None:
        return []
    try:
        return auto_files(share_dir.with_name(share_dir.name.removesuffix(SUFFIX)))
    except OSError:
        return []


def find(share_dir: Path | None) -> dict:
    """{ source: "module" | "share" | None, version, date }."""
    version = _version(address())
    if version is not None:
        return {"source": "module", "version": version, "date": None}
    files = _shared_backups(share_dir)
    return {"source": "share" if files else None, "version": None, "date": files[0][1].isoformat() if files else None}


def fetch(share_dir: Path | None, target: Path, max_bytes: int) -> None:
    """Écrit l'archive du module normal dans `target`."""
    url = address()
    if _version(url) is not None:
        try:
            with _opener.open(f"{url}/api/backup", timeout=COPY_TIMEOUT_S) as r, open(target, "wb") as out:
                size = 0
                while chunk := r.read(1024 * 1024):
                    size += len(chunk)
                    if size > max_bytes:
                        raise Invalid("Archive trop volumineuse (500 Mo maximum)")
                    out.write(chunk)
        except OSError:
            raise Invalid("Le module normal n'a pas répondu jusqu'au bout. Réessayez.") from None
        return
    files = _shared_backups(share_dir)
    if not files:
        raise NotFound("Données du module normal introuvables : démarrez le module normal, puis réessayez")
    shutil.copyfile(files[0][0], target)
