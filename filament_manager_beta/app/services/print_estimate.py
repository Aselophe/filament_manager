"""Reste d'une bobine Bambu Lab d'après l'AMS : une estimation, montrée à côté du restant de l'application.

Rien n'est repris tout seul. L'AMS a déjà déduit une impression en cours ou à valider, l'application pas encore : reprendre
son chiffre à ce moment la compterait deux fois."""
from pathlib import Path

from ..errors import Conflict
from ..routers._common import now_at, spool_state
from ..routers.spools import add_event, last_event_at, require_spool
from . import print_chips, prints
from .print_places import place_code


def _seen(conn, data_dir: Path, spool) -> tuple[dict, bool] | None:
    """(ce que l'AMS lit de cette bobine, une impression est suivie sur cette imprimante) ; None si sa puce n'y est pas lue."""
    for printer, state in prints._fresh(conn, data_dir):
        for place, seen in state["now"]["loaded"].items():
            if seen.get("empty") is not True and place_code(conn, printer["id"], place) == spool["location"] \
                    and print_chips.owner(conn, seen.get("chip")) == spool["id"]:
                return seen, state["seen"] is not None
    return None


def estimate(conn, data_dir: Path, spool_id: int) -> dict | None:
    """{ grams, can_correct, wait, never_noted } ; None si l'AMS n'en dit rien de sûr. À 0 %, il n'en sait pas assez pour dire
    qu'elle est vide."""
    spool = require_spool(conn, spool_id)
    found = _seen(conn, data_dir, spool)
    if found is None or not found[0].get("percent"):
        return None
    seen, printing = found
    initial = spool["initial_net_g"]
    grams = min(initial, seen.get("grams") or round(initial * seen["percent"] / 100))
    wait = printing or conn.execute("SELECT 1 FROM print_lines l JOIN prints p ON p.id = l.print_id"
                                    " WHERE p.status = 'attente' AND l.spool_id = ?", (spool_id,)).fetchone() is not None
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
