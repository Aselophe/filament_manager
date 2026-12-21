"""Photos de bobine : réduites, ré-encodées en JPEG, stockées dans DATA_DIR/photos."""
import io
import sqlite3
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from ..db import DB
from ..errors import Invalid, NotFound
from ._common import now_at, require_row

router = APIRouter()

MAX_SIDE = 1600
JPEG_QUALITY = 85
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
NOT_IMAGE = "Fichier image attendu"


def _photos_dir(request: Request) -> Path:
    d = Path(request.app.state.data_dir) / "photos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _reencode(raw: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise Invalid(NOT_IMAGE) from None
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=JPEG_QUALITY)
    return out.getvalue()


def _public(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "url": f"api/photos/{row['id']}"}


def delete_spool_photo_files(data_dir: Path, filenames: list[str]) -> None:
    """Supprime les fichiers (absents ignorés). À appeler après la suppression des lignes."""
    for name in filenames:
        (Path(data_dir) / "photos" / name).unlink(missing_ok=True)


def photo_filenames(conn: sqlite3.Connection, spool_id: int) -> list[str]:
    return [r["filename"] for r in conn.execute("SELECT filename FROM photos WHERE spool_id = ?", (spool_id,))]


@router.post("/spools/{spool_id}/photos")
def upload_photo(conn: DB, spool_id: int, request: Request, file: UploadFile = File(...)):
    require_row(conn, "spools", spool_id, "Bobine")
    raw = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise Invalid("Image trop volumineuse (30 Mo maximum)")
    data = _reencode(raw)
    name = f"{uuid.uuid4().hex}.jpg"
    path = _photos_dir(request) / name
    path.write_bytes(data)
    try:
        cur = conn.execute("INSERT INTO photos(spool_id, filename, created_at) VALUES (?, ?, ?)",
                           (spool_id, name, now_at()))
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"id": cur.lastrowid, "url": f"api/photos/{cur.lastrowid}"}


@router.get("/spools/{spool_id}/photos")
def list_photos(spool_id: int, conn: DB):
    require_row(conn, "spools", spool_id, "Bobine")
    rows = conn.execute("SELECT * FROM photos WHERE spool_id = ? ORDER BY id", (spool_id,)).fetchall()
    return [_public(r) for r in rows]


@router.get("/photos/{photo_id}")
def get_photo(photo_id: int, request: Request, conn: DB):
    row = require_row(conn, "photos", photo_id, "Photo")
    path = _photos_dir(request) / row["filename"]
    if not path.is_file():
        raise NotFound("Fichier photo introuvable")
    return FileResponse(path, media_type="image/jpeg")


@router.delete("/photos/{photo_id}")
def delete_photo(photo_id: int, request: Request, conn: DB):
    row = require_row(conn, "photos", photo_id, "Photo")
    conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
    conn.commit()
    delete_spool_photo_files(request.app.state.data_dir, [row["filename"]])
    return {"ok": True}
