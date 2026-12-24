"""Emplacements : places d'AMS, supports externes, « Stock » et emplacements de stock, selon la configuration.

Codes stables stockés dans spools.location : AMS<n>-<k> (unité n, place k), EXT / EXT2…, STOCK, STO-<id>,
COMMANDE (bobines commandées, pas encore arrivées : hors du stock).
Le nom affiché vient de la configuration : renommer ne touche jamais aux bobines.
"""
import sqlite3

from .errors import Conflict

STOCK = "STOCK"
ORDERED = "COMMANDE"
ORDERED_LABEL = "Commandé"
PRINTER_KINDS = ("ams", "external")
NORMAL_EXTERNAL_MAX = 2  # supports externes que connaissent les versions sans imprimantes (0.7.2 et avant)
MAX_LISTED = 10

# Configuration par défaut (identique à la fin de schema.sql) : utilisée pour une sauvegarde d'avant la
# version 3, qui n'a ni unités d'AMS ni emplacements de stock.
DEFAULT_TABLES = {
    "ams_units": [{"number": 1, "name": "AMS 1", "slots": 4}, {"number": 2, "name": "AMS 2", "slots": 4}],
    "storage_locations": [],
}
DEFAULT_SETTINGS = {"external_slots": "1", "stock_name": "Stock"}


def installation_settings(conn: sqlite3.Connection) -> dict:
    """external_slots : bobines posées sur la première imprimante, 2 au plus (anciens clients ; voir routers/printers)."""
    kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    first = conn.execute("SELECT MIN(id) FROM printers").fetchone()[0]
    return {"external_slots": min(NORMAL_EXTERNAL_MAX, len(external_codes(conn, first))), "stock_name": kv.get("stock_name", "Stock")}


def _external_number(code: str) -> int:
    return int(code[3:] or 1)


def external_codes(conn: sqlite3.Connection, printer_id: int) -> list[str]:
    """Places « bobine posée sur l'imprimante », dans l'ordre."""
    return sorted((r[0] for r in conn.execute(
        "SELECT code FROM printer_places WHERE printer_id = ? AND code LIKE 'EXT%'", (printer_id,))), key=_external_number)


def printer_units(conn: sqlite3.Connection, printer_id: int) -> list[sqlite3.Row]:
    """AMS de l'imprimante : ceux à 4 places d'abord, puis par ordre de création."""
    return conn.execute("SELECT u.* FROM ams_units u JOIN printer_places p ON p.code = 'AMS' || u.number"
                        " WHERE p.printer_id = ? ORDER BY u.slots DESC, u.id", (printer_id,)).fetchall()


def unit_codes(number: int, slots: int) -> list[str]:
    return [f"AMS{number}-{k}" for k in range(1, slots + 1)]


def external_label(name: str, k: int, count: int, has_ams: bool, alone: bool) -> str:
    """Nom de la k-ième bobine posée sur l'imprimante. Sans AMS, c'est l'imprimante elle-même ; `alone` : seule imprimante."""
    if not has_ams:
        return name if count == 1 else f"{name} · {k}"
    base = "Externe" if alone else f"{name} · Externe"
    return base if k == 1 else f"{base} {k}"


def all_locations(conn: sqlite3.Connection) -> list[dict]:
    """Emplacements dans l'ordre d'affichage : par imprimante, AMS à 4 places (ordre de création), AMS à 1 place, puis
    bobines posées dessus ; ensuite « Stock », emplacements de stock par nom, « Commandé »."""
    out: list[dict] = []
    printers = conn.execute("SELECT id, name FROM printers ORDER BY id").fetchall()
    for p in printers:
        owner = {"printer_id": p["id"], "printer": p["name"]}
        units, codes = printer_units(conn, p["id"]), external_codes(conn, p["id"])
        for u in units:
            for k, code in enumerate(unit_codes(u["number"], u["slots"]), start=1):
                label = f"{u['name']} · {k}" if u["slots"] > 1 else u["name"]
                out.append({"code": code, "label": label, "kind": "ams", "unit_name": u["name"], **owner})
        for k, code in enumerate(codes, start=1):
            out.append({"code": code, "label": external_label(p["name"], k, len(codes), bool(units), len(printers) == 1),
                        "kind": "external", "unit_name": None, **owner})
    cfg = installation_settings(conn)
    out.append({"code": STOCK, "label": cfg["stock_name"], "kind": "stock", "unit_name": None})
    storage = conn.execute("SELECT * FROM storage_locations").fetchall()
    for s in sorted(storage, key=lambda r: r["name"].casefold()):
        out.append({"code": f"STO-{s['id']}", "label": s["name"], "kind": "storage", "unit_name": None})
    out.append({"code": ORDERED, "label": ORDERED_LABEL, "kind": "ordered", "unit_name": None})
    return out


