"""Imprimantes vues par Home Assistant, quelle que soit la marque, ramenées à une même lecture.

Aucune intégration n'est obligatoire. Ce que donnent celles qu'on reconnaît : ha-bambulab, l'état, l'avancement et les
grammes prévus par place ; Elegoo, l'état et les grammes ou la longueur ; Klipper (Moonraker) et Creality, l'état et la
longueur consommée ; PrusaLink et OctoPrint, l'état et l'avancement, sans filament. Les noms des capteurs sont traduits :
ils sont reconnus à leurs états possibles, à leur unité et à quelques mots, et peuvent être choisis à la main.

Une lecture : { id, name, status, job, progress, total, trays, length, active, start, loaded, humidity, picture,
camera, figures, sensors }
- status : « printing », « paused », « done », « stopped », « idle », ou « other » (hors ligne, préparation… : on attend) ;
- total, trays : grammes prévus pour toute l'impression, et par place ; length : millimètres déjà consommés ;
- active : place en train de servir ; loaded : ce que l'imprimante sait des bobines en place ;
- humidity : { première place de l'AMS : % } ; picture : [entité, date] de l'image du modèle ; camera : entité (ha-bambulab) ;
- figures : températures, couches, vitesse et fin prévue (voir print_figures) ; None pour les autres marques.
Une place est nommée comme par ha-bambulab, « AMS 2 Tray 3 », « AMS HT 1 », « External Spool » (voir print_places).
"""
import math
import re
from datetime import datetime, timezone

from . import notify, print_figures

ACTIVE = ("printing", "paused")
ENDED = ("done", "stopped", "idle")
ROLES = ("state", "progress", "job", "filament")

_STATES = {
    "printing": "running printing printing_sd printing_streaming starting starting_sd starting_streaming resuming finishing",
    "paused": "pause paused pausing",
    "done": "finish finished complete completed",
    "stopped": "failed stopped cancelled canceled error",
    "idle": "idle standby ready operational",
}
STATUS = {word: status for status, words in _STATES.items() for word in words.split()}
UNKNOWN = ("", "unknown", "unavailable", "none")
OFF = (*UNKNOWN, "offline")
MM = {"mm": 1, "cm": 10, "m": 1000, "km": 1_000_000, "in": 25.4, "ft": 304.8, "yd": 914.4}
MEDIA = ("image.", "camera.")
# image du modèle de ha-bambulab, d'après son nom dans ses traductions ; à côté d'elle, celle des pièces choisies et des photos
COVER = (r"cover|couverture|mod[eèé]le|modello|modelu|portada|capa\b|titelbild|titulny|titulný|ob[aá]lky|forsidebillede|kapak"
         r"|крышки|커버|封面|غلاف|ปก")
GRAMS = {"mg": 0.001, "g": 1, "kg": 1000, "oz": 28.349523, "lb": 453.59237}
PAPER = {"idle", "printing", "stopped"}  # états d'une imprimante à papier (intégration IPP)

