"""Emplacements : places d'AMS, supports externes, « Stock » et emplacements de stock, selon la configuration.

Codes stables stockés dans spools.location : AMS<n>-<k> (unité n, place k), EXT / EXT2, STOCK, STO-<id>,
COMMANDE (bobines commandées, pas encore arrivées : hors du stock).
Le nom affiché vient de la configuration : renommer ne touche jamais aux bobines.
"""
import sqlite3

from .errors import Conflict

STOCK = "STOCK"
ORDERED = "COMMANDE"
ORDERED_LABEL = "Commandé"
PRINTER_KINDS = ("ams", "external")
EXTERNAL_CODES = ("EXT", "EXT2")
MAX_LISTED = 10

# Configuration par défaut (identique à la fin de schema.sql) : utilisée pour une sauvegarde d'avant la
# version 3, qui n'a ni unités d'AMS ni emplacements de stock.
DEFAULT_TABLES = {
    "ams_units": [{"number": 1, "name": "AMS 1", "slots": 4}, {"number": 2, "name": "AMS 2", "slots": 4}],
    "storage_locations": [],
}
DEFAULT_SETTINGS = {"external_slots": "1", "stock_name": "Stock"}


def installation_settings(conn: sqlite3.Connection) -> dict:
    kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    return {"external_slots": int(kv.get("external_slots", "1")), "stock_name": kv.get("stock_name", "Stock")}


def external_codes(count: int) -> list[str]:
    return list(EXTERNAL_CODES[:count])


def unit_codes(number: int, slots: int) -> list[str]:
    return [f"AMS{number}-{k}" for k in range(1, slots + 1)]


def all_locations(conn: sqlite3.Connection) -> list[dict]:
    """Emplacements dans l'ordre d'affichage : AMS à 4 places (ordre de création), AMS à 1 place,
    supports externes, « Stock », emplacements de stock par nom, « Commandé »."""
    out: list[dict] = []
    units = conn.execute("SELECT * FROM ams_units ORDER BY slots DESC, id").fetchall()
    for u in units:
        for k, code in enumerate(unit_codes(u["number"], u["slots"]), start=1):
            label = f"{u['name']} · {k}" if u["slots"] > 1 else u["name"]
            out.append({"code": code, "label": label, "kind": "ams", "unit_name": u["name"]})
    cfg = installation_settings(conn)
    for i, code in enumerate(external_codes(cfg["external_slots"]), start=1):
        out.append({"code": code, "label": "Externe" if i == 1 else f"Externe {i}", "kind": "external",
                    "unit_name": None})
    out.append({"code": STOCK, "label": cfg["stock_name"], "kind": "stock", "unit_name": None})
    storage = conn.execute("SELECT * FROM storage_locations").fetchall()
    for s in sorted(storage, key=lambda r: r["name"].casefold()):
        out.append({"code": f"STO-{s['id']}", "label": s["name"], "kind": "storage", "unit_name": None})
    out.append({"code": ORDERED, "label": ORDERED_LABEL, "kind": "ordered", "unit_name": None})
    return out


def location_kind(conn: sqlite3.Connection, code: str) -> str | None:
    """Type de l'emplacement (ams, external, stock, storage, ordered) ; None s'il n'existe pas dans la configuration."""
    return next((l["kind"] for l in all_locations(conn) if l["code"] == code), None)


def is_printer(kind: str | None) -> bool:
    """Place d'imprimante (AMS ou support externe) : une bobine au plus, jamais une bobine terminée."""
    return kind in PRINTER_KINDS


def refuse_if_occupied(conn: sqlite3.Connection, codes: list[str], name: str) -> None:
    """Refus (409) « Impossible : N bobines dans <nom> (n° a, b, …) » si une bobine est à l'un des codes."""
    if not codes:
        return
    ids = [r[0] for r in conn.execute(
        f"SELECT id FROM spools WHERE location IN ({', '.join('?' * len(codes))}) ORDER BY id", codes)]
    if ids:
        listed = ", ".join(str(i) for i in ids[:MAX_LISTED]) + (", …" if len(ids) > MAX_LISTED else "")
        raise Conflict(f"Impossible : {len(ids)} bobine{'s' if len(ids) > 1 else ''} dans {name} (n° {listed})")


def check_storage_name(conn, name: str, own_id: int | None = None) -> None:
    """Nom unique sans casse parmi les emplacements de stock et « Stock » (own_id = 0 : c'est « Stock »)."""
    stock_name = installation_settings(conn)["stock_name"]
    if ORDERED_LABEL.casefold() == name.casefold():
        raise Conflict(f"L'emplacement « {ORDERED_LABEL} » existe déjà")
    if own_id != 0 and stock_name.casefold() == name.casefold():
        raise Conflict(f"L'emplacement « {stock_name} » existe déjà")
    for r in conn.execute("SELECT id, name FROM storage_locations"):
        if r["id"] != own_id and r["name"].casefold() == name.casefold():
            raise Conflict(f"L'emplacement « {r['name']} » existe déjà")
