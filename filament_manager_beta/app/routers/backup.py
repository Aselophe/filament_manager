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

from ..db import FIRST_PRINTER, connect
from ..errors import Invalid, NotFound
from ..locations import DEFAULT_SETTINGS, DEFAULT_TABLES, all_locations, beyond_normal
from ..services import auto_backup, normal_module, print_pictures
from ..services.auto_backup import data_lock
from ..services.print_retention import HISTORY_KEY
from ..services.prints import STATE_FILE

# tables ajoutées après coup : absentes d'une sauvegarde plus ancienne = vides (avertissements et colis : 0.5.x)
OPTIONAL_TABLES = ("stock_alerts", "line_specs", "filament_specs", "line_print_settings",
                   "warnings", "line_warnings", "filament_warnings", "order_parcels", "customers",
                   "printers", "printer_places", "prints", "print_lines", "spool_chips",
                   "unsure_empty", "ran_out_lines", "print_results", "print_conditions", "print_line_settings",
                   "seen_prints", "print_notes", "unanswered_prints")

router = APIRouter(prefix="/backup", tags=["sauvegarde"])

FORMAT = "gestion-filaments"
VERSION = 1
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_JSON_BYTES = 200 * 1024 * 1024
UNRECOGNIZED = "Archive non reconnue"
SAFETY_KEEP = 5
# réglages liés à cette installation : gardés si la sauvegarde, plus ancienne, ne les connaît pas
INSTALL_SETTINGS = ("notify_target", "notify_lang", "print_mode", "print_notify", "print_doubts_ok")
# copie depuis le module normal : la bêta garde aussi l'endroit de ses propres sauvegardes et la vue des références
KEPT_FROM_BETA = (*INSTALL_SETTINGS, "auto_backup_target", "auto_backup_monthly", "references_view")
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
    # une version sans imprimantes (0.7.2 et avant) refuserait une place qu'elle n'a pas : ces bobines y arrivent dans le stock
    places = {str(s["id"]): s["location"] for s in tables.get("spools", []) if beyond_normal(s["location"])}
    tables["spools"] = [{**s, "location": "STOCK"} if str(s["id"]) in places else s for s in tables.get("spools", [])]
    payload = {"format": FORMAT, "version": VERSION, "tables": tables, "places": places}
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
    if "print_results" in current_tables and "print_results" not in tables and "failed_prints" in tables:
        # sauvegarde de la version 15 : seules les ratées y sont notées
        old = tables["failed_prints"]
        if not isinstance(old, list) or not all(isinstance(r, dict) for r in old):
            raise Invalid(UNRECOGNIZED)
        tables["print_results"] = [{**r, "result": "ratee"} for r in old]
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


def _restore_printers(conn: sqlite3.Connection, printers: list[dict], places: list[dict]) -> None:
    """Sauvegarde sans imprimantes (version 0.7.2 ou avant) : une imprimante de départ avec toutes les places.
    Celles d'ici, `printers` et `places`, sont gardées si elles ont les mêmes places."""
    for query in FIRST_PRINTER:
        conn.execute(query)
    if {p["code"] for p in places} == {r[0] for r in conn.execute("SELECT code FROM printer_places")}:
        conn.execute("DELETE FROM printers")
        conn.executemany("INSERT INTO printers(id, name, ha) VALUES (:id, :name, :ha)", printers)
        conn.executemany("INSERT INTO printer_places(code, printer_id) VALUES (:code, :printer_id)", places)
    elif len(printers) == 1:
        conn.execute("UPDATE printers SET name = :name, ha = :ha", printers[0])


def _put_back(conn: sqlite3.Connection, places) -> None:
    """Bobines dont la place n'existe pas dans une version sans imprimantes (voir write_archive)."""
    known = {l["code"] for l in all_locations(conn) if beyond_normal(l["code"])}
    for spool_id, code in places.items() if isinstance(places, dict) else ():
        if isinstance(code, str) and code in known and spool_id.isdigit():
            conn.execute("UPDATE spools SET location = ? WHERE id = ? AND location = 'STOCK'", (code, int(spool_id)))


def _replace_data(conn: sqlite3.Connection, tables: dict, names: list[str], places: dict) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        here = [[dict(r) for r in conn.execute(f"SELECT * FROM {t}")] for t in ("printers", "printer_places")]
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
        conn.executemany("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", DEFAULT_SETTINGS.items())
        if not tables["printers"]:
            _restore_printers(conn, *here)
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise Invalid(UNRECOGNIZED)
        _put_back(conn, places)
        # sauvegarde d'avant la version 7 : bobines terminées encore dans l'AMS, remises en STOCK comme par la migration
        conn.execute("UPDATE spools SET location = 'STOCK' WHERE location <> 'STOCK' AND "
                     "(SELECT e.remaining_g = 0 AND e.id NOT IN (SELECT event_id FROM unsure_empty) FROM remaining_events e WHERE e.spool_id = spools.id "
                     "ORDER BY e.at DESC, e.id DESC LIMIT 1) = 1")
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


def restore_archive(data_dir: Path, archive: Path, keep: tuple[str, ...] = ()) -> dict:
    """Remplace toutes les données par celles de `archive` (validée d'abord, copie de sécurité ensuite).
    `keep` : réglages actuels conservés, en plus de INSTALL_SETTINGS quand l'archive ne les contient pas."""
    with data_lock:
        return _restore(Path(data_dir), archive, keep)


def _write_safety_copy(conn: sqlite3.Connection, data_dir: Path) -> Path:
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
    return safety