# Capteurs des appareils demandés (`wanted`), sinon de tous ceux qui ressemblent à une imprimante. ha-bambulab met chaque AMS
# et chaque support externe dans un appareil à part, rattaché à l'imprimante.
TEMPLATE = """
{%- set ns = namespace(roots=wanted, rows=[], kids=[]) -%}
{%- if not wanted -%}
  {%- for s in states.sensor -%}
    {%- set options = s.attributes.get('options') or [] -%}
    {%- if options is not string and ('printing' in options or ('running' in options and 'finish' in options)) or s.state == 'printing' -%}
      {%- set d = device_id(s.entity_id) -%}
      {%- if d and d not in ns.roots -%}{%- set ns.roots = ns.roots + [d] -%}{%- endif -%}
    {%- endif -%}
  {%- endfor -%}
{%- endif -%}
{%- set bambu = integration_entities('bambu_lab') | list -%}
{%- for id in bambu if id.startswith('sensor.') -%}
  {%- set d = device_id(id) -%}
  {%- if d and d not in ns.kids and d not in ns.roots and device_attr(d, 'via_device_id') in ns.roots -%}
    {%- set ns.kids = ns.kids + [d] -%}
  {%- endif -%}
{%- endfor -%}
{%- for d in ns.roots + ns.kids -%}
  {%- set child = d in ns.kids -%}
  {%- for id in device_entities(d) if (id.startswith('sensor.') or (not child and id in bambu and id.split('.')[0] in ['image', 'camera']))
      and states[id] is not none -%}
    {%- set a = states[id].attributes -%}
    {%- set found = namespace(numbers=[], more={}) -%}
    {%- if a.get('unit_of_measurement') == 'g' -%}
      {%- for key, value in a.items() if value is number and value is not boolean -%}
        {%- set found.numbers = found.numbers + [[key, value]] -%}
      {%- endfor -%}
    {%- endif -%}
    {%- for key in ['active', 'empty', 'unknown', 'type', 'color', 'slot', 'file', 'remain', 'remain_enabled',
                    'remaining_weight_g', 'tag_uid', 'tray_uuid', 'k_value', 'modifier'] if key in a -%}
      {%- if a[key] is string or a[key] is number -%}{%- set found.more = dict(found.more, **{key: a[key]}) -%}{%- endif -%}
    {%- endfor -%}
    {%- if a.get('cols') is iterable and a.get('cols') is not string -%}
      {%- set found.more = dict(found.more, colors=a.cols | length) -%}
    {%- endif -%}
    {%- if not child or 'active' in a or a.get('device_class') == 'humidity' -%}
      {%- set ns.rows = ns.rows + [{
        'entity': id, 'device': device_attr(d, 'via_device_id') if child else d, 'state': states[id].state,
        'part': device_attr(d, 'name') if child else none,
        'printer': device_attr(d, 'name_by_user') or device_attr(d, 'name'), 'title': a.get('friendly_name'),
        'unit': a.get('unit_of_measurement'), 'icon': a.get('icon'), 'class': a.get('device_class'),
        'options': (a.get('options') or []) | map('string') | list, 'mapped': 'ams_mapping' in a, 'numbers': found.numbers, 'more': found.more}] -%}
    {%- endif -%}
  {%- endfor -%}
{%- endfor -%}
{{ ns.rows | to_json }}
""".strip()


def number(value) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) and n >= 0 else None


def _text(state) -> str | None:
    return state if isinstance(state, str) and state.strip().lower() not in UNKNOWN else None


def _options(row: dict) -> set[str]:
    return {str(o).lower() for o in row["options"]}


# ---------- Reconnaître les capteurs ----------

def _state_score(row: dict) -> int:
    """Nombre de sortes d'états connus ; l'état de l'impression en dit plus que celui de la machine (Klipper, Elegoo)."""
    options = _options(row)
    if options == PAPER or not {"printing", "running"} & options and row["state"] != "printing":
        return 0
    return 1 + 2 * len({STATUS[o] for o in options if o in STATUS} - {"printing"})


def _has(row: dict, words: str) -> bool:
    return re.search(words, f"{row['entity']} {row.get('icon') or ''}", re.IGNORECASE) is not None


def _progress_score(row: dict) -> int:
    if row.get("unit") != "%" or _has(row, r"fan|ventil|humid|speed|vitesse|flow|debit|cfs|slot|batter|disk|cpu|mem"):
        return 0
    return 3 if _has(row, r"progress|progression|avancement|percent_complete|job_percentage|clock") else \
        1 if _has(row, r"percent") else 0


def _job_score(row: dict) -> int:
    if row.get("unit") or row.get("class") or row["options"]:
        return 0
    if row.get("mapped"):
        return 4
    if _has(row, r"size|taille|path|chemin|count|nombre|total"):
        return 0
    return 3 if _has(row, r"file_?name|nom_(du|de)_fichier") else 2 if _has(row, r"file|fichier|task|tache") else \
        1 if _has(row, r"_job|print_name") else 0


def _filament_score(row: dict) -> int:
    if row.get("unit") not in MM and row.get("unit") not in GRAMS:
        return 0
    if _has(row, r"total|lifetime|longest|position|height|hauteur|_z(_|$)|layer|couche|_a[1-4]_"):
        return 0
    return 3 if _has(row, r"filament_us|filament_util|used_material|materi[ae]\w*_util|current_extrusion") else \
        1 if _has(row, r"filament|extru|material|poids|weight") else 0


_SCORES = {"state": _state_score, "progress": _progress_score, "job": _job_score, "filament": _filament_score}


def guess(rows: list[dict]) -> dict[str, str | None]:
    """Capteur le plus probable pour chaque rôle ; None s'il n'y en a pas."""
    out = {}
    for role, score in _SCORES.items():
        best = max(rows, key=lambda r: (score(r), -len(r["entity"])), default=None)
        out[role] = best["entity"] if best is not None and score(best) else None
    return out


# ---------- Lire ----------

def _is_bambu(rows: list[dict]) -> bool:
    return any({"running", "finish", "failed"} <= _options(r) for r in rows)


