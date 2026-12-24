"""Pendant qu'une bobine est en place : en reste-t-il assez, et est-ce bien celle qui est notée ?

Un doute (place vide, autre matière, couleur très différente) n'est montré qu'après deux lectures de suite :
on peut être en train de changer la bobine. « C'est normal » le fait taire tant que rien ne change à cette place."""
import colorsys
import json
import re

from ..locations import printer_units
from ..routers.spools import spool_out_by_id
from . import print_chips
from .print_job import needed
from .print_places import place_code, printer_places
from .print_trace import noted_settings

ACCEPTED_KEY = "print_doubts_ok"  # paramètre interne : doutes déclarés normaux
MAX_ACCEPTED = 50
# les couleurs saisies dans le logiciel d'impression sont approximatives : seul un écart franc compte
COLOR_GAP = 50
LIGHT_GAP = 40  # deux bleus : écart de clarté accepté (0 à 100)
_FAMILY = re.compile(r"(PCTG|PETG|PET|PLA|ABS|ASA|TPU|TPE|PAHT|PA\d*|NYLON|PC|PVA|BVOH|HIPS|PPS|PPA|PP|PE|EVA|PHA)(?![A-Z])")
_SAME = {"PCTG": "PET", "PETG": "PET", "TPE": "TPU", "PAHT": "PA", "NYLON": "PA"}


def family(material: str | None) -> str | None:
    """Famille de matière : « PLA-CF » -> PLA, « PETG HF » -> PET, « PA6-GF » -> PA ; None si elle n'est pas connue."""
    m = _FAMILY.match((material or "").strip().upper())
    if m is None:
        return None
    name = "PA" if re.fullmatch(r"PA\d*", m[1]) else m[1]
    return _SAME.get(name, name)


