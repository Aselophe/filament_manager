"""Mon installation : unités d'AMS, emplacements de stock, liste des emplacements."""
from fastapi import APIRouter
from typing import Literal

from ..db import DB
from ..errors import Conflict
from ..locations import all_locations, check_storage_name, refuse_if_occupied, unit_codes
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
    slots: Literal[1, 4]  # 4 places (AMS, AMS 2 Pro, AMS lite) ou 1 place (AMS HT)


def _check_unit_name(conn, name: str, own_id: int | None = None) -> None:
    for r in conn.execute("SELECT id, name FROM ams_units"):
        if r["id"] != own_id and r["name"].casefold() == name.casefold():
            raise Conflict(f"L'AMS « {r['name']} » existe déjà")


MAX_UNITS = 4
LIMIT_MESSAGES = {4: "4 AMS à 4 places au maximum", 1: "4 AMS HT (1 place) au maximum"}


def _check_unit_limit(conn, slots: int, own_id: int | None = None) -> None:
    count = conn.execute("SELECT COUNT(*) FROM ams_units WHERE slots = ? AND id IS NOT ?",
                         (slots, own_id)).fetchone()[0]
    if count >= MAX_UNITS:
        raise Conflict(LIMIT_MESSAGES[slots])


@router.get("/ams-units")
def list_ams_units(conn: DB):
    return [dict(r) for r in conn.execute("SELECT * FROM ams_units ORDER BY slots DESC, id")]


@router.post("/ams-units")
def create_ams_unit(body: AmsUnitBody, conn: DB):
    _check_unit_name(conn, body.name)
    _check_unit_limit(conn, body.slots)
    used = {r[0] for r in conn.execute("SELECT number FROM ams_units")}
    number = next(n for n in range(1, len(used) + 2) if n not in used)  # plus petit numéro libre
    cur = conn.execute("INSERT INTO ams_units(number, name, slots) VALUES (?, ?, ?)", (number, body.name, body.slots))
    return dict(require_row(conn, "ams_units", cur.lastrowid, "AMS"))


@router.put("/ams-units/{unit_id}")
def update_ams_unit(unit_id: int, body: AmsUnitBody, conn: DB):
    unit = require_row(conn, "ams_units", unit_id, "AMS")
    _check_unit_name(conn, body.name, own_id=unit_id)
    _check_unit_limit(conn, body.slots, own_id=unit_id)
    removed = unit_codes(unit["number"], unit["slots"])[body.slots:]
    refuse_if_occupied(conn, removed, unit["name"])
    conn.execute("UPDATE ams_units SET name = ?, slots = ? WHERE id = ?", (body.name, body.slots, unit_id))
    return dict(require_row(conn, "ams_units", unit_id, "AMS"))


@router.delete("/ams-units/{unit_id}")
def delete_ams_unit(unit_id: int, conn: DB):
    unit = require_row(conn, "ams_units", unit_id, "AMS")
    refuse_if_occupied(conn, unit_codes(unit["number"], unit["slots"]), unit["name"])
    conn.execute("DELETE FROM ams_units WHERE id = ?", (unit_id,))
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