def _part_place(part: str | None, slot, dual: bool) -> str | None:
    """Place d'un appareil rattaché : « X2D_0309…_AMS_2 » et son emplacement 3 -> « AMS 2 Tray 3 »."""
    if m := re.search(r"_AMS_(\d+)$", part or ""):
        n = int(m[1])
        if n >= 128:
            return f"AMS HT {n - 127}"
        return f"AMS {n} Tray {int(slot)}" if number(slot) else None
    if m := re.search(r"_ExternalSpool(2?)$", part or ""):
        # deux buses : l'appareil « ExternalSpool2 » est la buse principale, que les poids appellent « External Spool »
        return "External Spool" if dual == bool(m[1]) else "External Spool 2"
    return None


def _left(more: dict) -> dict:
    """Reste d'une bobine selon l'AMS : grammes, ou pourcentage. Sans puce RFID, le pourcentage ne veut rien dire (0 ou -1)."""
    percent, grams = number(more.get("remain")), number(more.get("remaining_weight_g"))
    known = more.get("remain_enabled") is True and str(more.get("tag_uid") or "").strip("0") and percent is not None and percent <= 100
    return {"percent": round(percent) if known else None, "grams": None if grams is None else round(grams)}


def _chip(more: dict) -> str | None:
    """Numéro de la bobine lu sur sa puce Bambu Lab, le même des deux côtés ; None sans puce."""
    chip = str(more.get("tray_uuid") or "").strip().upper()
    return chip if re.fullmatch(r"[0-9A-F]{16,64}", chip) and chip.strip("0") else None


def _bambu_details(reading: dict, rows: list[dict], parts: list[dict]) -> None:
    weight = next((r for r in rows if r.get("unit") == "g" and not r["options"]), None)
    if weight:
        reading["total"] = number(weight["state"]) or 0
        reading["trays"] = {k: number(v) for k, v in weight.get("numbers") or [] if number(v)}
    dual = any((r.get("part") or "").endswith("_ExternalSpool2") for r in parts)
    for r in parts:
        if r.get("class") == "humidity":
            place, percent = _part_place(r.get("part"), 1, dual), number(r["state"])
            if place and percent and percent <= 100:  # 0 : pas mesurée ; AMS à deux zones : la plus humide
                reading["humidity"][place] = max(round(percent), reading["humidity"].get(place, 0))
            continue
        if r["entity"].startswith(MEDIA):
            if _text(r["state"]) and r["entity"].startswith("camera."):
                reading["camera"] = r["entity"]
            elif _text(r["state"]) and re.search(COVER, f"{r['entity']} {r.get('title') or ''}", re.IGNORECASE):
                reading["picture"] = [r["entity"], r["state"]]
            continue
        more = r.get("more") or {}
        place = _part_place(r.get("part"), more.get("slot"), dual)
        if place is None:
            continue
        reading["loaded"][place] = {k: more.get(k) for k in ("empty", "unknown", "type", "color", "colors")} \
                | _left(more) | {"chip": _chip(more)}
        if k := number(more.get("k_value")):
            reading["loaded"][place]["k"] = round(k, 3)
        if more.get("active") is True:
            reading["active"] = place


def _other_details(reading: dict, rows: list[dict], filament: dict | None) -> None:
    if filament is not None:
        value = number(filament["state"])
        if filament.get("unit") in MM:
            reading["length"] = None if value is None else value * MM[filament["unit"]]
        elif filament.get("unit") in GRAMS:
            reading["total"] = (value or 0) * GRAMS[filament["unit"]]
    for r in rows:
        # Elegoo : grammes prévus de chaque place du boîtier à 4 bobines
        if (m := re.search(r"_a([1-4])_gram", r["entity"])) and r.get("unit") == "g" and number(r["state"]):
            reading["trays"][f"AMS 1 Tray {m[1]}"] = number(r["state"])
        # Creality : place du CFS qui sert
        if m := re.fullmatch(r"box_(\d+)_slot_(\d+)", str(r["state"])):
            reading["active"] = f"AMS {m[1]} Tray {m[2]}"
        elif r["state"] == "external" and "active" in r["entity"]:
            reading["active"] = "External Spool"
    if reading["trays"]:
        reading["total"] = sum(reading["trays"].values())


def _past(state: str) -> bool:
    try:
        return datetime.fromisoformat(state) <= datetime.now(timezone.utc)
    except (TypeError, ValueError):  # pas une heure, ou sans fuseau
        return False