def place_sections(conn: sqlite3.Connection) -> list[dict]:
    """Places d'imprimante groupées pour l'accueil : [{ title, places }]. Une section par AMS, une pour les bobines posées sur
    chaque imprimante ; les imprimantes à une seule bobine partagent la dernière."""
    places = [l for l in all_locations(conn) if is_printer(l["kind"])]
    names = {l["printer_id"]: l["printer"] for l in places}
    several = conn.execute("SELECT COUNT(*) FROM printers").fetchone()[0] > 1
    sections, single = [], []
    for printer_id, name in names.items():
        own = [l for l in places if l["printer_id"] == printer_id]
        if len(own) == 1 and own[0]["kind"] == "external":
            single += own
            continue
        prefix = f"{name} · " if several else ""
        for unit in dict.fromkeys(l["unit_name"] for l in own if l["kind"] == "ams"):
            sections.append({"title": prefix + unit, "places": [l for l in own if l["unit_name"] == unit]})
        external = [l for l in own if l["kind"] == "external"]
        if external:
            title = name if len(external) == len(own) else f"{name} · Externe" if several else "Supports externes"
            sections.append({"title": title, "places": external})
    if single:
        sections.append({"title": "Sur l'imprimante" if len(single) == 1 else "Sur les imprimantes", "places": single})
    return sections


def location_kind(conn: sqlite3.Connection, code: str) -> str | None:
    """Type de l'emplacement (ams, external, stock, storage, ordered) ; None s'il n'existe pas dans la configuration."""
    return next((l["kind"] for l in all_locations(conn) if l["code"] == code), None)


def is_printer(kind: str | None) -> bool:
    """Place d'imprimante (AMS ou support externe) : une bobine au plus, jamais une bobine terminée."""
    return kind in PRINTER_KINDS


def set_external_count(conn: sqlite3.Connection, printer_id: int, count: int) -> None:
    """Nombre de bobines posées sur l'imprimante : premiers numéros libres ajoutés, derniers retirés (refus si occupés)."""
    codes = external_codes(conn, printer_id)
    labels = {l["code"]: l["label"] for l in all_locations(conn)}
    for code in codes[count:]:
        refuse_if_occupied(conn, [code], labels[code])
        conn.execute("DELETE FROM printer_places WHERE code = ?", (code,))
    used = {r[0] for r in conn.execute("SELECT code FROM printer_places WHERE code LIKE 'EXT%'")}
    n = 0
    for _ in range(count - len(codes)):
        n = next(i for i in range(n + 1, n + len(used) + 2) if ("EXT" if i == 1 else f"EXT{i}") not in used)
        conn.execute("INSERT INTO printer_places(code, printer_id) VALUES (?, ?)", ("EXT" if n == 1 else f"EXT{n}", printer_id))
    sync_external_setting(conn)


def sync_external_setting(conn: sqlite3.Connection) -> None:
    """Nombre lu par les versions sans imprimantes (0.7.2 et avant) : une sauvegarde y retrouve ses places."""
    numbers = [_external_number(r[0]) for r in conn.execute("SELECT code FROM printer_places WHERE code LIKE 'EXT%'")]
    conn.execute("INSERT INTO settings(key, value) VALUES ('external_slots', ?)"
                 " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (str(min(NORMAL_EXTERNAL_MAX, max(numbers, default=0))),))


def beyond_normal(code: str) -> bool:
    """Place que les versions sans imprimantes ne connaissent pas (troisième bobine posée sur une imprimante, et suivantes)."""
    return code.startswith("EXT") and _external_number(code) > NORMAL_EXTERNAL_MAX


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
