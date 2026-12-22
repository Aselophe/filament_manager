"""Fin d'impression : grammes proposés par bobine, d'après l'imprimante suivie dans Home Assistant (facultatif).

L'intégration ha-bambulab, si elle est installée, donne à Home Assistant l'état de l'imprimante, l'avancement et le
poids prévu, en général par place d'AMS. Choix `print_watch` (Paramètres > Fin d'impression) : « off », ou l'appareil
Home Assistant à suivre. Rien n'est retiré ici : une proposition est enregistrée (tables finished_*), validée ou
ignorée sur l'accueil.

L'impression en cours est gardée dans un fichier, hors de la base : elle survit à un redémarrage du module, sans
revenir avec une sauvegarde restaurée.
"""
import json
import logging
import math
import re
from http.client import HTTPException
from pathlib import Path

from ..db import connect
from ..locations import all_locations, external_codes, installation_settings, is_printer
from ..routers._common import now_at, require_row, spool_state
from . import notify

log = logging.getLogger(__name__)

WATCH_PATTERN = r"^(off|[0-9a-f]{32})$"
STATE_FILE = "print_watch.json"
MAX_PENDING = 20  # propositions gardées : au-delà, les plus anciennes s'effacent
UNREACHABLE = (OSError, ValueError, HTTPException)

PRINTING = ("running", "pause")
ENDED = ("finish", "failed", "idle")
DONE_PERCENT = 98  # revenue au repos sans dire « terminée » : finie si l'avancement vu était au moins celui-ci

# Capteurs de l'intégration, sans leurs autres attributs (liens, dates…). Aucun nom de capteur : ils sont traduits.
TEMPLATE = """
{%- set ns = namespace(rows=[]) -%}
{%- for id in integration_entities('bambu_lab') if id.startswith('sensor.') and states[id] is not none -%}
  {%- set a = states[id].attributes -%}
  {%- set found = namespace(numbers=[]) -%}
  {%- for key, value in a.items() if value is number and value is not boolean -%}
    {%- set found.numbers = found.numbers + [[key, value]] -%}
  {%- endfor -%}
  {%- set device = device_id(id) -%}
  {%- set ns.rows = ns.rows + [{
    'entity': id, 'device': device, 'state': states[id].state,
    'printer': (device_attr(device, 'name_by_user') or device_attr(device, 'name')) if device else none,
    'unit': a.get('unit_of_measurement'), 'icon': a.get('icon'), 'options': a.get('options') or [],
    'mapped': 'ams_mapping' in a, 'numbers': found.numbers}] -%}
{%- endfor -%}
{{ ns.rows | to_json }}
""".strip()


def _number(value) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) and n >= 0 else None


def _is_status(row: dict) -> bool:
    return {"running", "finish", "failed"} <= set(row["options"])


def read_printers() -> list[dict]:
    """Imprimantes vues par Home Assistant : [{ id, name, status, job, progress, total, trays }].

    Un appareil est une imprimante s'il a le capteur d'état ; ses autres capteurs sont reconnus à leur forme."""
    rows = notify.call("POST", "template", {"template": TEMPLATE})
    if not isinstance(rows, list):
        raise ValueError("réponse inattendue de Home Assistant")
    rows = [r for r in rows if isinstance(r, dict) and r.get("device") and isinstance(r.get("options"), list)]
    printers = {r["device"]: {"id": r["device"], "name": r.get("printer") or r["device"], "status": r.get("state"),
                              "job": None, "progress": None, "total": 0, "trays": {}}
                for r in rows if _is_status(r)}
    for r in rows:
        p = printers.get(r["device"])
        if p is None or _is_status(r):
            continue
        if r.get("mapped"):
            p["job"] = r["state"] if r["state"] not in ("", "unknown", "unavailable") else None
        elif r.get("unit") == "g":
            p["total"] = _number(r["state"]) or 0
            p["trays"] = {k: _number(v) for k, v in r.get("numbers") or [] if _number(v)}
        elif r.get("unit") == "%" and r.get("icon") == "mdi:progress-clock":
            p["progress"] = _number(r["state"])
    return list(printers.values())


def slot_code(conn, tray: str) -> str | None:
    """Emplacement Filothèque d'une place nommée par l'intégration ; None si elle n'est pas dans l'installation.

    « AMS 2 Tray 3 » : place 3 du deuxième AMS à 4 places ; « AMS HT 1 » : premier AMS à 1 place."""
    if m := re.fullmatch(r"External Spool(?: (\d+))?", tray):
        i = int(m[1] or 1)
        codes = external_codes(installation_settings(conn)["external_slots"])
        return codes[i - 1] if 1 <= i <= len(codes) else None
    if m := re.fullmatch(r"AMS (\d+) Tray (\d+)", tray):
        slots, unit, place = 4, int(m[1]), int(m[2])
    elif m := re.fullmatch(r"AMS HT (\d+)", tray):
        slots, unit, place = 1, int(m[1]), 1
    else:
        return None
    numbers = [r["number"] for r in conn.execute("SELECT number FROM ams_units WHERE slots = ? ORDER BY number", (slots,))]
    return f"AMS{numbers[unit - 1]}-{place}" if 1 <= unit <= len(numbers) and 1 <= place <= slots else None


