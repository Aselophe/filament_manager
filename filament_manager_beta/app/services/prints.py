"""Suivi des impressions : toutes les trente secondes, regarde les imprimantes suivies dans Home Assistant (facultatif).

Une imprimante déclarée peut suivre un appareil Home Assistant (printers.ha), de n'importe quelle marque : voir ha_printers.
Quand une impression finit, ses grammes sont retirés si tout est sûr (voir print_log) ; sinon, ou si `print_mode` vaut
« proposer », ils sont proposés sur l'accueil. Les impressions en cours sont gardées dans un fichier, hors de la base : elles survivent à un
redémarrage du module, sans revenir avec une sauvegarde restaurée."""
import json
import logging
import re
import time
from pathlib import Path
from urllib.parse import quote

from ..db import connect
from . import ha_printers, notify, print_log, print_photos, print_pictures, print_trace
from .print_checks import doubtful_places, doubts, shortages, uses
from .print_job import continues, follow, leftover
from .print_places import place_code
from .print_trays import chips, matches, settle, trays, undeclared

log = logging.getLogger(__name__)

STATE_FILE = "print_watch.json"
GAP_S = 120  # lectures plus espacées : on ne sait pas ce qui s'est passé entre les deux
STALE_S = 300  # lecture plus vieille : l'accueil ne montre plus l'impression en cours
UNREACHABLE = notify.UNREACHABLE

TEXTS = {
    "fr": {"short_title": "Bobine insuffisante", "short": "{job} ({printer}) : il faut {grams} g de {spool}, il en reste {left} g.",
           "done_title": "Impression terminée", "stopped_title": "Impression arrêtée", "done": "{job} ({printer}) : {state}",
           "auto": "{taken} déjà retirés du stock.", "guess": "environ {taken} déjà retirés du stock.", "grams": "{grams} g de {spool}",
           "and": " et ", "zero": "rien à retirer, déjà à 0 g selon l'appli.", "how": "Comment est la pièce ?",
           "ask": "rien n'est encore retiré, à valider dans Filothèque.", "unnamed": "Impression"},
    "en": {"short_title": "Not enough filament", "short": "{job} ({printer}): {grams} g of {spool} needed, {left} g left.",
           "done_title": "Print finished", "stopped_title": "Print stopped", "done": "{job} ({printer}): {state}",
           "auto": "{taken} already removed from stock.", "guess": "about {taken} already removed from stock.", "grams": "{grams} g of {spool}",
           "and": " and ", "zero": "nothing to remove, already at 0 g according to the app.", "how": "How is the part?",
           "ask": "nothing removed yet, to check in Filothèque.", "unnamed": "Print"},
}


def read_watch(value: str | None) -> dict | None:
    """printers.ha : { device, sensors } ; None si l'imprimante n'est pas suivie."""
    try:
        watch = json.loads(value) if value else None
    except ValueError:
        return None
    return watch if isinstance(watch, dict) and isinstance(watch.get("device"), str) else None


def _load(path: Path) -> dict[str, dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict) and {"device", "at", "now", "seen", "doubts"} <= set(v)}


def _save(path: Path, states: dict[str, dict]) -> None:
    """D'un coup : l'accueil peut lire le fichier au même moment."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(states), encoding="utf-8")
    tmp.replace(path)


class _Messages:
    """Annonces dans Home Assistant, selon `print_notify` (off, manque, tout) et l'appareil choisi pour les alertes."""

    def __init__(self, kv: dict[str, str]):
        self.target = kv.get("notify_target", "off")
        self.level = kv.get("print_notify", "manque")
        self.words = TEXTS.get(kv.get("notify_lang", "fr"), TEXTS["fr"])

    def _send(self, title: str, message: str, notification_id: str) -> bool:
        """Faux si le message n'est pas parti."""
        try:
            notify.send(self.target, self.words[title], message, notification_id)
        except TimeoutError:  # demande partie, réponse trop lente : ne pas renvoyer
            log.warning("Impressions : Home Assistant a tardé à répondre")
        except UNREACHABLE as e:
            log.warning("Impressions : Home Assistant n'a pas pris le message (%s)", e)
            return False
        return True

    def _on(self, *levels: str) -> bool:
        return self.level in levels and self.target != "off" and re.fullmatch(notify.TARGET_PATTERN, self.target) is not None

    def short(self, printer, job: dict, missing: list[dict]) -> bool:
        if not self._on("manque", "tout"):
            return True
        text = "\n".join(self.words["short"].format(job=job["job"] or self.words["unnamed"], printer=printer["name"], grams=m["grams"],
                                                    spool=m["label"], left=m["remaining_g"]) for m in missing)
        return self._send("short_title", text, f"filotheque_manque_{printer['id']}")

    def _taken(self, conn, p) -> str:
        """Ce qui est déjà retiré, et la question qui reste ; une impression arrêtée est toujours ratée."""
        used = conn.execute("SELECT label, removed_g FROM print_lines WHERE print_id = ? AND removed_g > 0 ORDER BY id", (p["id"],)).fetchall()
        taken = self.words["and"].join(self.words["grams"].format(grams=l["removed_g"], spool=l["label"]) for l in used)
        text = self.words["zero"] if not used else self.words["auto" if p["completed"] else "guess"].format(taken=taken)
        return f"{text} {self.words['how']}" if p["completed"] else text

    def ended(self, conn, printer, print_id: int) -> None:
        if not self._on("tout"):
            return
        p = conn.execute("SELECT * FROM prints WHERE id = ?", (print_id,)).fetchone()
        state = self._taken(conn, p) if p["status"] == "retiree" else self.words["ask"]
        self._send("done_title" if p["completed"] else "stopped_title",
                   self.words["done"].format(job=p["name"] or self.words["unnamed"], printer=printer["name"], state=state),
                   f"filotheque_fin_{printer['id']}")


