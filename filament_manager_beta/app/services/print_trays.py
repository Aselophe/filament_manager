"""Ce que l'imprimante voit dans chacune de ses places (matière, couleur, reste, puce), et les bobines du stock qui y ressemblent."""
import json
import re

from ..locations import all_locations, is_printer
from ..routers._common import spool_state
from ..routers.spools import place_spool, spool_out_by_id
from . import print_chips
from .print_checks import COLOR_GAP, accepted_doubts, color_gap, family, looks_like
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
    """{ emplacement : ce qui y est vu }, sans les places dont l'imprimante ne dit rien. `known` : la puce est celle de la bobine
    notée à cette place."""
    out, noted = {}, _noted(conn)
    for place, seen in reading["loaded"].items():
        code, tray = place_code(conn, printer_id, place), _tray(seen)
        # support externe : « vide » veut dire qu'aucun filament n'y est réglé, pas qu'il n'y a pas de bobine
        silent = tray["type"] is None if place.startswith("External") else seen.get("empty") is None and tray["type"] is None
        if code and not silent:
            known = code in noted and print_chips.owner(conn, seen.get("chip")) == noted[code]
            out[code] = tray | ({"known": True} if known else {})
    return out


def _noted(conn) -> dict[str, int]:
    """{ place d'imprimante : bobine notée }"""
    places = {l["code"] for l in all_locations(conn) if is_printer(l["kind"])}
    return {r["location"]: r["id"] for r in conn.execute("SELECT id, location FROM spools") if r["location"] in places}


def chips(conn, printer_id: int, reading: dict) -> dict[str, str | None]:
    """{ emplacement : puce lue, None si la place est vide ou la bobine sans puce }"""
    return {code: None if seen.get("empty") is True else seen.get("chip")
            for place, seen in reading["loaded"].items() if (code := place_code(conn, printer_id, place))}


def is_bambu(brand: str) -> bool:
    return "bambu" in brand.lower()


def settle(conn, printer_id: int, reading: dict, before: dict[str, dict]) -> dict[str, dict]:
    """Note chaque bobine reconnue à la place où elle vient d'apparaître, et retient les puces nouvelles.
    `before` : ce que cette fonction a rendu la fois d'avant, { emplacement : { chip, spool (bobine notée), gone (puce pas lue la
    dernière fois) } }. Une puce qui n'a pas bougé ne déplace rien : un choix fait à la main depuis est gardé."""
    seen = chips(conn, printer_id, reading)
    last = {code: b["chip"] for code, b in before.items()}
    for code, chip in seen.items():
        spool_id = print_chips.owner(conn, chip) if chip and last.get(code) != chip else None
        if spool_id is not None and _noted(conn).get(code) != spool_id and _in_stock(conn, spool_id):
            place_spool(conn, spool_id, code)
    noted = _noted(conn)
    for place, tray in reading["loaded"].items():
        code = place_code(conn, printer_id, place)
        chip = seen.get(code)
        # la même puce et la même bobine notée, deux fois de suite : on était peut-être en train de changer la bobine
        if not chip or code not in noted or (before.get(code) or {}) != {"chip": chip, "spool": noted[code], "gone": False} \
                or print_chips.owner(conn, chip) is not None or print_chips.has_chip(conn, noted[code]):
            continue
        spool = spool_out_by_id(conn, noted[code])
        if is_bambu(spool["brand"]) and looks_like(conn, code, place, tray, spool):
            print_chips.link(conn, chip, spool["id"])
    # imprimante éteinte : on garde ce qu'on savait ; puce pas lue une seule fois : peut-être un raté de l'AMS
    kept = {code: b for code, b in before.items() if code not in seen}
    for code, chip in seen.items():
        if chip:
            kept[code] = {"chip": chip, "spool": noted.get(code), "gone": False}
        elif code in before and not before[code]["gone"]:
            kept[code] = {**before[code], "gone": True}
    return kept


def _in_stock(conn, spool_id: int) -> bool:
    return conn.execute("SELECT 1 FROM spools WHERE id = ? AND exit_at IS NULL", (spool_id,)).fetchone() is not None \
        and spool_out_by_id(conn, spool_id)["remaining_g"] > 0


def undeclared(conn, printer_id: int, reading: dict) -> list[dict]:
    """AMS où l'imprimante voit une bobine, et que l'installation n'a pas ; même forme que les doutes (print_checks), qu'on
    peut aussi faire taire."""
    units = {unit_name(place) for place, seen in reading["loaded"].items()
             if seen.get("empty") is False and place_code(conn, printer_id, place) is None}
    accepted = accepted_doubts(conn)
    found = [{"key": json.dumps([printer_id, u, "absente"]), "kind": "absente", "place": u} for u in sorted(u for u in units if u)]
    return [d for d in found if d["key"] not in accepted]


def matches(conn, tray: dict | None, chip: str | None = None) -> list[int]:
    """Bobines en stock qui peuvent être celle de la place : même famille de matière, couleur proche, pas déjà sur une
    imprimante ; la plus proche d'abord, entamée avant neuve. Les translucides en dernier : leur couleur notée ne se compare pas.
    `chip` : puce lue ; la bobine reconnue passe en tête, celles qui ont une autre puce sont laissées de côté."""
    spool_id = print_chips.owner(conn, chip)
    first = [spool_id] if spool_id is not None and _in_stock(conn, spool_id) else []
    return first + [i for i in _alike(conn, tray, chip) if i not in first]


def _alike(conn, tray: dict | None, chip: str | None) -> list[int]:
    wanted = family(tray["type"]) if tray and tray["type"] else None
    if wanted is None:
        return []
    in_use, found = {l["code"] for l in all_locations(conn) if is_printer(l["kind"])}, []
    for r in conn.execute("SELECT s.*, m.name AS material, b.name AS brand, f.color_hex, f.translucent FROM spools s"
                          " JOIN filaments f ON f.id = s.filament_id JOIN brands b ON b.id = f.brand_id"
                          " JOIN materials m ON m.id = f.material_id WHERE s.exit_at IS NULL").fetchall():
        if family(r["material"]) != wanted or r["location"] in in_use or chip and print_chips.has_chip(conn, r["id"]):
            continue
        comparable = tray["color"] and not r["translucent"] and _HEX.fullmatch(r["color_hex"] or "")
        gap = color_gap(tray["color"], r["color_hex"]) if comparable else 0
        if gap > COLOR_GAP:
            continue
        status = spool_state(conn, r).status
        if status in ("neuve", "entamee"):
            found.append((bool(chip) and not is_bambu(r["brand"]), bool(r["translucent"]), round(gap), status == "neuve", r["id"]))
    return [i for *_, i in sorted(found)]