def keep_safety_copy(conn: sqlite3.Connection, data_dir: Path) -> None:
    """Avant d'effacer d'anciennes impressions (voir services/print_retention). `data_lock` déjà pris."""
    _prune_safety_copies(_write_safety_copy(conn, Path(data_dir)).parent)


def _restore(data_dir: Path, archive: Path, keep: tuple[str, ...]) -> dict:
    work = Path(tempfile.mkdtemp(prefix="import-", dir=data_dir))
    conn = connect(data_dir)
    try:
        # copie de travail : l'archive d'origine peut disparaître en route (tri des copies de sécurité)
        source = work / "source.zip"
        shutil.copyfile(archive, source)
        try:
            zf = zipfile.ZipFile(source)
        except (zipfile.BadZipFile, OSError):
            raise Invalid(UNRECOGNIZED) from None
        with zf:
            names = _table_names(conn)
            payload = _validate(zf, names)
            tables = payload["tables"]
            _keep_settings(conn, tables, keep)
            # Validation terminée : seulement maintenant on écrit quelque chose.
            safety = _write_safety_copy(conn, data_dir)
            try:
                _extract_photos(zf, [r["filename"] for r in tables["photos"]], work / "photos")
                _replace_data(conn, tables, names, payload.get("places"))
            except BaseException:  # rien n'a été remplacé : cette copie ne doit pas en chasser une utile
                safety.unlink(missing_ok=True)
                raise
        # Après validation de la transaction : si le processus s'arrête entre le commit et
        # cet échange, la base est neuve mais le dossier photos est l'ancien (la copie de
        # sécurité permet de revenir en arrière).
        _swap_photos(data_dir, work / "photos")
        print_pictures.restored(data_dir)
        (data_dir / STATE_FILE).unlink(missing_ok=True)  # impression en cours : ses bobines ne sont peut-être plus les mêmes
        _prune_safety_copies(safety.parent)
    finally:
        conn.close()
        shutil.rmtree(work, ignore_errors=True)
    return {"ok": True, "safety_copy": f"backups/{safety.name}"}


def _keep_settings(conn: sqlite3.Connection, tables: dict, keep: tuple[str, ...]) -> None:
    current = {r["key"]: dict(r) for r in conn.execute("SELECT * FROM settings")}
    present = {r.get("key") for r in tables["settings"]}
    # durées de conservation : un ancien choix ne doit rien effacer de ce qui revient ; l'historique repasse à « Tout garder »
    # un réglage de `keep` jamais choisi ici est retiré aussi de l'archive : il reste par défaut
    kept = {*keep, print_pictures.RULE_KEY, *(k for k in INSTALL_SETTINGS if k not in present)}
    tables["settings"] = [r for r in tables["settings"] if r.get("key") not in {*kept, HISTORY_KEY}] \
        + [current[k] for k in sorted(kept) if k in current]


@router.post("")
def import_backup(request: Request, file: UploadFile = File(...)):
    data_dir = Path(request.app.state.data_dir)
    with tempfile.NamedTemporaryFile(prefix="import-", suffix=".zip", dir=data_dir) as tmp:
        _read_upload(file, Path(tmp.name))
        return restore_archive(data_dir, Path(tmp.name))


# ---------- Copies de sécurité (écrites avant chaque restauration, ou avant d'effacer d'anciennes impressions) ----------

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


def _safety_copy(request: Request, name: str) -> Path:
    path = Path(request.app.state.data_dir) / "backups" / name
    # nom strictement contrôlé : aucun séparateur ni « .. » possible
    if not SAFETY_NAME.fullmatch(name) or not path.is_file():
        raise NotFound("Copie de sécurité introuvable")
    return path


@router.get("/safety-copies/{name}")
def download_safety_copy(name: str, request: Request):
    return FileResponse(_safety_copy(request, name), media_type="application/zip", filename=name)


@router.post("/safety-copies/{name}/restore")
def restore_safety_copy(name: str, request: Request):
    return restore_archive(request.app.state.data_dir, _safety_copy(request, name))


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


def _auto_backup(request: Request, place: str, name: str) -> Path:
    folder = auto_backup.folders(request.app.state.data_dir, request.app.state.share_dir).get(place)
    # nom strictement contrôlé : aucun séparateur ni « .. » possible
    if folder is None or not auto_backup.AUTO_NAME.fullmatch(name) or not (folder / name).is_file():
        raise NotFound("Sauvegarde introuvable")
    return folder / name


@router.get("/auto/{place}/{name}")
def download_auto_backup(place: str, name: str, request: Request):
    return FileResponse(_auto_backup(request, place, name), media_type="application/zip", filename=name)


@router.post("/auto/{place}/{name}/restore")
def restore_auto_backup(place: str, name: str, request: Request):
    return restore_archive(request.app.state.data_dir, _auto_backup(request, place, name))


# ---------- Bêta : copier les données du module normal ----------

@router.get("/normal")
def normal_state(request: Request):
    """D'où les données du module normal peuvent être lues ; null quand ce module n'est pas la bêta."""
    if not normal_module.is_beta(request.app.state.slug):
        return None
    return normal_module.find(request.app.state.share_dir)


@router.post("/normal")
def copy_normal(request: Request):
    """Lit les données du module normal (sans rien y changer) et remplace celles de la bêta."""
    if not normal_module.is_beta(request.app.state.slug):
        raise NotFound("Copie réservée à la bêta")
    data_dir = Path(request.app.state.data_dir)
    with tempfile.NamedTemporaryFile(prefix="import-", suffix=".zip", dir=data_dir) as tmp:
        normal_module.fetch(request.app.state.share_dir, Path(tmp.name), MAX_UPLOAD_BYTES)
        return restore_archive(data_dir, Path(tmp.name), keep=KEPT_FROM_BETA)