def _emptying(conn, printer_id: int, before: dict, state: dict, now: dict) -> tuple[dict[str, int], dict[str, int]]:
    """Pendant une même impression : ({ place : bobine } qui vient de se vider, les mêmes vidées pour de bon). Se vider : la
    place qui sert passe d'occupée à vide pendant que l'imprimante imprime, et le reste. Une place vide à un autre moment, ou
    trouvée vide après une coupure du suivi, ne dit rien : la bobine a pu être retirée."""
    empty = lambda reading, place: (reading["loaded"].get(place) or {}).get("empty")
    # de nouveau occupée : peut-être la même bobine, remise en place
    done = {p: s for p, s in before.get("ran_out", {}).items() if empty(now, p) is not False} \
        | {p: s for p, s in before.get("emptying", {}).items() if empty(now, p) is True}
    last = state["now"]
    place = last["active"]
    if last["status"] != "printing" or time.time() - state["at"] > GAP_S or not place or place.startswith("External") \
            or empty(last, place) is not False or empty(now, place) is not True:
        return {}, done
    code = place_code(conn, printer_id, place)
    spool_id = print_log.loaded_spools(conn, printer_id).get(code)
    # une autre bobine y était déjà vue : celle qui est notée n'est peut-être pas celle qui s'est vidée
    sure = spool_id is not None and code not in doubtful_places(conn, set(before.get("doubtful", [])))
    return {place: spool_id} if sure else {}, done


def _cover(state: dict | None, now: dict, over: bool) -> dict:
    """Image de l'impression suivie : { stamp, kept, old }, trois dates données par Home Assistant. `stamp` : la dernière vue,
    `kept` : celle du fichier gardé, `old` : celle d'une impression finie, que Home Assistant montre parfois encore quand la
    suivante démarre. `over` : l'impression suivie vient de finir."""
    cover = dict((state or {}).get("cover") or {"stamp": None, "kept": None, "old": None})
    if over:
        cover = {"stamp": None, "kept": None, "old": cover["stamp"] or cover["old"]}
    if now["status"] in ha_printers.ENDED and now["picture"]:
        cover["old"] = now["picture"][1]
    return cover


def _keep_picture(data_dir: Path, printer_id: int, state: dict) -> None:
    """Copie l'image de l'impression en cours si elle est nouvelle ; si elle ne vient pas, on réessaie au tour suivant."""
    now, seen, cover = state["now"], state["seen"], state["cover"]
    if seen is None or now["status"] not in ha_printers.ACTIVE or not now["picture"] or seen["job"] != now["job"]:
        return
    entity, stamp = now["picture"]
    if stamp in (cover["old"], cover["kept"]):
        return
    cover["stamp"] = stamp
    if print_pictures.keep_current(data_dir, printer_id, entity):
        cover["kept"] = stamp


