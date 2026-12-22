"""Mes imprimantes : un nom, des bobines posées directement dessus, et des AMS si elle en a."""
from fastapi import APIRouter
from pydantic import Field

from ..db import DB
from ..errors import Conflict
from ..locations import external_codes, printer_units, refuse_if_occupied, set_external_count, unit_codes
from ._common import require_row
from .catalog import NameBody
from .installation import MAX_UNITS, add_unit, remove_unit

router = APIRouter(prefix="/printers", tags=["imprimantes"])
MAX_EXTERNAL = 8


class PrinterBody(NameBody):
    """Nombres absents : 1 bobine sur l'imprimante et aucun AMS à la création, inchangés à la modification."""
    ams4: int | None = Field(default=None, ge=0, le=MAX_UNITS)
    ams1: int | None = Field(default=None, ge=0, le=MAX_UNITS)
    external: int | None = Field(default=None, ge=0, le=MAX_EXTERNAL)


def printer_out(conn, row) -> dict:
    units = printer_units(conn, row["id"])
    return {"id": row["id"], "name": row["name"], "units": [dict(u) for u in units],
            "ams4": sum(u["slots"] == 4 for u in units), "ams1": sum(u["slots"] == 1 for u in units),
            "external": len(external_codes(conn, row["id"]))}


def _check_name(conn, name: str, own_id: int | None = None) -> None:
    for r in conn.execute("SELECT id, name FROM printers"):
        if r["id"] != own_id and r["name"].casefold() == name.casefold():
            raise Conflict(f"L'imprimante « {r['name']} » existe déjà")


def _set_units(conn, printer_id: int, slots: int, count: int) -> None:
    units = [u for u in printer_units(conn, printer_id) if u["slots"] == slots]
    for u in reversed(units[count:]):
        remove_unit(conn, u)
    for _ in range(count - len(units)):
        add_unit(conn, printer_id, slots)


def _set_places(conn, printer_id: int, body: PrinterBody) -> None:
    for slots, count in ((4, body.ams4), (1, body.ams1)):
        if count is not None:
            _set_units(conn, printer_id, slots, count)
    if body.external is not None:
        set_external_count(conn, printer_id, body.external)


@router.get("")
def list_printers(conn: DB):
    return [printer_out(conn, r) for r in conn.execute("SELECT * FROM printers ORDER BY id").fetchall()]


@router.post("")
def create_printer(body: PrinterBody, conn: DB):
    _check_name(conn, body.name)
    printer_id = conn.execute("INSERT INTO printers(name) VALUES (?)", (body.name,)).lastrowid
    _set_places(conn, printer_id, body if body.external is not None else body.model_copy(update={"external": 1}))
    return printer_out(conn, require_row(conn, "printers", printer_id, "Imprimante"))


@router.put("/{printer_id}")
def update_printer(printer_id: int, body: PrinterBody, conn: DB):
    require_row(conn, "printers", printer_id, "Imprimante")
    _check_name(conn, body.name, own_id=printer_id)
    _set_places(conn, printer_id, body)
    conn.execute("UPDATE printers SET name = ? WHERE id = ?", (body.name, printer_id))
    return printer_out(conn, require_row(conn, "printers", printer_id, "Imprimante"))


@router.delete("/{printer_id}")
def delete_printer(printer_id: int, conn: DB):
    printer = require_row(conn, "printers", printer_id, "Imprimante")
    if conn.execute("SELECT COUNT(*) FROM printers").fetchone()[0] == 1:
        raise Conflict("Gardez au moins une imprimante")
    units = printer_units(conn, printer_id)
    refuse_if_occupied(conn, [c for u in units for c in unit_codes(u["number"], u["slots"])]
                       + external_codes(conn, printer_id), printer["name"])
    for u in units:
        remove_unit(conn, u)
    set_external_count(conn, printer_id, 0)
    conn.execute("DELETE FROM printers WHERE id = ?", (printer_id,))
    return {"ok": True}
