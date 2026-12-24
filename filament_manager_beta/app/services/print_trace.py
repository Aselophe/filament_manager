"""Réglages gardés avec chaque impression, pour comparer des essais : ils ne changent plus quand ceux du filament changent.

Deux sources :
- l'imprimante (ha-bambulab), relevée pendant l'impression : { nozzles: [{ side, temp, mm }], bed, chamber, chamber_set, speed,
  speed_pct, layers, minutes }. La vitesse est la plus élevée (Home Assistant ne donne que le mode et son pourcentage, pas de mm/s). La
  température est celle réglée le plus longtemps : la première couche, une pause ou la fin, où tout
  refroidit, ne la changent pas ;
- les réglages notés dans l'application pour chaque filament et la buse montée, copiés à la fin, avec la valeur K de
  l'imprimante quand elle la donne : { k, noted }."""
import json
from datetime import datetime, timezone

from ..routers.lines import SETTING_COLS, _upsert, settings_list
from .print_figures import SPEEDS

NOTED = [c for c in SETTING_COLS if c != "note"]
MAX_MINUTES = 60 * 24 * 30  # plus long : une heure de début fausse


def _mounted(conn):
    return conn.execute("SELECT id FROM nozzles WHERE mounted = 1 ORDER BY id").fetchone()


def noted_settings(conn, filament_id: int | None) -> dict:
    """Réglages notés pour cette référence avec la buse montée, sans les valeurs vides."""
    nozzle = _mounted(conn)
    if nozzle is None or filament_id is None:
        return {}
    found = next((s for s in settings_list(conn, filament_id) if s["nozzle_id"] == nozzle["id"]), {})
    return {c: found[c] for c in NOTED if found.get(c) is not None}


# ---------- Pendant l'impression ----------

def sample(held: dict | None, now: dict) -> dict:
    """Ajoute une lecture à ce qui a été vu depuis le début : { nom : { valeur : nombre de lectures } }."""
    held = {k: dict(v) for k, v in (held or {}).items()}
    if now["status"] != "printing":
        return held

    def add(name: str, value) -> None:
        if value is not None:
            counts = held.setdefault(name, {})
            counts[str(value)] = counts.get(str(value), 0) + 1  # texte : gardé dans un fichier JSON

    f = now.get("figures")
    # chauffe, mise à niveau du plateau : l'impression n'a pas commencé
    if f and (f["layer"] is None or f["layer"][0]):
        temps, side = f["temps"], f.get("side")
        # deux buses : celle qui n'imprime pas attend souvent plus froide
        nozzle = side if side in temps else "nozzle"
        add(nozzle, (temps.get(nozzle) or [None, None])[1])
        add(f"{nozzle}_mm", (f.get("mm") or {}).get(nozzle))
        add("bed", (temps.get("bed") or [None, None])[1])
        for name, value in zip(("chamber_seen", "chamber"), temps.get("chamber") or ()):
            add(name, value)
        add("speed", f["speed"])
        add("speed_pct", f.get("speed_pct"))
        add("layers", (f["layer"] or [0, 0])[1] or None)
    for place, tray in now["loaded"].items():
        add(f"k {place}", tray.get("k"))
    return held


def _most(held: dict, name: str) -> str | None:
    counts = held.get(name)
    return max(counts, key=counts.get) if counts else None


def _number(held: dict, name: str) -> float | int | None:
    value = _most(held, name)
    return None if value is None else int(value) if value.isdecimal() else float(value)