def _look(conn, printer, state: dict | None, now: dict, auto: bool) -> tuple[dict, list[int], int | None]:
    """Une lecture d'une imprimante : (état à garder, impressions qui viennent d'être enregistrées, celle à qui est l'image gardée)."""
    before = state["seen"] if state else None
    ended = state.get("ended") if state else None
    if before is None and leftover(ended, now):
        kept = settle(conn, printer["id"], now, state.get("chips", {}))
        conn.commit()
        return {**state, "at": time.time(), "now": now, "chips": kept,
                "cover": _cover(state, now, False), "photo": None}, [], None
    seen, jobs = follow(before, now)
    current = [d["key"] for d in doubts(conn, printer["id"], now)]
    shown = [k for k in current if state and k in state["doubts"]]  # vus deux fois de suite
    doubtful = {*(before or {}).get("doubtful", []), *shown}
    recorded, last = [], state.get("last") if state else None
    if before and jobs:
        jobs[0]["resumed"] = "first" in before and continues(last, before)
        last = {k: before[k] if before[k] else now[k] for k in ("job", "start", "progress", "length")}
        if len(jobs) > 1:  # une autre a déjà fini
            last = {k: now[k] for k in last}
    for job in jobs:
        # la première est celle qu'on suivait : ce qu'on sait du début est à elle
        start = before.get("start_places") if before and job is jobs[0] else None
        ran_out = before.get("ran_out", {}) if before and job is jobs[0] else {}
        recorded.append(print_log.record(conn, printer, job, start, doubtful_places(conn, doubtful), auto,
                                         tuple(ran_out.values()), before.get("held") if before and job is jobs[0] else None,
                                         state is not None and state["now"]["status"] in ha_printers.ACTIVE and time.time() - state["at"] <= GAP_S))
    # après : une impression finie garde les bobines qu'elle a utilisées
    kept = settle(conn, printer["id"], now, (state or {}).get("chips", {}))
    conn.commit()
    over = bool(before and (jobs or seen is None))  # finie, ou arrêtée avant d'avoir rien imprimé
    # l'image gardée est celle de l'impression qu'on suivait, la première
    owner = recorded[0] if over and recorded and _cover(state, now, False)["kept"] else None
    if seen is not None:
        same = before if before and not jobs else {}
        seen["start_places"] = same["start_places"] if same else print_log.start_places(conn, printer["id"])
        seen["doubtful"] = sorted(doubtful if same else shown)
        first = same.get("first", {})
        seen["first"] = {k: now[k] if first.get(k) is None else first[k] for k in ("progress", "length")}
        seen["warned"] = same.get("warned", [])
        seen["held"] = print_trace.sample(same.get("held"), now)
        seen["emptying"], seen["ran_out"] = _emptying(conn, printer["id"], same, state, now) if same else ({}, {})
    if now["status"] in ha_printers.ENDED:
        ended = {"job": now["job"], "progress": now["progress"]}
    return {"device": now["id"], "at": time.time(), "now": now, "seen": seen, "ended": ended, "last": last, "doubts": current,
            "shown": shown, "chips": kept, "cover": _cover(state, now, over),
            "photo": print_photos.due(conn, state, now, jobs, recorded, GAP_S)}, [i for i in recorded if i is not None], owner


def _warn(conn, printer, state: dict, messages: _Messages) -> None:
    """Un message par bobine insuffisante, une seule fois par impression."""
    seen = state["seen"]
    if seen is None or state["now"]["status"] not in ha_printers.ACTIVE:
        return
    missing = [m for m in shortages(conn, printer["id"], seen) if m["spool_id"] not in seen["warned"]]
    if missing and messages.short(printer, seen, missing):
        seen["warned"] = seen["warned"] + [m["spool_id"] for m in missing]


def _take_photos(conn, data_dir: Path, path: Path, states: dict[str, dict]) -> None:
    """Photos des impressions qui viennent de finir, une fois tout enregistré : une caméra peut mettre vingt secondes à répondre."""
    for state in states.values():
        if not state.get("photo"):
            continue
        try:
            if print_photos.take(conn, data_dir, state["photo"], state["now"]["camera"]):
                state["photo"] = None
        except Exception:  # une photo en moins ne doit rien empêcher d'autre
            log.exception("Suivi des impressions : photo non gardée")
        if state["photo"] is None and path.exists():  # effacé par une restauration : ne pas le remettre
            _save(path, states)


def watch_prints(data_dir: Path) -> int:
    """Regarde les imprimantes suivies ; renvoie le nombre d'impressions finies enregistrées."""
    path = Path(data_dir) / STATE_FILE
    conn = connect(Path(data_dir))
    try:
        printers = {r["id"]: (r, w) for r in conn.execute("SELECT * FROM printers ORDER BY id").fetchall() if (w := read_watch(r["ha"]))}
        if not printers:
            path.unlink(missing_ok=True)
            return 0
        if not notify.available():
            return 0
        try:
            readings = ha_printers.read({w["device"]: w.get("sensors") for _, w in printers.values()})
        except UNREACHABLE as e:
            log.warning("Suivi des impressions : Home Assistant ne répond pas (%s)", e)
            return 0
        kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
        messages, auto = _Messages(kv), kv.get("print_mode", "auto") == "auto"
        states, kept, count = _load(path), {}, 0
        # une impression qui finit d'abord : sa bobine, déjà passée sur une autre imprimante, lui est encore attribuée
        ending = lambda p: bool((states.get(str(p[0])) or {}).get("seen")) \
            and (readings.get(p[1][1]["device"]) or {}).get("status") in ha_printers.ENDED
        for printer_id, (printer, watch) in sorted(printers.items(), key=ending, reverse=True):
            state = states.get(str(printer_id))
            if state and state["device"] != watch["device"]:
                state = None  # autre appareil choisi : l'impression de l'ancien est oubliée
            if watch["device"] in readings:
                state, recorded, owner = _look(conn, printer, state, readings[watch["device"]], auto)
                kept[str(printer_id)] = state
                # avant les messages, qui peuvent être lents : arrêté là, le module n'enregistrerait pas deux fois l'impression
                _save(path, {**{k: v for k, v in states.items() if int(k) in printers}, **kept})
                for print_id in recorded:
                    messages.ended(conn, printer, print_id)
                _warn(conn, printer, state, messages)
                try:
                    if owner is not None:
                        print_pictures.give(conn, Path(data_dir), printer_id, owner)
                    _keep_picture(Path(data_dir), printer_id, state)
                except Exception:  # une image en moins ne doit rien empêcher d'autre
                    log.exception("Suivi des impressions : image non gardée")
                count += len(recorded)
            elif state:
                kept[str(printer_id)] = state
        _save(path, kept)
        _take_photos(conn, Path(data_dir), path, kept)
        return count
    finally:
        conn.close()


