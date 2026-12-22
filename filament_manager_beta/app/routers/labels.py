"""Étiquettes des bobines (code QR) : une image, ou des planches A4 à imprimer."""
import re

from fastapi import APIRouter
from fastapi.responses import Response

from ..db import DB
from ..errors import Invalid, NotFound
from ..services.labels import label_png, labels_pdf

router = APIRouter(tags=["étiquettes"])

MAX_LABELS = 240  # 10 pages : la mémoire d'un petit Raspberry Pi suffit


def _spools(conn, ids: list[int]) -> list[dict]:
    rows = {r["id"]: dict(r) for r in conn.execute(
        "SELECT s.id, b.name AS brand, f.model, m.name AS material, f.color_name, f.translucent FROM spools s"
        " JOIN filaments f ON f.id = s.filament_id JOIN brands b ON b.id = f.brand_id"
        f" JOIN materials m ON m.id = f.material_id WHERE s.id IN ({','.join('?' * len(ids))})", ids)}
    missing = [i for i in ids if i not in rows]
    if missing:
        raise NotFound(f"Bobine n° {missing[0]} introuvable")
    return [rows[i] for i in ids]


def _file(content: bytes, media_type: str, name: str) -> Response:
    return Response(content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/spools/{spool_id}/label.png")
def label(spool_id: int, conn: DB):
    return _file(label_png(_spools(conn, [spool_id])[0]), "image/png", f"bobine-{spool_id}.png")


@router.get("/labels.pdf")
def labels(ids: str, conn: DB):
    if not re.fullmatch(r"\d{1,9}(,\d{1,9})*", ids):
        raise Invalid("Choisissez au moins une bobine")
    wanted = list(dict.fromkeys(int(i) for i in ids.split(",")))
    if len(wanted) > MAX_LABELS:
        raise Invalid(f"{MAX_LABELS} étiquettes au maximum à la fois")
    return _file(labels_pdf(_spools(conn, wanted)), "application/pdf", "etiquettes.pdf")