def _median(counts: dict) -> int | None:
    values = sorted(int(v) for v, n in counts.items() for _ in range(n))
    return values[(len(values) - 1) // 2] if values else None


def _minutes(start: str | None) -> int | None:
    """Durée jusqu'à maintenant, pauses comprises."""
    try:
        minutes = round((datetime.now(timezone.utc) - datetime.fromisoformat(start)).total_seconds() / 60)
    except (TypeError, ValueError):  # inconnue, ou heure sans fuseau
        return None
    return minutes if 0 < minutes < MAX_MINUTES else None


def conditions(held: dict, start: str | None) -> dict:
    """Ce que l'imprimante a utilisé ; `start` : début, ou None si la fin n'a pas été vue à temps. Seulement la
    durée si elle n'en dit rien."""
    nozzles = [{"side": None if n == "nozzle" else n, "temp": _number(held, n), "mm": _number(held, f"{n}_mm")}
               for n in ("left", "right", "nozzle") if n in held]
    chamber = _number(held, "chamber")
    out = {"nozzles": nozzles, "bed": _number(held, "bed"), "chamber": chamber or _median(held.get("chamber_seen", {})),
           "chamber_set": chamber is not None, "speed": max(held.get("speed", {}), key=SPEEDS.index, default=None),
           "speed_pct": max(map(int, held.get("speed_pct", {})), default=None), "layers": _number(held, "layers")}
    return {**(out if any(out.values()) else {}), "minutes": _minutes(start)}


def given_k(held: dict, place: str) -> float | None:
    return _number(held, f"k {place}")


# ---------- Enregistrer et relire ----------

def save_conditions(conn, print_id: int, values: dict) -> None:
    conn.execute("INSERT INTO print_conditions(print_id, data) VALUES (?, ?)", (print_id, json.dumps(values)))


def save_settings(conn, line_id: int, spool_id: int | None, k: float | None = None) -> None:
    """Copie les réglages notés aujourd'hui pour cette bobine ; remplace ceux de la ligne."""
    spool = conn.execute("SELECT filament_id FROM spools WHERE id = ?", (spool_id,)).fetchone()
    noted = noted_settings(conn, spool and spool["filament_id"])
    _write(conn, line_id, {"k": k, "noted": noted})


def _write(conn, line_id: int, data: dict) -> None:
    conn.execute("DELETE FROM print_line_settings WHERE line_id = ?", (line_id,))
    if data["k"] or data["noted"]:
        conn.execute("INSERT INTO print_line_settings(line_id, data) VALUES (?, ?)", (line_id, json.dumps(data)))


def note_k(conn, filament_id: int, k: float) -> bool:
    """Note la valeur K de ce filament avec la buse montée, sans toucher à ses autres réglages ; faux si aucune ne l'est."""
    nozzle = _mounted(conn)
    if nozzle is None:
        return False
    own = next((s["own_values"] for s in settings_list(conn, filament_id) if s["nozzle_id"] == nozzle["id"]), None)
    _upsert(conn, "print_settings", {"filament_id": filament_id, "nozzle_id": nozzle["id"]}, {**(own or {}), "k_factor": k}, SETTING_COLS)
    return True


def note_line_k(conn, line, k: float) -> None:
    """Note la valeur K avec une impression passée, et pour son filament s'il n'en a pas et si c'était la même buse."""
    data = line_settings(conn, line["id"]) or {"k": None, "noted": {}}
    _write(conn, line["id"], {**data, "noted": {**data["noted"], "k_factor": k}})
    spool = conn.execute("SELECT filament_id FROM spools WHERE id = ?", (line["spool_id"],)).fetchone()
    sizes = {n["mm"] for n in (print_conditions(conn, line["print_id"]) or {}).get("nozzles", []) if n.get("mm")}
    mounted = conn.execute("SELECT diameter_mm FROM nozzles WHERE mounted = 1 ORDER BY id").fetchone()
    if sizes and mounted and mounted[0] not in sizes:
        return
    if spool and not noted_settings(conn, spool["filament_id"]).get("k_factor"):
        note_k(conn, spool["filament_id"], k)


def spool_replaced(conn, line_id: int, before: int | None, after: int, again: bool) -> None:
    """Une autre bobine a servi que celle de la ligne : ses réglages notés, si c'est encore le moment de l'impression
    (`again`), sinon aucun. Rien ne change pour le même filament. La valeur K de l'imprimante reste."""
    filaments = {r[0] for r in conn.execute("SELECT filament_id FROM spools WHERE id IN (?, ?)", (before, after))}
    if before is not None and len(filaments) == 1:
        return
    k = (line_settings(conn, line_id) or {}).get("k")
    if again:
        save_settings(conn, line_id, after, k)
    else:
        _write(conn, line_id, {"k": k, "noted": {}})


def _read(row) -> dict | None:
    try:
        data = json.loads(row["data"]) if row else None
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def times(p, used: dict | None) -> dict:
    """{ start: début, à l'heure d'ici, minutes: durée } d'une impression suivie ; `used` : voir print_conditions. Avant la
    version 17, la durée va du début à la fin notée."""
    try:
        # avec leur fuseau : une nuit de changement d'heure compte juste
        began, ended = datetime.fromisoformat(p["started_at"]).astimezone(), datetime.fromisoformat(p["ended_at"]).astimezone()
    except (TypeError, ValueError, OverflowError):  # notée à la main, ou début inconnu
        return {"start": None, "minutes": None}
    minutes = round((ended - began).total_seconds() / 60)
    if used and used.get("minutes"):
        minutes = used["minutes"]
    elif minutes < 0:  # Home Assistant n'avait que l'heure de fin
        return {"start": None, "minutes": None}
    elif used or p["reason"] == "fin_non_vue" or not 0 < minutes < MAX_MINUTES:
        minutes = None
    return {"start": began.replace(tzinfo=None, microsecond=0).isoformat(), "minutes": minutes}


def shown(used: dict | None) -> dict | None:
    """Ce que l'imprimante a utilisé ; None si seule la durée est gardée."""
    return used if used and "nozzles" in used else None


def print_conditions(conn, print_id: int) -> dict | None:
    return _read(conn.execute("SELECT data FROM print_conditions WHERE print_id = ?", (print_id,)).fetchone())


def line_settings(conn, line_id: int) -> dict | None:
    return _read(conn.execute("SELECT data FROM print_line_settings WHERE line_id = ?", (line_id,)).fetchone())
