"""Changer la bobine d'une impression déjà retirée du stock : tout devient comme si la bonne avait été notée dès le début.

L'ancienne reprend ses grammes, la nouvelle les perd, à la date de l'impression ; les restants calculés ensuite par d'autres
impressions suivent. Un restant noté à la main depuis ne bouge pas (une pesée est déjà juste), sauf si la personne le demande ;
une bobine confirmée finie reste à 0 g."""
import sqlite3

from ..errors import Conflict, Invalid, NotFound
from ..locations import ORDERED
from ..routers._common import require_row
from ..routers.spools import _stock_if_finished, require_spool, spool_out_by_id
from .print_log import _expect, _left, _ran_out, _require

NOTED, FINISHED = "notee", "finie"  # ce qui retient le restant d'une bobine depuis l'impression


def _later(conn, spool_id: int, at: str, event_id: int | None, noted_too: bool) -> tuple[list[sqlite3.Row], str | None]:
    """Relevés de la bobine après (at, event_id) qui suivent la correction, et ce qui retient les autres (NOTED, FINISHED)."""
    follow, since, held = [], None, False
    for e in conn.execute(
            "SELECT e.id, e.remaining_g, u.event_id IS NOT NULL AS unsure, l.id IS NOT NULL AS computed FROM remaining_events e"
            " LEFT JOIN unsure_empty u ON u.event_id = e.id LEFT JOIN print_lines l ON l.event_id = e.id AND l.after_g = e.remaining_g"
            " WHERE e.spool_id = ? AND (e.at > ? OR (e.at = ? AND e.id > ?)) ORDER BY e.at, e.id",
            (spool_id, at, at, float("inf") if event_id is None else event_id)).fetchall():
        finished = e["remaining_g"] == 0 and not e["unsure"]
        if finished or not e["computed"]:
            since = FINISHED if finished else NOTED
            held = held or not noted_too
        if not held and not finished:
            follow.append(e)
    return follow, since


def _set_unsure(conn, event_id: int, unsure: bool) -> None:
    """Un restant arrivé à 0 g par le calcul est à vérifier."""
    if unsure:
        conn.execute("INSERT OR IGNORE INTO unsure_empty(event_id) VALUES (?)", (event_id,))
    else:
        conn.execute("DELETE FROM unsure_empty WHERE event_id = ?", (event_id,))


def _shift(conn, spool: sqlite3.Row, events: list[sqlite3.Row], change: int) -> None:
    for e in events:
        left = min(spool["initial_net_g"], e["remaining_g"] + change)
        conn.execute("UPDATE remaining_events SET remaining_g = ? WHERE id = ?", (left, e["id"]))
        if e["computed"]:
            conn.execute("UPDATE print_lines SET after_g = ? WHERE event_id = ?", (left, e["id"]))
        _set_unsure(conn, e["id"], left == 0)


def _in_stock(conn, spool_id: int) -> sqlite3.Row:
    spool = require_spool(conn, spool_id)
    label = spool_out_by_id(conn, spool_id)["label"]
    if spool["exit_at"]:  # son coût de sortie dépend de son restant
        raise Conflict(f"« {label} » n'est plus en stock : annulez d'abord sa sortie")
    if spool["location"] == ORDERED:
        raise Conflict("Bobine commandée : rangez-la d'abord")
    return spool


def _give_back(conn, line: sqlite3.Row, noted_too: bool) -> str | None:
    """Remet les grammes de la ligne sur sa bobine."""
    spool = _in_stock(conn, line["spool_id"])
    event = conn.execute("SELECT * FROM remaining_events WHERE id = ?", (line["event_id"],)).fetchone()
    if event is None:  # rien n'avait pu être retiré, ou relevé supprimé à la main : les grammes y sont déjà
        return None
    ours = event["remaining_g"] == line["after_g"]  # sinon, corrigé à la main depuis : c'est un restant noté
    events, since = _later(conn, spool["id"], event["at"], event["id"] if ours else event["id"] - 1, noted_too)
    if ours:
        conn.execute("DELETE FROM remaining_events WHERE id = ?", (event["id"],))
    _shift(conn, spool, events, line["removed_g"])
    return since


