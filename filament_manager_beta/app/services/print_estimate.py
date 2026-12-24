"""Reste d'une bobine Bambu Lab d'après l'AMS : une estimation, montrée à côté du restant de l'application.

Rien n'est repris tout seul. L'AMS a déjà déduit une impression en cours ou à valider, l'application pas encore : reprendre
son chiffre à ce moment la compterait deux fois."""
from pathlib import Path

from ..errors import Conflict
from ..routers._common import now_at, spool_state
from ..routers.spools import add_event, last_event_at, require_spool
from . import print_chips, prints
from .ha_printers import ACTIVE
from .print_places import place_code


def _seen(conn, data_dir: Path, spool) -> tuple[dict, int, bool] | None:
    """(ce que l'AMS lit de cette bobine, son imprimante, elle imprime) ; None si sa puce n'y est pas lue."""
    for printer, state in prints._fresh(conn, data_dir):
        for place, seen in state["now"]["loaded"].items():
            if seen.get("empty") is not True and not place.startswith("External") \
                    and place_code(conn, printer["id"], place) == spool["location"] \
                    and print_chips.owner(conn, seen.get("chip")) == spool["id"]:
                return seen, printer["id"], state["now"]["status"] in ACTIVE
    return None


def _uncounted(conn, data_dir: Path, spool_id: int, printer_id: int) -> bool:
    """Une impression a pu servir cette bobine sans être encore retirée de son restant. À valider, elle peut être notée sans
    bobine, ou avec une autre : c'est en la validant que la personne choisit la bonne."""
    if conn.execute("SELECT 1 FROM prints p JOIN print_lines l ON l.print_id = p.id WHERE p.status = 'attente'"
                    " AND (p.printer_id = ? OR l.spool_id = ? OR l.spool_id IS NULL)", (printer_id, spool_id)).fetchone():
        return True
    # sa fin n'a pas été vue, même sur une autre imprimante, éteinte depuis longtemps
    for key, state in prints._load(Path(data_dir) / prints.STATE_FILE).items():
        begun = (state["seen"] or {}).get("start_places", {})
        if state["seen"] and (key == str(printer_id) or any(spool == spool_id for spool, _ in begun.values())):
            return True
    return False


def estimate(conn, data_dir: Path, spool_id: int) -> dict | None:
    """{ grams, can_correct, wait, never_noted } ; None si l'AMS n'en dit rien de sûr. À 0 %, il n'en sait pas assez pour dire
    qu'elle est vide."""
    spool = require_spool(conn, spool_id)
    found = _seen(conn, data_dir, spool)
    if found is None or not found[0].get("percent"):
        return None
    seen, printer_id, printing = found
    # le pourcentage est celui d'une bobine pleine, pas du poids noté pour une bobine ajoutée déjà entamée
    full = conn.execute("SELECT nominal_net_g FROM filaments WHERE id = ?", (spool["filament_id"],)).fetchone()[0]
    initial = spool["initial_net_g"]
    grams = min(initial, seen.get("grams") or round(full * seen["percent"] / 100))
    if not grams:
        return None
    wait = printing or _uncounted(conn, data_dir, spool_id, printer_id)
    # l'AMS compte par 1 % : un écart plus petit n'en est pas un
    differs = 100 * abs(grams - spool_state(conn, spool).remaining_g) > initial
    return {"grams": grams, "can_correct": differs and not wait, "wait": wait, "never_noted": last_event_at(conn, spool_id) is None}


def correct(conn, data_dir: Path, spool_id: int, grams: int) -> dict:
    """Note ce que l'AMS estime, si c'est toujours ce qui était affiché (`grams`)."""
    now = estimate(conn, data_dir, spool_id)
    if now is None or not now["can_correct"] or now["grams"] != grams:
        raise Conflict("L'estimation de l'AMS a changé : rouvrez la fiche de la bobine")
    # jamais avant le dernier relevé : daté plus tard, il cacherait cette correction
    return add_event(conn, require_spool(conn, spool_id), max(now_at(), last_event_at(conn, spool_id) or ""), grams)
