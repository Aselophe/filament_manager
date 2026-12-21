"""Sauvegarde : export et import d'archive zip (backup.json + photos/)."""
import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ..db import connect
from ..errors import Invalid, NotFound
from ..locations import DEFAULT_SETTINGS, DEFAULT_TABLES, all_locations
from ..services import auto_backup

# tables ajoutées après coup : absentes d'une sauvegarde plus ancienne = vides (avertissements et colis : 0.5.x)
OPTIONAL_TABLES = ("stock_alerts", "line_specs", "filament_specs", "line_print_settings",
                   "warnings", "line_warnings", "filament_warnings", "order_parcels", "customers")

router = APIRouter(prefix="/backup", tags=["sauvegarde"])

FORMAT = "gestion-filaments"
VERSION = 1
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_JSON_BYTES = 200 * 1024 * 1024
UNRECOGNIZED = "Archive non reconnue"
SAFETY_KEEP = 5
# avant-import-AAAAMMJJ-HHMMSS.zip, ou avec un suffixe -N si plusieurs la même seconde
SAFETY_NAME = re.compile(r"avant-import-(\d{8})-(\d{6})(?:-(\d{1,4}))?\.zip")


def _table_names(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                        "AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' ORDER BY name")
    return [r[0] for r in rows]


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]


def write_archive(conn: sqlite3.Connection, data_dir: Path, target) -> None:
    """Écrit l'archive dans `target` (chemin ou fichier). Lecture cohérente (une transaction).

    Une ligne `photos` dont le fichier manque sur le disque est omise : sinon
    l'archive produite serait refusée à l'import."""
    photos_dir = Path(data_dir) / "photos"
    conn.execute("BEGIN")
    try:
        tables = {t: [dict(r) for r in conn.execute(f'SELECT * FROM "{t}"')] for t in _table_names(conn)}
    finally:
        conn.rollback()
    present = []
    kept = []
    for row in tables.get("photos", []):
        name = row["filename"]
        if Path(name).name == name and (photos_dir / name).is_file():
            kept.append(row)
            present.append(name)
    tables["photos"] = kept
    payload = {"format": FORMAT, "version": VERSION, "tables": tables}
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("backup.json", json.dumps(payload, ensure_ascii=False))
        for name in present:
            zf.write(photos_dir / name, f"photos/{name}")


@router.get("")
def export_backup(request: Request):
    data_dir = Path(request.app.state.data_dir)
    tmp = tempfile.NamedTemporaryFile(prefix="export-", suffix=".zip", dir=data_dir, delete=False)
    tmp.close()
    conn = connect(data_dir)
    try:
        write_archive(conn, data_dir, tmp.name)
    except Exception:
        Path(tmp.name).unlink(missing_ok=True)
        raise
    finally:
        conn.close()
    filename = f"filaments-{datetime.now():%Y-%m-%d}.zip"
    return FileResponse(tmp.name, media_type="application/zip", filename=filename,
                        background=BackgroundTask(lambda: Path(tmp.name).unlink(missing_ok=True)))


