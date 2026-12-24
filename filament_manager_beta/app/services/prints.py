"""Suivi des impressions : toutes les trente secondes, regarde les imprimantes suivies dans Home Assistant (facultatif).

Une imprimante déclarée peut suivre un appareil Home Assistant (printers.ha), de n'importe quelle marque : voir ha_printers.
Quand une impression finit, ses grammes sont proposés sur l'accueil, ou retirés si `print_mode` vaut « auto » et que tout est
sûr (voir print_log). Les impressions en cours sont gardées dans un fichier, hors de la base : elles survivent à un
redémarrage du module, sans revenir avec une sauvegarde restaurée."""
import json
import logging
import re
import time
from http.client import HTTPException
from pathlib import Path

from ..db import connect
from . import ha_printers, notify, print_log
from .print_checks import doubtful_places, doubts, shortages, uses
from .print_job import follow, leftover
from .print_places import place_code
from .print_trays import chips, matches, settle, trays, undeclared

log = logging.getLogger(__name__)

STATE_FILE = "print_watch.json"
STALE_S = 300  # lecture plus vieille : l'accueil ne montre plus l'impression en cours
UNREACHABLE = (OSError, ValueError, HTTPException)

TEXTS = {
    "fr": {"short_title": "Bobine insuffisante", "short": "{job} ({printer}) : il faut {grams} g de {spool}, il en reste {left} g.",
           "done_title": "Impression terminée", "stopped_title": "Impression arrêtée", "done": "{job} ({printer}) : {state}",
           "auto": "{grams} g retirés du stock.", "ask": "à valider dans Filothèque.", "unnamed": "Impression"},
    "en": {"short_title": "Not enough filament", "short": "{job} ({printer}): {grams} g of {spool} needed, {left} g left.",
           "done_title": "Print finished", "stopped_title": "Print stopped", "done": "{job} ({printer}): {state}",
           "auto": "{grams} g removed from stock.", "ask": "to check in Filothèque.", "unnamed": "Print"},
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

    def ended(self, conn, printer, print_id: int) -> None:
        if not self._on("tout"):
            return
        p = conn.execute("SELECT * FROM prints WHERE id = ?", (print_id,)).fetchone()
        grams = conn.execute("SELECT SUM(removed_g) FROM print_lines WHERE print_id = ?", (print_id,)).fetchone()[0]
        state = self.words["auto"].format(grams=grams) if p["status"] == "retiree" else self.words["ask"]
        self._send("done_title" if p["completed"] else "stopped_title",
                   self.words["done"].format(job=p["name"] or self.words["unnamed"], printer=printer["name"], state=state),
                   f"filotheque_fin_{printer['id']}")


def _emptying(conn, printer_id: int, before: dict, last: dict, now: dict) -> tuple[dict[str, int], list[int]]:
    """({ place : bobine } qui vient de se vider, bobines vidées pour de bon), pendant une même impression. Se vider : la place
    qui sert passe d'occupée à vide pendant que l'imprimante imprime, et le reste à la lecture suivante. Une place vide à un
    autre moment ne dit rien : la bobine a pu être retirée."""
    empty = lambda reading, place: (reading["loaded"].get(place) or {}).get("empty")
    done = before.get("ran_out", []) + [s for place, s in before.get("emptying", {}).items() if empty(now, place) is True]
    place = last["active"]
    if last["status"] != "printing" or not place or place.startswith("External") \
            or empty(last, place) is not False or empty(now, place) is not True:
        return {}, done
    code = place_code(conn, printer_id, place)
    spool_id = print_log.loaded_spools(conn, printer_id).get(code)
    # une autre bobine y était déjà vue : celle qui est notée n'est peut-être pas celle qui s'est vidée
    sure = spool_id is not None and code not in doubtful_places(conn, set(before.get("doubtful", [])))
    return {place: spool_id} if sure else {}, done


def _look(conn, printer, state: dict | None, now: dict, auto: bool) -> tuple[dict, list[int]]:
    """Une lecture d'une imprimante : (état à garder, impressions qui viennent d'être enregistrées)."""
    before = state["seen"] if state else None
    ended = state.get("ended") if state else None
    if before is None and leftover(ended, now):
        kept = settle(conn, printer["id"], now, state.get("chips", {}))
        conn.commit()
        return {**state, "at": time.time(), "now": now, "chips": kept}, []
    seen, jobs = follow(before, now)
    current = [d["key"] for d in doubts(conn, printer["id"], now)]
    shown = [k for k in current if state and k in state["doubts"]]  # vus deux fois de suite
    doubtful = {*(before or {}).get("doubtful", []), *shown}
    recorded = []
    for job in jobs:
        # la première est celle qu'on suivait : ce qu'on sait du début est à elle
        start = before.get("start_places") if before and job is jobs[0] else None
        ran_out = before.get("ran_out", []) if before and job is jobs[0] else []
        recorded.append(print_log.record(conn, printer, job, start, doubtful_places(conn, doubtful), auto, tuple(ran_out)))
    # après : une impression finie garde les bobines qu'elle a utilisées
    kept = settle(conn, printer["id"], now, (state or {}).get("chips", {}))
    conn.commit()
    if seen is not None:
        same = before if before and not jobs else {}
        seen["start_places"] = same["start_places"] if same else print_log.start_places(conn, printer["id"])
        seen["doubtful"] = sorted(doubtful if same else shown)
        seen["warned"] = same.get("warned", [])
        seen["emptying"], seen["ran_out"] = _emptying(conn, printer["id"], same, state["now"], now) if same else ({}, [])
    if now["status"] in ha_printers.ENDED:
        ended = {"job": now["job"], "progress": now["progress"]}
    return {"device": now["id"], "at": time.time(), "now": now, "seen": seen, "ended": ended, "doubts": current,
            "shown": shown, "chips": kept}, [i for i in recorded if i is not None]


def _warn(conn, printer, state: dict, messages: _Messages) -> None:
    """Un message par bobine insuffisante, une seule fois par impression."""
    seen = state["seen"]
    if seen is None or state["now"]["status"] not in ha_printers.ACTIVE:
        return
    missing = [m for m in shortages(conn, printer["id"], seen) if m["spool_id"] not in seen["warned"]]
    if missing and messages.short(printer, seen, missing):
        seen["warned"] = seen["warned"] + [m["spool_id"] for m in missing]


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
        messages, auto = _Messages(kv), kv.get("print_mode") == "auto"
        states, kept, count = _load(path), {}, 0
        # une impression qui finit d'abord : sa bobine, déjà passée sur une autre imprimante, lui est encore attribuée
        ending = lambda p: bool((states.get(str(p[0])) or {}).get("seen")) \
            and (readings.get(p[1][1]["device"]) or {}).get("status") in ha_printers.ENDED
        for printer_id, (printer, watch) in sorted(printers.items(), key=ending, reverse=True):
            state = states.get(str(printer_id))
            if state and state["device"] != watch["device"]:
                state = None  # autre appareil choisi : l'impression de l'ancien est oubliée
            if watch["device"] in readings:
                state, recorded = _look(conn, printer, state, readings[watch["device"]], auto)
                kept[str(printer_id)] = state
                # avant les messages, qui peuvent être lents : arrêté là, le module n'enregistrerait pas deux fois l'impression
                _save(path, {**{k: v for k, v in states.items() if int(k) in printers}, **kept})
                for print_id in recorded:
                    messages.ended(conn, printer, print_id)
                _warn(conn, printer, state, messages)
                count += len(recorded)
            elif state:
                kept[str(printer_id)] = state
        _save(path, kept)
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


def live(conn, data_dir: Path) -> list[dict]:
    """Ce qui se passe maintenant sur chaque imprimante suivie, d'après la dernière lecture."""
    out = []
    for p, state in _fresh(conn, data_dir):
        now, seen = state["now"], state["seen"]
        active = seen is not None and now["status"] in ha_printers.ACTIVE
        shown = set(state.get("shown", []))
        out.append({"printer_id": p["id"], "printer": p["name"], "status": now["status"], "name": seen["job"] if active else None,
                    "progress": seen["progress"] if active else None,
                    "active": place_code(conn, p["id"], now["active"]) if active and now["active"] else None,
                    "trays": trays(conn, p["id"], now), "spools": print_log.loaded_spools(conn, p["id"]),
                    "uses": uses(conn, p["id"], seen) if active else [],
                    "short": shortages(conn, p["id"], seen) if active else [],
                    "doubts": [d for d in doubts(conn, p["id"], now) if d["key"] in shown] + undeclared(conn, p["id"], now)})
    return out
