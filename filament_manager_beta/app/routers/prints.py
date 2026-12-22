"""Impressions terminées à valider : grammes proposés par bobine (voir services/prints)."""
import logging

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..db import DB
from ..errors import Invalid
from ..services import notify, prints
from ._common import require_row
from .spools import add_event, require_spool, spool_out_by_id

router = APIRouter(prefix="/prints", tags=["fin d'impression"])
log = logging.getLogger(__name__)
WHAT = "Impression déjà traitée ou"  # « … introuvable »


class LineBody(BaseModel):
    spool_id: int
    grams: int = Field(ge=0, le=100_000)


class ApplyBody(BaseModel):
    lines: list[LineBody]


def _line_out(conn, line) -> dict:
    """La ligne et sa bobine ; bobine à choisir (spool_id vide) si la place était vide ou la bobine n'est plus en stock."""
    out = {"place": line["place"], "grams": line["grams"], "spool_id": None}
    if line["spool_id"] is not None:
        s = spool_out_by_id(conn, line["spool_id"])
        if s["exit_at"] is None:
            out.update(spool_id=s["id"], **{k: s[k] for k in ("label", "color_hex", "translucent", "remaining_g")})
    return out


@router.get("")
def list_prints(conn: DB):
    """De la plus récente à la plus ancienne."""
    return [{**dict(p), "completed": bool(p["completed"]), "lines": [_line_out(conn, l) for l in conn.execute(
        "SELECT * FROM finished_print_lines WHERE print_id = ? ORDER BY id", (p["id"],)).fetchall()]}
        for p in conn.execute("SELECT * FROM finished_prints ORDER BY id DESC").fetchall()]


@router.get("/printers")
def printers():
    """Imprimantes qu'on peut suivre ; liste vide sans ha-bambulab."""
    if not notify.available():
        return {"available": False, "printers": []}
    try:
        return {"available": True, "printers": [{"id": p["id"], "name": p["name"]} for p in prints.read_printers()]}
    except prints.UNREACHABLE as e:
        log.warning("Imprimantes : Home Assistant ne répond pas (%s)", e)
        return {"available": False, "printers": []}


@router.post("/{print_id}/apply")
def apply_print(print_id: int, body: ApplyBody, conn: DB):
    """Retire les grammes validés (tout ou rien) et efface la proposition."""
    conn.execute("BEGIN IMMEDIATE")  # deux validations en même temps : la seconde ne trouve plus la proposition
    require_row(conn, "finished_prints", print_id, WHAT)
    if not any(l.grams for l in body.lines):
        raise Invalid("Indiquez au moins un poids à retirer")
    for line in body.lines:
        spool = require_spool(conn, line.spool_id)
        left = spool_out_by_id(conn, line.spool_id)["remaining_g"]
        if line.grams and left:
            add_event(conn, spool, None, max(0, left - line.grams))
    conn.execute("DELETE FROM finished_prints WHERE id = ?", (print_id,))
    return {"ok": True}


@router.delete("/{print_id}")
def ignore_print(print_id: int, conn: DB):
    require_row(conn, "finished_prints", print_id, WHAT)
    conn.execute("DELETE FROM finished_prints WHERE id = ?", (print_id,))
    return {"ok": True}