def _take(conn, line: sqlite3.Row, spool_id: int, at: str, wanted: int, noted_too: bool) -> str | None:
    """Retire `wanted` grammes de la bobine à la date `at`, ou ce qu'il y a, et la note sur la ligne."""
    spool, out = _in_stock(conn, spool_id), spool_out_by_id(conn, spool_id)
    before = conn.execute("SELECT remaining_g FROM remaining_events WHERE spool_id = ? AND at <= ? ORDER BY at DESC, id DESC LIMIT 1",
                          (spool_id, at)).fetchone()
    level = before["remaining_g"] if before else spool["initial_net_g"]
    events, since = _later(conn, spool_id, at, None, noted_too)
    removed = min([wanted, level, *(e["remaining_g"] for e in events)])
    if removed <= 0:
        raise Conflict(f"« {out['label']} » était déjà à 0 g selon l'appli : corrigez d'abord ses relevés")
    _shift(conn, spool, events, -removed)
    after = level - removed
    event_id = conn.execute("INSERT INTO remaining_events(spool_id, at, remaining_g) VALUES (?, ?, ?)", (spool_id, at, after)).lastrowid
    _set_unsure(conn, event_id, after == 0 and not _ran_out(conn, line["id"], spool_id))
    conn.execute("UPDATE print_lines SET spool_id = ?, grams = ?, removed_g = ?, event_id = ?, after_g = ?, label = ?, color_hex = ? WHERE id = ?",
                 (spool_id, wanted, removed, event_id, after, out["label"], out["color_hex"], line["id"]))
    return since


def change_spool(conn, print_id: int, line_id: int, spool_id: int, also: set[int]) -> dict:
    """Met `spool_id` à la place de la bobine de la ligne. `also` : bobines dont un restant noté à la main depuis est corrigé
    aussi. Renvoie les grammes déplacés et, par bobine, le restant avant et après. Tout ou rien (transaction de l'appelant)."""
    p = _require(conn, print_id, "retiree")
    line = require_row(conn, "print_lines", line_id, "Bobine de l'impression")
    if line["print_id"] != print_id:
        raise NotFound("Bobine de l'impression introuvable")
    if line["spool_id"] == spool_id:
        raise Invalid("C'est déjà la bobine de cette impression")
    # à 0 g, il en manquait peut-être : le poids demandé compte
    wanted = max(line["grams"] or 0, line["removed_g"] or 0) if line["after_g"] == 0 else line["removed_g"]
    if not wanted:
        raise Invalid("Aucun gramme n'a été retiré de cette bobine")
    ids = [i for i in (line["spool_id"], spool_id) if i is not None]
    require_spool(conn, spool_id)
    before, since = {i: _left(conn, i) for i in ids}, {}
    if line["spool_id"] is not None:  # sinon supprimée : plus rien à lui rendre
        since[line["spool_id"]] = _give_back(conn, line, line["spool_id"] in also)
    since[spool_id] = _take(conn, line, spool_id, p["ended_at"], wanted, spool_id in also)
    spools = []
    for i in ids:
        _stock_if_finished(conn, i)
        out = spool_out_by_id(conn, i)
        _expect(conn, i, out["remaining_g"] - before[i])
        spools.append({"id": i, "label": out["label"], "before_g": before[i], "after_g": out["remaining_g"], "since": since[i]})
    conn.execute("UPDATE print_lines SET left_g = ? WHERE id = ?", (spools[-1]["after_g"], line_id))
    removed = conn.execute("SELECT removed_g FROM print_lines WHERE id = ?", (line_id,)).fetchone()[0]
    return {"wanted": wanted, "grams": removed, "spools": spools}
