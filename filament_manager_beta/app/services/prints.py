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
from .print_checks import doubts, shortages
from .print_job import follow
from .print_places import place_code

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


def _look(conn, printer, state: dict | None, now: dict, auto: bool, messages: _Messages) -> tuple[dict, int]:
    """Une lecture d'une imprimante : (état à garder, nombre d'impressions qui viennent d'être enregistrées)."""
    before = state["seen"] if state else None
    seen, jobs = follow(before, now)
    current = doubts(conn, printer["id"], now)
    previous = set(state["doubts"]) if state else set()
    doubtful = any(d["key"] in previous for d in current)
    recorded = 0
    for job in jobs:
        # l'impression manquée est la première : ce qu'on sait du début est à elle
        start = {int(k): v for k, v in (before or {}).get("start_left", {}).items()} if job is jobs[0] else {}
        print_id = print_log.record(conn, printer, job, start, doubtful or bool((before or {}).get("doubtful")), auto)
        conn.commit()
        if print_id is not None:
            recorded += 1
            messages.ended(conn, printer, print_id)
    if seen is not None:
        same = before if not jobs else None
        spools = print_log.loaded_spools(conn, printer["id"]).values()
        seen["start_left"] = same["start_left"] if same else {s: print_log._left(conn, s) for s in spools}
        seen["doubtful"] = doubtful
        seen["warned"] = bool(same and same.get("warned"))
        if now["status"] in ha_printers.ACTIVE and not seen["warned"]:
            missing = shortages(conn, printer["id"], seen)
            seen["warned"] = bool(missing) and messages.short(printer, seen, missing)
    return {"device": now["id"], "at": time.time(), "now": now, "seen": seen, "doubts": [d["key"] for d in current],
            "shown": [d["key"] for d in current if d["key"] in previous]}, recorded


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
        for printer_id, (printer, watch) in printers.items():
            state = states.get(str(printer_id))
            if state and state["device"] != watch["device"]:
                state = None  # autre appareil choisi : l'impression de l'ancien est oubliée
            if watch["device"] in readings:
                state, recorded = _look(conn, printer, state, readings[watch["device"]], auto, messages)
                count += recorded
            if state:
                kept[str(printer_id)] = state
            _save(path, {**{k: v for k, v in states.items() if int(k) in printers}, **kept})
        _save(path, kept)
        return count
    finally:
        conn.close()


def live(conn, data_dir: Path) -> list[dict]:
    """Ce qui se passe maintenant sur chaque imprimante suivie, d'après la dernière lecture."""
    out = []
    states = _load(Path(data_dir) / STATE_FILE)
    for p in conn.execute("SELECT * FROM printers ORDER BY id").fetchall():
        state, watch = states.get(str(p["id"])), read_watch(p["ha"])
        if state is None or watch is None or state["device"] != watch["device"] or time.time() - state["at"] > STALE_S:
            continue
        now, seen = state["now"], state["seen"]
        active = seen is not None and now["status"] in ha_printers.ACTIVE
        shown = set(state.get("shown", []))
        out.append({"printer_id": p["id"], "printer": p["name"], "status": now["status"], "name": seen["job"] if active else None,
                    "progress": seen["progress"] if active else None,
                    "active": place_code(conn, p["id"], now["active"]) if active and now["active"] else None,
                    "short": shortages(conn, p["id"], seen) if active else [],
                    "doubts": [d for d in doubts(conn, p["id"], now) if d["key"] in shown]})
    return out
