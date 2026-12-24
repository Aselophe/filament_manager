"""Place nommée par l'imprimante (« AMS 2 Tray 3 », « External Spool ») -> emplacement de cette imprimante dans Filothèque."""
import re

from ..locations import all_locations, external_codes, is_printer, printer_units


def printer_places(conn, printer_id: int) -> dict[str, str]:
    """{ code : nom affiché } des places de l'imprimante."""
    return {l["code"]: l["label"] for l in all_locations(conn) if is_printer(l["kind"]) and l["printer_id"] == printer_id}


def _parse(place: str) -> tuple[str, int, int] | None:
    if m := re.fullmatch(r"External Spool(?: (\d+))?", place):
        return "external", int(m[1] or 1), 1
    if m := re.fullmatch(r"AMS (\d+) Tray (\d+)", place):
        return "ams4", int(m[1]), int(m[2])
    if m := re.fullmatch(r"AMS HT (\d+)", place):
        return "ams1", int(m[1]), 1
    return None


def place_code(conn, printer_id: int, place: str) -> str | None:
    """Emplacement de la place ; None si l'imprimante déclarée ne l'a pas. « AMS 2 Tray 3 » : place 3 de son deuxième AMS à
    4 places ; « AMS HT 1 » : son premier AMS à 1 place."""
    parsed = _parse(place)
    if parsed is None:
        return None
    kind, nth, slot = parsed
    if kind == "external":
        codes = external_codes(conn, printer_id)
    else:
        slots = 4 if kind == "ams4" else 1
        numbers = sorted(u["number"] for u in printer_units(conn, printer_id) if u["slots"] == slots)
        codes = [f"AMS{n}-{slot}" for n in numbers] if 1 <= slot <= slots else []
    return codes[nth - 1] if 1 <= nth <= len(codes) else None


def unit_name(place: str) -> str | None:
    """« AMS 2 Tray 3 » -> « AMS 2 » ; None pour un support externe ou une place inconnue."""
    m = re.fullmatch(r"(AMS \d+) Tray \d+|(AMS HT \d+)", place)
    return m and (m[1] or m[2])


def place_name(place: str) -> str:
    """Nom lisible d'une place que l'imprimante déclarée n'a pas."""
    parsed = _parse(place)
    if parsed is None:
        return place
    kind, nth, slot = parsed
    if kind == "external":
        return "Externe" if nth == 1 else f"Externe {nth}"
    return f"AMS {nth} · {slot}" if kind == "ams4" else place