def _read_upload(file: UploadFile, dest: Path) -> None:
    size = 0
    with open(dest, "wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                raise Invalid("Archive trop volumineuse (500 Mo maximum)")
            out.write(chunk)


def _validate(zf: zipfile.ZipFile, current_tables: list[str]) -> dict:
    """Valide l'archive entièrement ; renvoie le contenu de backup.json."""
    try:
        info = zf.getinfo("backup.json")
        if info.file_size > MAX_JSON_BYTES:
            raise Invalid(UNRECOGNIZED)
        payload = json.loads(zf.read(info).decode("utf-8"))
    except (KeyError, ValueError, zipfile.BadZipFile, OSError):
        raise Invalid(UNRECOGNIZED) from None
    if not isinstance(payload, dict) or payload.get("format") != FORMAT \
            or payload.get("version") != VERSION or not isinstance(payload.get("tables"), dict):
        raise Invalid(UNRECOGNIZED)
    tables = payload["tables"]
    for t, rows in DEFAULT_TABLES.items():
        # sauvegarde d'avant « Mon installation » : configuration par défaut (celle d'alors)
        if t in current_tables and t not in tables:
            tables[t] = [dict(r) for r in rows]
    for t in OPTIONAL_TABLES:
        # sauvegarde d'avant les alertes de stock ou les réglages par gamme : rien de saisi
        if t in current_tables and t not in tables:
            tables[t] = []
    for t in current_tables:
        rows = tables.get(t)
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise Invalid(UNRECOGNIZED)
    names = set(zf.namelist())
    for row in tables["photos"]:
        name = row.get("filename")
        if (not isinstance(name, str) or not name or name in (".", "..") or "/" in name
                or "\\" in name or "\x00" in name or Path(name).name != name
                or f"photos/{name}" not in names):
            raise Invalid(UNRECOGNIZED)
    return payload


def _extract_photos(zf: zipfile.ZipFile, filenames: list[str], dest: Path) -> None:
    dest.mkdir()
    for name in filenames:  # noms déjà validés : simples noms de fichier
        with zf.open(f"photos/{name}") as src, open(dest / name, "wb") as out:
            shutil.copyfileobj(src, out)


def _replace_data(conn: sqlite3.Connection, tables: dict, names: list[str]) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("PRAGMA defer_foreign_keys = ON")
        for t in names:
            conn.execute(f'DELETE FROM "{t}"')
        for t in names:
            cols = _columns(conn, t)
            for row in tables[t]:
                if not set(row) <= set(cols):
                    raise Invalid(UNRECOGNIZED)
                keys = list(row)
                conn.execute(f'INSERT INTO "{t}" ({",".join(chr(34) + k + chr(34) for k in keys)}) '
                             f'VALUES ({",".join("?" * len(keys))})', [row[k] for k in keys])
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise Invalid(UNRECOGNIZED)
        conn.executemany("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", DEFAULT_SETTINGS.items())
        # chaque bobine doit être à un emplacement de la configuration restaurée
        known = {l["code"] for l in all_locations(conn)}
        if any(r[0] not in known for r in conn.execute("SELECT DISTINCT location FROM spools")):
            raise Invalid(UNRECOGNIZED)
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise Invalid(UNRECOGNIZED) from None
    except BaseException:
        conn.rollback()
        raise


def _swap_photos(data_dir: Path, new_dir: Path) -> None:
    photos, old = data_dir / "photos", data_dir / "photos-old"
    shutil.rmtree(old, ignore_errors=True)
    if photos.exists():
        photos.rename(old)
    new_dir.rename(photos)
    shutil.rmtree(old, ignore_errors=True)


@router.post("")
def import_backup(request: Request, file: UploadFile = File(...)):
    data_dir = Path(request.app.state.data_dir)
    work = Path(tempfile.mkdtemp(prefix="import-", dir=data_dir))
    conn = connect(data_dir)
    try:
        upload = work / "upload.zip"
        _read_upload(file, upload)
        try:
            zf = zipfile.ZipFile(upload)
        except (zipfile.BadZipFile, OSError):
            raise Invalid(UNRECOGNIZED) from None
        with zf:
            names = _table_names(conn)
            payload = _validate(zf, names)
            tables = payload["tables"]
            # Validation terminée : seulement maintenant on écrit quelque chose.
            backups = data_dir / "backups"
            backups.mkdir(exist_ok=True)
            stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
            safety = backups / f"avant-import-{stamp}.zip"
            n = 1
            while safety.exists():
                n += 1
                safety = backups / f"avant-import-{stamp}-{n}.zip"
            try:
                write_archive(conn, data_dir, safety)
            except BaseException:
                safety.unlink(missing_ok=True)
                raise
            _prune_safety_copies(backups)
            _extract_photos(zf, [r["filename"] for r in tables["photos"]], work / "photos")
            _replace_data(conn, tables, names)
        # Après validation de la transaction : si le processus s'arrête entre le commit et
        # cet échange, la base est neuve mais le dossier photos est l'ancien (la copie de
        # sécurité permet de revenir en arrière).
        _swap_photos(data_dir, work / "photos")
    finally:
        conn.close()
        shutil.rmtree(work, ignore_errors=True)
    return {"ok": True, "safety_copy": f"backups/{safety.name}"}


# ---------- Copies de sécurité (écrites avant chaque restauration) ----------

def _safety_copies(backups: Path) -> list[tuple[Path, datetime]]:
    """Copies de sécurité présentes, de la plus récente à la plus ancienne."""
    found = []
    if backups.is_dir():
        for path in backups.iterdir():
            m = SAFETY_NAME.fullmatch(path.name)
            if not m or not path.is_file():
                continue
            try:
                when = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
            except ValueError:
                continue
            found.append((path, when, int(m.group(3) or 1)))
    found.sort(key=lambda x: (x[1], x[2]), reverse=True)
    return [(path, when) for path, when, _ in found]


def _prune_safety_copies(backups: Path) -> None:
    """Ne conserve que les SAFETY_KEEP copies de sécurité les plus récentes."""
    for path, _ in _safety_copies(backups)[SAFETY_KEEP:]:
        path.unlink(missing_ok=True)


@router.get("/safety-copies")
def list_safety_copies(request: Request):
    backups = Path(request.app.state.data_dir) / "backups"
    return [{"name": path.name, "size": path.stat().st_size, "date": when.isoformat()}
            for path, when in _safety_copies(backups)]


@router.get("/safety-copies/{name}")
def download_safety_copy(name: str, request: Request):
    path = Path(request.app.state.data_dir) / "backups" / name
    # nom strictement contrôlé : aucun séparateur ni « .. » possible
    if not SAFETY_NAME.fullmatch(name) or not path.is_file():
        raise NotFound("Copie de sécurité introuvable")
    return FileResponse(path, media_type="application/zip", filename=name)


# ---------- Sauvegardes automatiques ----------

@router.get("/auto")
def list_auto_backups(request: Request):
    """Sauvegardes automatiques des deux endroits, de la plus récente à la plus ancienne."""
    share_dir = request.app.state.share_dir
    rows = []
    for place, folder in auto_backup.folders(request.app.state.data_dir, share_dir).items():
        if folder is None or (place == "share" and not auto_backup.share_available(share_dir)):
            continue
        rows += [{"name": path.name, "date": day.isoformat(), "size": path.stat().st_size, "place": place}
                 for path, day in auto_backup.auto_files(folder)]
    rows.sort(key=lambda r: (r["date"], r["place"] == "module"), reverse=True)
    return {"backups": rows, "total_size": sum(r["size"] for r in rows),
            "share_available": auto_backup.share_available(share_dir),
            "share_path": f"/share/{share_dir.name}" if share_dir is not None else None}


@router.get("/auto/{place}/{name}")
def download_auto_backup(place: str, name: str, request: Request):
    folder = auto_backup.folders(request.app.state.data_dir, request.app.state.share_dir).get(place)
    # nom strictement contrôlé : aucun séparateur ni « .. » possible
    if folder is None or not auto_backup.AUTO_NAME.fullmatch(name) or not (folder / name).is_file():
        raise NotFound("Sauvegarde introuvable")
    return FileResponse(folder / name, media_type="application/zip", filename=name)