def _start(rows: list[dict]) -> str | None:
    """Début de l'impression : le capteur de début ; sinon, des deux heures de ha-bambulab, début et fin, la plus ancienne si
    elle est passée (seule la fin peut être connue)."""
    times = [r for r in rows if r.get("class") == "timestamp" and _text(r["state"])]
    named = [r for r in times if _has(r, r"clock-start|_start|debut")]
    return min((r["state"] for r in named or times if named or (_is_bambu(rows) and _past(r["state"]))), default=None)


def _reading(device: str, rows: list[dict], parts: list[dict], chosen: dict | None) -> dict | None:
    by_entity = {r["entity"]: r for r in rows}
    sensors = {**guess(rows), **{k: v for k, v in (chosen or {}).items() if k in ROLES}}
    state = by_entity.get(sensors["state"])
    if state is None:
        return None
    pick = lambda role: by_entity.get(sensors[role]) or {}
    raw = str(state["state"]).lower()
    # Bambu Lab : « init », « prepare », « slicing » restent « other »
    reading = {"id": device, "name": state.get("printer") or device, "status": STATUS.get(raw, "other"),
               "job": _text(pick("job").get("state")) or _text((state.get("more") or {}).get("file")),
               "progress": number(pick("progress").get("state")), "total": 0, "trays": {}, "length": None,
               "active": None, "start": _start(rows), "loaded": {}, "humidity": {}, "picture": None, "camera": None,
               "figures": None, "sensors": sensors}
    if _is_bambu(rows):
        _bambu_details(reading, rows, parts)
        reading["figures"] = print_figures.read(rows)
        if raw in OFF:  # ce qui y était la dernière fois n'est peut-être plus là
            reading.update(loaded={}, active=None, humidity={}, picture=None, camera=None)
    else:
        _other_details(reading, rows, by_entity.get(sensors["filament"]))
    return reading


def _ask(devices: list[str]) -> list[dict]:
    rows = notify.call("POST", "template", {"template": TEMPLATE, "variables": {"wanted": devices}})
    if not isinstance(rows, list):
        raise ValueError("réponse inattendue de Home Assistant")
    return [r for r in rows if isinstance(r, dict) and r.get("device") and isinstance(r.get("entity"), str)
            and isinstance(r.get("options"), list) and "state" in r]


def _split(rows: list[dict]) -> dict[str, tuple[list[dict], list[dict]]]:
    """{ appareil : (ses capteurs, ceux de ses AMS et supports externes, avec ses images) }"""
    out: dict[str, tuple[list[dict], list[dict]]] = {}
    for r in rows:
        out.setdefault(r["device"], ([], []))[1 if r.get("part") or r["entity"].startswith(MEDIA) else 0].append(r)
    return out


def read(watched: dict[str, dict | None]) -> dict[str, dict]:
    """Lecture de chaque appareil suivi : { appareil : capteurs choisis à la main, ou None }."""
    if not watched:
        return {}
    found = _split(_ask(sorted(watched)))
    readings = {d: _reading(d, *found[d], watched[d]) for d in watched if d in found}
    return {d: r for d, r in readings.items() if r is not None}


def discover(also: list[str] = ()) -> list[dict]:
    """Imprimantes qu'on peut suivre : [{ id, name, sensors, places, gives, choices }], avec les capteurs reconnus et, pour
    chaque rôle, ceux qu'on peut choisir à la place. `also` : appareils déjà suivis, gardés même si rien n'y est reconnu."""
    found = _split(_ask([]))
    missing = [d for d in also if d not in found]
    if missing:
        found |= _split(_ask(missing))
    out = []
    for device, (rows, parts) in found.items():
        reading = _reading(device, rows, parts, None)
        if reading is None and device not in also:
            continue
        name = next((r.get("printer") for r in rows if r.get("printer")), device)
        bambu = _is_bambu(rows)
        out.append({"id": device, "name": name, "sensors": reading["sensors"] if reading else guess(rows),
                    "bambu": bambu, "choices": [] if bambu else _choices(rows)})
    return sorted(out, key=lambda p: p["name"].casefold())


def _choices(rows: list[dict]) -> list[dict]:
    """Capteurs de l'appareil, avec le rôle qu'ils peuvent tenir."""
    out = []
    for r in rows:
        unit = r.get("unit")
        roles = ["progress"] if unit == "%" else ["filament"] if unit in MM or unit in GRAMS else \
            [] if unit or r.get("class") == "timestamp" else ["state"] if r["options"] else ["state", "job"]
        if roles:
            out.append({"entity": r["entity"], "name": r.get("title") or r["entity"], "roles": roles})
    return sorted(out, key=lambda c: c["name"].casefold())
