"""Ce que l'imprimante voit dans chacune de ses places (matière, couleur, reste), et les bobines du stock qui y ressemblent."""
import json
import re

from ..locations import all_locations, is_printer
from ..routers._common import spool_state
from .print_checks import COLOR_GAP, accepted_doubts, color_gap, family
from .print_places import place_code, unit_name

_COLOR = re.compile(r"(#[0-9A-Fa-f]{6})([Ff]{2})?")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


def _tray(seen: dict) -> dict:
    """{ empty, type, color, percent, grams } ; type et couleur None s'ils ne sont pas connus, ou s'il y a plusieurs couleurs."""
    empty = seen.get("empty") is True
    kind = None if empty or seen.get("unknown") is True else str(seen.get("type") or "").strip() or None
    color = _COLOR.fullmatch(str(seen.get("color") or "")) if kind and (seen.get("colors") or 1) == 1 else None
    return {"empty": empty, "type": kind, "color": color and color[1].upper(),
            "percent": None if empty else seen.get("percent"), "grams": None if empty else seen.get("grams")}


def trays(conn, printer_id: int, reading: dict) -> dict[str, dict]:
    """{ emplacement : ce qui y est vu }, sans les places dont l'imprimante ne dit rien."""
    out = {}
    for place, seen in reading["loaded"].items():
        code, tray = place_code(conn, printer_id, place), _tray(seen)
        # support externe : « vide » veut dire qu'aucun filament n'y est réglé, pas qu'il n'y a pas de bobine
        silent = tray["type"] is None if place.startswith("External") else seen.get("empty") is None and tray["type"] is None
        if code and not silent:
            out[code] = tray
    return out


def undeclared(conn, printer_id: int, reading: dict) -> list[dict]:
    """AMS où l'imprimante voit une bobine, et que l'installation n'a pas ; même forme que les doutes (print_checks), qu'on
    peut aussi faire taire."""
    units = {unit_name(place) for place, seen in reading["loaded"].items()
             if seen.get("empty") is False and place_code(conn, printer_id, place) is None}
    accepted = accepted_doubts(conn)
    found = [{"key": json.dumps([printer_id, u, "absente"]), "kind": "absente", "place": u} for u in sorted(u for u in units if u)]
    return [d for d in found if d["key"] not in accepted]


def matches(conn, tray: dict | None) -> list[int]:
    """Bobines en stock qui peuvent être celle de la place : même famille de matière, couleur proche, pas déjà sur une
    imprimante ; la plus proche d'abord, entamée avant neuve. Les translucides en dernier : leur couleur notée ne se compare pas."""
    wanted = family(tray["type"]) if tray and tray["type"] else None
    if wanted is None:
        return []
    in_use, found = {l["code"] for l in all_locations(conn) if is_printer(l["kind"])}, []
    for r in conn.execute("SELECT s.*, m.name AS material, f.color_hex, f.translucent FROM spools s JOIN filaments f ON f.id = s.filament_id"
                          " JOIN materials m ON m.id = f.material_id WHERE s.exit_at IS NULL").fetchall():
        if family(r["material"]) != wanted or r["location"] in in_use:
            continue
        comparable = tray["color"] and not r["translucent"] and _HEX.fullmatch(r["color_hex"] or "")
        gap = color_gap(tray["color"], r["color_hex"]) if comparable else 0
        if gap > COLOR_GAP:
            continue
        status = spool_state(conn, r).status
        if status in ("neuve", "entamee"):
            found.append((bool(r["translucent"]), round(gap), status == "neuve", r["id"]))
    return [i for *_, i in sorted(found)]