def _same_job(a: dict, b: dict) -> bool:
    """Même impression ; un nom pas encore (ou plus) connu ne la distingue pas."""
    return a["job"] is None or b["job"] is None or a["job"] == b["job"]


def _merged(first: dict, other: dict) -> dict:
    """Une même impression lue deux fois : `first`, complétée par `other` là où elle ne dit rien."""
    return {**first, **{k: other[k] for k in ("job", "progress", "total", "trays") if not first[k]}}


def _ended_job(seen: dict, now: dict) -> dict | None:
    """L'impression qui vient de finir : { name, completed, total, trays }, poids réellement utilisés ; None si rien n'a
    été imprimé. `seen` : dernière lecture pendant l'impression ; `now` : lecture à la fin."""
    has_figures = now["total"] > 0 or bool(now["trays"])
    renamed = not _same_job(seen, now)
    if renamed and has_figures and (now["status"] == "finish" or now["status"] == "failed" and now["progress"]):
        job, progress = now, now["progress"]  # une autre impression s'est faite sans être vue : la sienne
    else:
        job = seen if renamed else _merged(seen, now)
        progress = max((p for p in (seen["progress"], job["progress"]) if p is not None), default=None)
    completed = now["status"] == "finish" or (now["status"] == "idle" and (progress or 0) >= DONE_PERCENT)
    # avancement inconnu : tout le poids prévu, à corriger
    part = 1 if completed or progress is None else min(progress, 100) / 100
    if part == 0:
        return None
    return {"name": job["job"], "completed": completed, "total": job["total"] * part,
            "trays": {k: g * part for k, g in job["trays"].items()}}


def _grams(value: float) -> int:
    return int(value + 0.5)


def _propose(conn, job: dict) -> bool:
    """Enregistre la proposition ; les bobines sont celles en place maintenant, à la fin de l'impression."""
    places = {l["code"]: l["label"] for l in all_locations(conn) if is_printer(l["kind"])}
    loaded = {r["location"]: r["id"] for r in conn.execute("SELECT id, location FROM spools") if r["location"] in places}
    if job["trays"]:
        lines = []
        for tray, used in job["trays"].items():
            code = slot_code(conn, tray)
            if _grams(used):
                lines.append((places.get(code, tray), loaded.get(code), _grams(used)))
        if not lines:
            return False
    else:  # poids par place inconnu : les bobines en place, à répartir (tout sur la seule bobine s'il n'y en a qu'une)
        grams = _grams(job["total"]) or None
        lines = [(places[code], loaded[code], grams if len(loaded) == 1 else None) for code in places if code in loaded]
    cur = conn.execute("INSERT INTO finished_prints(name, ended_at, completed, total_g) VALUES (?, ?, ?, ?)",
                       (job["name"], now_at(), int(job["completed"]), _grams(job["total"]) or None))
    for place, spool_id, grams in lines:
        left = None if spool_id is None else spool_state(conn, require_row(conn, "spools", spool_id, "Bobine")).remaining_g
        conn.execute("INSERT INTO finished_print_lines(print_id, place, spool_id, grams, left_g) VALUES (?, ?, ?, ?, ?)",
                     (cur.lastrowid, place, spool_id, grams, left))
    conn.execute("DELETE FROM finished_prints WHERE id NOT IN (SELECT id FROM finished_prints ORDER BY id DESC LIMIT ?)",
                 (MAX_PENDING,))
    return True


def _load(path: Path, printer_id: str) -> dict | None:
    """Impression en cours déjà vue sur cette imprimante, ou None ; celle d'une autre imprimante est oubliée."""
    try:
        seen = json.loads(path.read_text(encoding="utf-8"))
        if seen["id"] == printer_id and seen["status"] in PRINTING:
            return seen
    except (OSError, ValueError, KeyError, TypeError):
        pass
    path.unlink(missing_ok=True)
    return None


def watch_prints(data_dir: Path) -> int:
    """Regarde l'imprimante suivie ; renvoie 1 si une impression vient de finir et a été proposée, sinon 0."""
    path = Path(data_dir) / STATE_FILE
    conn = connect(Path(data_dir))
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = 'print_watch'").fetchone()
        target = row["value"] if row else "off"
        if target == "off" or not re.fullmatch(WATCH_PATTERN, target):
            path.unlink(missing_ok=True)
            return 0
        if not notify.available():
            return 0
        try:
            now = next((p for p in read_printers() if p["id"] == target), None)
        except UNREACHABLE as e:
            log.warning("Fin d'impression : Home Assistant ne répond pas (%s)", e)
            return 0
        if now is None:
            return 0
        seen = _load(path, target)
        if now["status"] in PRINTING:
            # Home Assistant redémarré pendant l'impression : les poids déjà vus ne reviennent pas toujours
            if seen and _same_job(seen, now):
                now = _merged(now, seen)
            path.write_text(json.dumps(now), encoding="utf-8")
            return 0
        if seen is None or now["status"] not in ENDED:  # hors ligne, en préparation : on attend de savoir
            return 0
        job = _ended_job(seen, now)
        proposed = job is not None and _propose(conn, job)
        conn.commit()
        path.unlink(missing_ok=True)
        return int(proposed)
    finally:
        conn.close()