def _fresh(conn, data_dir: Path):
    """(imprimante, état) de celles qui ont une lecture récente."""
    states = _load(Path(data_dir) / STATE_FILE)
    for p in conn.execute("SELECT * FROM printers ORDER BY id").fetchall():
        state, watch = states.get(str(p["id"])), read_watch(p["ha"])
        if state is None or watch is None or state["device"] != watch["device"] or time.time() - state["at"] > STALE_S:
            continue
        yield p, state


def matching_spools(conn, data_dir: Path, location: str) -> list[int]:
    """Bobines du stock qui ressemblent à ce que l'imprimante voit à cet emplacement."""
    for p, state in _fresh(conn, data_dir):
        if tray := trays(conn, p["id"], state["now"]).get(location):
            return matches(conn, tray, chips(conn, p["id"], state["now"]).get(location))
    return []


def _printing(state: dict) -> bool:
    return state["seen"] is not None and state["now"]["status"] in ha_printers.ACTIVE


def live_picture(conn, data_dir: Path, printer_id: int) -> Path | None:
    """Fichier de l'image du modèle en cours d'impression."""
    for p, state in _fresh(conn, data_dir):
        if p["id"] == printer_id and _printing(state) and (state.get("cover") or {}).get("kept"):
            path = print_pictures.current_file(data_dir, printer_id)
            return path if path.is_file() else None
    return None


def camera_entity(conn, data_dir: Path, printer_id: int) -> str | None:
    """Caméra de l'imprimante, seulement pendant une impression suivie."""
    for p, state in _fresh(conn, data_dir):
        if p["id"] == printer_id and _printing(state) and state["now"].get("camera"):
            return state["now"]["camera"]
    return None


def _humidity(conn, printer_id: int, now: dict) -> dict[str, int]:
    """{ premier emplacement de l'AMS : humidité en % }, pour les AMS déclarés."""
    found = {place_code(conn, printer_id, place): percent for place, percent in now.get("humidity", {}).items()}
    return {code: percent for code, percent in found.items() if code}


def live(conn, data_dir: Path) -> list[dict]:
    """Ce qui se passe maintenant sur chaque imprimante suivie, d'après la dernière lecture."""
    out = []
    for p, state in _fresh(conn, data_dir):
        now, seen = state["now"], state["seen"]
        active, kept = _printing(state), (state.get("cover") or {}).get("kept")
        shown = set(state.get("shown", []))
        planned = now.get("figures") or (seen and seen["trays"])  # sinon, des grammes déjà consommés
        out.append({"printer_id": p["id"], "printer": p["name"], "status": now["status"], "name": seen["job"] if active else None,
                    "progress": seen["progress"] if active else None, "start": seen["start"] if active else None,
                    "total_g": round(seen["total"]) or None if active and planned else None,
                    "active": place_code(conn, p["id"], now["active"]) if active and now["active"] else None,
                    "trays": trays(conn, p["id"], now), "spools": print_log.loaded_spools(conn, p["id"]),
                    "humidity": _humidity(conn, p["id"], now),
                    "picture": f"api/prints/live/{p['id']}/picture?v={quote(kept, safe='')}" if active and kept else None,
                    "camera": f"api/prints/live/{p['id']}/camera" if active and now.get("camera") else None,
                    "figures": now.get("figures") if active else None,
                    "uses": uses(conn, p["id"], seen, now["loaded"]) if active else [],
                    "short": shortages(conn, p["id"], seen) if active else [],
                    "doubts": [d for d in doubts(conn, p["id"], now) if d["key"] in shown] + undeclared(conn, p["id"], now)})
    return out