def _lab(hex_color: str) -> tuple[float, float, float]:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    xyz = ((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b,
           (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883)
    x, y, z = (t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in xyz)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def color_gap(a: str, b: str) -> float:
    """Écart visible entre deux couleurs #RRGGBB (0 : la même, 100 : noir et blanc)."""
    return sum((x - y) ** 2 for x, y in zip(_lab(a), _lab(b))) ** 0.5


def _is_blue(hex_color: str) -> bool:
    hue, saturation, value = colorsys.rgb_to_hsv(*(int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    return 200 <= hue * 360 <= 245 and saturation >= 0.3 and value >= 0.3


def same_shade(a: str, b: str) -> bool:
    """Deux bleus proches, que `color_gap` dit très différents (le bleu pur d'un écran est à part) ; pas un bleu nuit et un bleu ciel."""
    return _is_blue(a) and _is_blue(b) and abs(_lab(a)[0] - _lab(b)[0]) <= LIGHT_GAP


def _only_a_shade(conn, seen: dict, spool: dict) -> bool:
    """Sans puce, la couleur lue est approximative : deux bleus proches ne disent rien, sauf si une autre bobine y ressemble plus."""
    color = seen["color"][:7]
    if seen.get("chip") or not same_shade(color, spool["color_hex"]):
        return False
    gap = color_gap(color, spool["color_hex"])
    closer = [r["id"] for r in conn.execute("SELECT s.id, f.color_hex, m.name AS material FROM spools s JOIN filaments f ON f.id = s.filament_id"
                                            " JOIN materials m ON m.id = f.material_id WHERE s.id <> ? AND s.exit_at IS NULL", (spool["id"],))
              if family(r["material"]) == family(spool["material"]) and color_gap(color, r["color_hex"]) < gap]
    return not any(spool_out_by_id(conn, i)["status"] in ("neuve", "entamee") for i in closer)


def _kind(conn, place: str, seen: dict, spool: dict | None) -> str | None:
    """Ce qui ne va pas à cette place. Une puce qui en sait plus que la matière et la couleur passe d'abord."""
    if spool and seen.get("empty") is not True and print_chips.owner(conn, seen.get("chip")) not in (None, spool["id"]):
        return "puce"
    kind = _look_kind(place, seen, spool)
    if kind == "couleur" and _only_a_shade(conn, seen, spool):
        return None
    if kind is None and spool and seen.get("chip") and print_chips.owner(conn, seen["chip"]) is None \
            and print_chips.has_chip(conn, spool["id"]):
        return "puce"  # une autre bobine Bambu Lab, jamais vue
    return kind


def _look_kind(place: str, seen: dict, spool: dict | None) -> str | None:
    """D'après la matière et la couleur seulement."""
    external = place.startswith("External")
    if seen.get("empty") is True:
        # support externe : « vide » veut dire qu'aucun filament n'y est réglé, pas qu'il n'y a pas de bobine
        return "vide" if spool and not external else None
    if spool is None:
        return None  # la place montre déjà ce que l'imprimante y voit
    if seen.get("unknown") is True:
        return None
    there, noted = family(seen.get("type")), family(spool["material"])
    if there and noted and there != noted:
        return "matiere"
    color = str(seen.get("color") or "")
    if there and re.fullmatch(r"#[0-9A-Fa-f]{6}([Ff]{2})?", color) and (seen.get("colors") or 1) == 1 \
            and not spool["translucent"] and re.fullmatch(r"#[0-9A-Fa-f]{6}", spool["color_hex"] or "") \
            and color_gap(color[:7], spool["color_hex"]) > COLOR_GAP:
        return "couleur"
    return None


def looks_like(conn, code: str, place: str, seen: dict, spool: dict) -> bool:
    """Matière connue, et rien ne dit que c'est une autre bobine, ou « C'est normal » l'a fait taire."""
    kind = _look_kind(place, seen, spool)
    return family(seen.get("type")) is not None and (kind is None or _key(code, kind, seen, spool) in accepted_doubts(conn))


def _key(code: str, kind: str | None, seen: dict, spool: dict | None) -> str:
    what = [seen.get("chip")] if kind == "puce" else [seen.get("type"), seen.get("color")]
    return json.dumps([code, kind, spool and spool["id"], *what])


def doubts(conn, printer_id: int, reading: dict) -> list[dict]:
    """Places où l'imprimante voit autre chose que Filothèque : [{ key, kind, code, place, … }], sans ceux déclarés normaux."""
    if not reading["loaded"]:
        return []
    names = printer_places(conn, printer_id)
    in_place = {r["location"]: r["id"] for r in conn.execute("SELECT id, location FROM spools") if r["location"] in names}
    accepted = accepted_doubts(conn)
    out = []
    for place, seen in reading["loaded"].items():
        code = place_code(conn, printer_id, place)
        if code is None:
            continue
        spool = spool_out_by_id(conn, in_place[code]) if code in in_place else None
        kind = _kind(conn, place, seen, spool)
        key = _key(code, kind, seen, spool)
        if kind and key not in accepted:
            known = print_chips.owner(conn, seen.get("chip")) if kind == "puce" else None
            out.append({"key": key, "kind": kind, "code": code, "place": names[code], "seen_type": seen.get("type"),
                        "seen_color": str(seen.get("color") or "")[:7] or None,
                        "noted_color": spool and spool["color_hex"], "filament_id": spool and spool["filament_id"], "chip": bool(seen.get("chip")),
                        "spool_id": spool and spool["id"], "label": spool and spool["label"],
                        "recognised": known and spool_out_by_id(conn, known)["label"]})
    return out


def doubtful_places(conn, keys: set[str]) -> set[str]:
    """Emplacements de doutes vus pendant l'impression, sans ceux déclarés normaux depuis."""
    accepted = accepted_doubts(conn)
    return {json.loads(k)[0] for k in keys if k not in accepted}


def accepted_doubts(conn) -> list[str]:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (ACCEPTED_KEY,)).fetchone()
    try:
        value = json.loads(row["value"]) if row else []
    except ValueError:
        value = []
    return value if isinstance(value, list) else []


def _chip_doubt(key: str) -> tuple[int, str] | None:
    """(bobine notée, puce lue) d'un doute sur une puce."""
    try:
        doubt = json.loads(key)
    except ValueError:
        return None
    if isinstance(doubt, list) and len(doubt) == 4 and doubt[1] == "puce" and isinstance(doubt[2], int) and isinstance(doubt[3], str):
        return doubt[2], doubt[3]
    return None


def accept(conn, key: str) -> None:
    """« C'est normal ». Pour une puce, « C'est bien elle » : elle est celle de la bobine notée."""
    keys = [k for k in accepted_doubts(conn) if k != key]
    doubt = _chip_doubt(key)
    if doubt and conn.execute("SELECT 1 FROM spools WHERE id = ?", (doubt[0],)).fetchone():
        print_chips.link(conn, doubt[1], doubt[0])
        # une réponse d'avant sur cette bobine ou cette puce ne vaut plus : le même désaccord doit pouvoir revenir
        keys = [k for k in keys if not (old := _chip_doubt(k)) or old[0] != doubt[0] and old[1] != doubt[1]]
    keys.append(key)
    conn.execute("INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                 (ACCEPTED_KEY, json.dumps(keys[-MAX_ACCEPTED:])))


def uses(conn, printer_id: int, job: dict, loaded: dict | None = None) -> list[dict]:
    """Ce que l'impression en cours utilise : [{ place, spool_id, label, color_hex, translucent, remaining_g, grams, k, k_noted }].
    grams : prévus pour toute l'impression, ou None ; bobine None si aucune n'est notée à cette place.
    k : valeur de l'imprimante si elle la donne (`loaded`, lecture de ses places), sinon celle notée dans l'application ;
    None sans `loaded`."""
    names = printer_places(conn, printer_id)
    in_place = {r["location"]: r["id"] for r in conn.execute("SELECT id, location FROM spools") if r["location"] in names}
    # place inconnue : sûr seulement s'il n'y a qu'une bobine
    only = next(iter(in_place)) if len(in_place) == 1 else None
    planned = needed(job, bool(printer_units(conn, printer_id))) or ({job["active"]: None} if job["active"] or len(names) == 1 else {})
    out = []
    for place, grams in planned.items():
        code = place_code(conn, printer_id, place) if place else only
        if code is None:
            continue
        spool = spool_out_by_id(conn, in_place[code]) if code in in_place else {}
        given = ((loaded or {}).get(place) or {}).get("k")
        k = given or (noted_settings(conn, spool.get("filament_id")).get("k_factor") if loaded is not None else None)
        out.append({"k": k, "k_noted": bool(k and not given), "place": names[code], "spool_id": spool.get("id"), "grams": grams and int(grams + 0.5),
                    **{k: spool.get(k) for k in ("label", "color_hex", "translucent", "remaining_g")}})
    return out


def shortages(conn, printer_id: int, job: dict) -> list[dict]:
    """Bobines où il reste moins que ce que l'impression demande : [{ place, spool_id, label, grams, remaining_g }]."""
    out = []
    for u in uses(conn, printer_id, job):
        if u["spool_id"] is None or not u["grams"]:
            continue
        # déjà imprimés, pas encore validés : ils ne sont plus sur la bobine
        waiting = conn.execute("SELECT COALESCE(SUM(l.grams), 0) FROM print_lines l JOIN prints p ON p.id = l.print_id"
                               " WHERE p.status = 'attente' AND l.spool_id = ?", (u["spool_id"],)).fetchone()[0]
        left = max(0, u["remaining_g"] - waiting)
        if u["grams"] > left:
            out.append({**{k: u[k] for k in ("place", "spool_id", "label", "grams")}, "remaining_g": left})
    return out
