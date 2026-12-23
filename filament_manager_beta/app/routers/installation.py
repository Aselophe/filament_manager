"""Mon installation : unités d'AMS, emplacements de stock, liste des emplacements."""
from fastapi import APIRouter
from typing import Literal

from ..db import DB
from ..errors import Conflict
from ..locations import all_locations, check_storage_name, printer_units, refuse_if_occupied, unit_codes
from ._common import require_row
from .catalog import NameBody

router = APIRouter()


@router.get("/locations")
def list_locations(conn: DB):
    occupied = {r["location"]: r["id"] for r in conn.execute(
        "SELECT id, location FROM spools WHERE location <> 'STOCK' AND location NOT LIKE 'STO-%'")}
    return [{**l, "occupied_by": occupied.get(l["code"]) if l["kind"] in ("ams", "external") else None}
            for l in all_locations(conn)]


# ---------- Unités d'AMS ----------

class AmsUnitBody(NameBody):
    slots: Literal[1, 4]  # 4 places (AMS, AMS 2 Pro, AMS lite, CFS, ACE…) ou 1 place (AMS HT)
    printer_id: int | None = None  # absent : première imprimante à la création, inchangée à la modification


def _check_unit_name(conn, name: str, own_id: int | None = None) -> None:
    for r in conn.execute("SELECT id, name FROM ams_units"):
        if r["id"] != own_id and r["name"].casefold() == name.casefold():
            raise Conflict(f"L'AMS « {r['name']} » existe déjà")


MAX_UNITS = 4  # de chaque sorte, par imprimante
LIMIT_MESSAGES = {4: "4 AMS à 4 places au maximum", 1: "4 AMS HT (1 place) au maximum"}


def _check_unit_limit(conn, printer_id: int, slots: int, own_id: int | None = None) -> None:
    if sum(u["slots"] == slots and u["id"] != own_id for u in printer_units(conn, printer_id)) >= MAX_UNITS:
        raise Conflict(LIMIT_MESSAGES[slots])


def add_unit(conn, printer_id: int, slots: int, name: str | None = None) -> int:
    """AMS de l'imprimante ; sans nom : « AMS 3 », « AMS HT 1 », le premier numéro libre."""
    _check_unit_limit(conn, printer_id, slots)
    if name is None:
        names = {r[0].casefold() for r in conn.execute("SELECT name FROM ams_units")}
        prefix = "AMS" if slots == 4 else "AMS HT"
        name = next(n for n in (f"{prefix} {i}" for i in range(1, len(names) + 2)) if n.casefold() not in names)
    used = {r[0] for r in conn.execute("SELECT number FROM ams_units")}
    number = next(n for n in range(1, len(used) + 2) if n not in used)  # plus petit numéro libre
    cur = conn.execute("INSERT INTO ams_units(number, name, slots) VALUES (?, ?, ?)", (number, name, slots))
    conn.execute("INSERT INTO printer_places(code, printer_id) VALUES (?, ?)", (f"AMS{number}", printer_id))
    return cur.lastrowid


def remove_unit(conn, unit) -> None:
    refuse_if_occupied(conn, unit_codes(unit["number"], unit["slots"]), unit["name"])
    conn.execute("DELETE FROM printer_places WHERE code = ?", (f"AMS{unit['number']}",))
    conn.execute("DELETE FROM ams_units WHERE id = ?", (unit["id"],))


@router.get("/ams-units")
def list_ams_units(conn: DB):
    return [dict(r) for r in conn.execute("SELECT u.*, p.printer_id FROM ams_units u JOIN printer_places p"
                                          " ON p.code = 'AMS' || u.number ORDER BY u.slots DESC, u.id")]


@router.post("/ams-units")
def create_ams_unit(body: AmsUnitBody, conn: DB):
    _check_unit_name(conn, body.name)
    printer_id = body.printer_id or conn.execute("SELECT MIN(id) FROM printers").fetchone()[0]
    require_row(conn, "printers", printer_id, "Imprimante")
    return dict(require_row(conn, "ams_units", add_unit(conn, printer_id, body.slots, body.name), "AMS"))


@router.put("/ams-units/{unit_id}")
def update_ams_unit(unit_id: int, body: AmsUnitBody, conn: DB):
    unit = require_row(conn, "ams_units", unit_id, "AMS")
    code = f"AMS{unit['number']}"
    printer_id = body.printer_id or conn.execute("SELECT printer_id FROM printer_places WHERE code = ?", (code,)).fetchone()[0]
    require_row(conn, "printers", printer_id, "Imprimante")
    _check_unit_name(conn, body.name, own_id=unit_id)
    _check_unit_limit(conn, printer_id, body.slots, own_id=unit_id)
    removed = unit_codes(unit["number"], unit["slots"])[body.slots:]
    refuse_if_occupied(conn, removed, unit["name"])
    conn.execute("UPDATE ams_units SET name = ?, slots = ? WHERE id = ?", (body.name, body.slots, unit_id))
    conn.execute("UPDATE printer_places SET printer_id = ? WHERE code = ?", (printer_id, code))
    return dict(require_row(conn, "ams_units", unit_id, "AMS"))


@router.delete("/ams-units/{unit_id}")
def delete_ams_unit(unit_id: int, conn: DB):
    remove_unit(conn, require_row(conn, "ams_units", unit_id, "AMS"))
    return {"ok": True}


# ---------- Emplacements de stock ----------

@router.get("/storage-locations")
def list_storage_locations(conn: DB):
    return sorted((dict(r) for r in conn.execute("SELECT * FROM storage_locations")),
                  key=lambda r: r["name"].casefold())


@router.post("/storage-locations")
def create_storage_location(body: NameBody, conn: DB):
    check_storage_name(conn, body.name)
    cur = conn.execute("INSERT INTO storage_locations(name) VALUES (?)", (body.name,))
    return dict(require_row(conn, "storage_locations", cur.lastrowid, "Emplacement"))


@router.put("/storage-locations/{loc_id}")
def update_storage_location(loc_id: int, body: NameBody, conn: DB):
    require_row(conn, "storage_locations", loc_id, "Emplacement")
    check_storage_name(conn, body.name, own_id=loc_id)
    conn.execute("UPDATE storage_locations SET name = ? WHERE id = ?", (body.name, loc_id))
    return dict(require_row(conn, "storage_locations", loc_id, "Emplacement"))


@router.delete("/storage-locations/{loc_id}")
def delete_storage_location(loc_id: int, conn: DB):
    loc = require_row(conn, "storage_locations", loc_id, "Emplacement")
    refuse_if_occupied(conn, [f"STO-{loc_id}"], loc["name"])
    conn.execute("DELETE FROM storage_locations WHERE id = ?", (loc_id,))
    return {"ok": True}
