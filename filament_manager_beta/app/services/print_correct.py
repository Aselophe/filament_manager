"""Changer la bobine ou les grammes d'une impression déjà retirée du stock, ou annuler ce retrait : tout devient comme si le
bon choix avait été noté dès le début.

L'ancienne reprend ses grammes, la nouvelle les perd, à la date de l'impression ; les restants calculés ensuite par d'autres
impressions suivent. Un restant noté à la main depuis ne bouge pas (une pesée est déjà juste), sauf si la personne le demande ;
une bobine confirmée finie reste à 0 g."""
import math
import sqlite3

from ..errors import Conflict, Invalid, NotFound
from ..locations import ORDERED
from ..routers._common import require_row
from ..routers.spools import _stock_if_finished, require_spool, spool_out_by_id
from . import print_trace
from .print_results import answered
from .print_log import WHAT, _expect, _exited, _left, _quick, _ran_out, _require

NOTED, FINISHED = "notee", "finie"  # ce qui retient le restant d'une bobine depuis l'impression


def _wanted(line: sqlite3.Row) -> int:
    """Grammes demandés. Arrivée à 0 g, il en manquait peut-être : `grams` garde alors le poids demandé (voir print_log.remove)."""
    removed = line["removed_g"] or 0
    return max(line["grams"] or 0, removed) if line["after_g"] == 0 else removed


def _later(conn, spool_id: int, at: str, event_id: float, ended_at: str, noted_too: bool) -> tuple[list[sqlite3.Row], str | None]:
    """Relevés de la bobine après (at, event_id) qui suivent la correction, dans l'ordre, et ce qui retient les autres (NOTED,
    FINISHED). Avec eux, sans relevé, les impressions finies après `ended_at` où rien n'avait pu être retiré."""
    follow, since, held = [], None, False
    for e in conn.execute(
            "SELECT * FROM (SELECT e.id, e.at, e.remaining_g, u.event_id IS NOT NULL AS unsure, l.id AS line_id, l.grams, l.removed_g, l.after_g"
            " FROM remaining_events e LEFT JOIN unsure_empty u ON u.event_id = e.id"
            " LEFT JOIN print_lines l ON l.event_id = e.id AND l.after_g = e.remaining_g"
            " WHERE e.spool_id = :spool AND (e.at > :at OR (e.at = :at AND e.id > :event))"
            " UNION ALL SELECT NULL, MAX(p.ended_at, :at), 0, 1, l.id, l.grams, 0, 0 FROM print_lines l JOIN prints p ON p.id = l.print_id"
            " WHERE l.spool_id = :spool AND p.status = 'retiree' AND l.event_id IS NULL AND l.removed_g = 0 AND l.grams > 0"
            " AND p.ended_at > :ended) ORDER BY at, id IS NULL, id, line_id",
            {"spool": spool_id, "at": at, "event": event_id, "ended": ended_at}).fetchall():
        finished = e["remaining_g"] == 0 and not e["unsure"]
        if finished or e["line_id"] is None:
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


def _add_reading(conn, spool_id: int, at: str, left: int) -> int:
    return conn.execute("INSERT INTO remaining_events(spool_id, at, remaining_g) VALUES (?, ?, ?)", (spool_id, at, left)).lastrowid


def _replay(conn, spool: sqlite3.Row, events: list[sqlite3.Row], change: int) -> int:
    """Refait ces relevés pour une bobine qui avait `change` grammes de plus (ou de moins) avant eux. Une impression à qui il
    en manquait prend ce qu'elle peut ; à qui il en manque maintenant, elle en perd. Renvoie ce que les impressions ont perdu."""
    lost = 0
    for e in events:
        if not change:
            break
        left = min(spool["initial_net_g"], e["remaining_g"] + change)
        event_id = e["id"]
        if e["line_id"] is not None:
            wanted = _wanted(e)
            more = min(left, wanted - e["removed_g"]) if left > 0 else max(left, -e["removed_g"])
            left -= more
            lost -= min(0, more)
            if event_id is None:
                if not more:
                    continue
                event_id = _add_reading(conn, spool["id"], e["at"], left)
            conn.execute("UPDATE print_lines SET grams = CASE WHEN ? = 0 THEN ? ELSE grams END, removed_g = removed_g + ?, after_g = ?,"
                         " event_id = ? WHERE id = ?", (left, wanted, more, left, event_id, e["line_id"]))
        left = max(0, left)
        conn.execute("UPDATE remaining_events SET remaining_g = ? WHERE id = ?", (left, event_id))
        _set_unsure(conn, event_id, left == 0)
        change = left - e["remaining_g"]
    return lost


def _in_stock(conn, spool_id: int) -> sqlite3.Row:
    spool = require_spool(conn, spool_id)
    label = spool_out_by_id(conn, spool_id)["label"]
    if spool["exit_at"]:  # son coût de sortie dépend de son restant
        raise Conflict(f"« {label} » n'est plus en stock : annulez d'abord sa sortie")
    if spool["location"] == ORDERED:
        raise Conflict("Bobine commandée : rangez-la d'abord")
    return spool


def _give_back(conn, line: sqlite3.Row, ended_at: str, noted_too: bool) -> str | None:
    """Remet les grammes de la ligne sur sa bobine."""
    spool = _in_stock(conn, line["spool_id"])
    # la ligne n'est plus à cette bobine : elle ne doit pas être refaite avec les suivantes
    conn.execute("UPDATE print_lines SET spool_id = NULL, event_id = NULL WHERE id = ?", (line["id"],))
    event = conn.execute("SELECT * FROM remaining_events WHERE id = ?", (line["event_id"],)).fetchone()
    if event is None:  # rien n'avait pu être retiré, ou relevé supprimé à la main : seuls les suivants comptent encore ces grammes
        events, since = _later(conn, spool["id"], ended_at, math.inf, ended_at, noted_too)
    elif event["remaining_g"] == line["after_g"]:
        events, since = _later(conn, spool["id"], event["at"], event["id"], ended_at, noted_too)
        conn.execute("DELETE FROM remaining_events WHERE id = ?", (event["id"],))
    else:  # corrigé à la main depuis : c'est un restant noté
        events, since = _later(conn, spool["id"], event["at"], event["id"] - 1, ended_at, noted_too)
    if event is not None and _ran_out(conn, line["id"], spool["id"]) and event["remaining_g"] == 0:
        _replay(conn, spool, events, _level(conn, spool, event["at"], event["id"]))  # vidée pour de bon : tout ce qu'elle avait
    else:
        _replay(conn, spool, events, line["removed_g"])
    return since


def _take(conn, line: sqlite3.Row, spool_id: int, at: str, wanted: int, noted_too: bool) -> tuple[str | None, int]:
    """Retire `wanted` grammes de la bobine à la date `at`, ou ce qu'il y a, et la note sur la ligne. Renvoie aussi les
    grammes qui manquent, à cette impression ou aux suivantes."""
    spool, out = _in_stock(conn, spool_id), spool_out_by_id(conn, spool_id)
    before = conn.execute("SELECT remaining_g FROM remaining_events WHERE spool_id = ? AND at <= ? ORDER BY at DESC, id DESC LIMIT 1",
                          (spool_id, at)).fetchone()
    level = before["remaining_g"] if before else spool["initial_net_g"]
    if not level:
        raise Conflict(f"« {out['label']} » était déjà à 0 g selon l'appli : corrigez d'abord ses relevés")
    removed = min(wanted, level)
    events, since = _later(conn, spool_id, at, math.inf, at, noted_too)
    lost = _replay(conn, spool, events, -removed)
    after = level - removed
    event_id = _add_reading(conn, spool_id, at, after)
    print_trace.spool_replaced(conn, line["id"], line["spool_id"], spool_id, again=False)
    _set_unsure(conn, event_id, after == 0 and not _ran_out(conn, line["id"], spool_id))
    conn.execute("UPDATE print_lines SET spool_id = ?, grams = ?, removed_g = ?, event_id = ?, after_g = ?, label = ?, color_hex = ? WHERE id = ?",
                 (spool_id, wanted, removed, event_id, after, out["label"], out["color_hex"], line["id"]))
    return since, wanted - removed + lost


def change_spool(conn, print_id: int, line_id: int, spool_id: int, also: set[int]) -> dict:
    """Met `spool_id` à la place de la bobine de la ligne. `also` : bobines dont un restant noté à la main depuis est corrigé
    aussi. Renvoie les grammes de l'impression, ceux qui manquent sur la nouvelle bobine et, par bobine, le restant avant et après. Tout ou rien (transaction de l'appelant)."""
    p = _require(conn, print_id, "retiree")
    line = require_row(conn, "print_lines", line_id, "Bobine de l'impression")
    if line["print_id"] != print_id:
        raise NotFound("Bobine de l'impression introuvable")
    if line["spool_id"] == spool_id:
        raise Invalid("C'est déjà la bobine de cette impression")
    wanted = _wanted(line)
    if not wanted:
        raise Invalid("Aucun gramme n'a été retiré de cette bobine")
    ids = [i for i in (line["spool_id"], spool_id) if i is not None]
    require_spool(conn, spool_id)
    before, since = {i: _left(conn, i) for i in ids}, {}
    if line["spool_id"] is not None:  # sinon supprimée : plus rien à lui rendre
        since[line["spool_id"]] = _give_back(conn, line, p["ended_at"], line["spool_id"] in also)
    since[spool_id], missing = _take(conn, line, spool_id, p["ended_at"], wanted, spool_id in also)
    spools = []
    for i in ids:
        _stock_if_finished(conn, i)
        out = spool_out_by_id(conn, i)
        if not _quick(p):
            _expect(conn, i, out["remaining_g"] - before[i])
        spools.append({"id": i, "label": out["label"], "before_g": before[i], "after_g": out["remaining_g"], "since": since[i]})
    conn.execute("UPDATE print_lines SET left_g = ? WHERE id = ?", (spools[-1]["after_g"], line_id))
    return {"grams": wanted, "missing": missing, "spools": spools}


# ---------- Corriger les grammes ----------

def _kept(conn, spool_id: int, since: str | None) -> list[str]:
    """Nom de la bobine si son restant n'a pas suivi, parce qu'il a été noté depuis."""
    return [spool_out_by_id(conn, spool_id)["label"]] if since else []


def _regram(conn, line: sqlite3.Row, ended_at: str, wanted: int) -> str | None:
    """Retire `wanted` grammes au lieu de ceux de la ligne, à la même place dans les relevés de sa bobine."""
    spool, removed = _in_stock(conn, line["spool_id"]), line["removed_g"] or 0
    event = conn.execute("SELECT * FROM remaining_events WHERE id = ?", (line["event_id"],)).fetchone()
    if event is not None and event["remaining_g"] != line["after_g"]:  # corrigé à la main : c'est un restant noté
        conn.execute("UPDATE print_lines SET grams = ?, removed_g = ? WHERE id = ?", (wanted, wanted, line["id"]))
        return NOTED
    if event is not None and event["remaining_g"] == 0 and _ran_out(conn, line["id"], spool["id"]):  # vue se vider : elle reste finie
        conn.execute("UPDATE print_lines SET grams = ?, removed_g = ? WHERE id = ?",
                     (wanted, min(wanted, _level(conn, spool, event["at"], event["id"])), line["id"]))
        return FINISHED
    at, event_id = (event["at"], event["id"]) if event is not None else (ended_at, math.inf)
    level = event["remaining_g"] + removed if event is not None else _level(conn, spool, ended_at)
    taken = min(wanted, level)
    after = level - taken
    # la ligne ne doit pas être refaite avec les suivantes
    conn.execute("UPDATE print_lines SET spool_id = NULL, event_id = NULL WHERE id = ?", (line["id"],))
    events, since = _later(conn, spool["id"], at, event_id, ended_at, False)
    if event is not None:
        conn.execute("DELETE FROM remaining_events WHERE id = ?", (event["id"],))
        # même numéro : il garde son rang parmi les relevés de la même seconde
        conn.execute("INSERT INTO remaining_events(id, spool_id, at, remaining_g) VALUES (?, ?, ?, ?)", (event["id"], spool["id"], at, after))
    else:
        event_id = _add_reading(conn, spool["id"], at, after)
    _replay(conn, spool, events, removed - taken)
    _set_unsure(conn, event_id, after == 0)
    conn.execute("UPDATE print_lines SET spool_id = ?, event_id = ?, removed_g = ?, after_g = ? WHERE id = ?",
                 (spool["id"], event_id, taken, after, line["id"]))
    if after == 0:  # il en manquait peut-être (voir _wanted)
        conn.execute("UPDATE print_lines SET grams = ? WHERE id = ?", (wanted, line["id"]))
    return since


def _level(conn, spool: sqlite3.Row, at: str, before_id: float = math.inf) -> int:
    """Restant de la bobine juste après cette date, ou juste avant le relevé `before_id` de cette date."""
    row = conn.execute("SELECT remaining_g FROM remaining_events WHERE spool_id = ? AND (at < ? OR at = ? AND id < ?)"
                       " ORDER BY at DESC, id DESC LIMIT 1", (spool["id"], at, at, before_id)).fetchone()
    return row["remaining_g"] if row else spool["initial_net_g"]


def change_grams(conn, print_id: int, wanted: dict[int, int]) -> list[str]:
    """{ ligne : grammes vraiment utilisés }. Renvoie les bobines dont le restant, noté depuis, n'a pas bougé. Tout ou rien
    (transaction de l'appelant)."""
    p = _require(conn, print_id, "retiree")
    lines = {l["id"]: l for l in conn.execute("SELECT * FROM print_lines WHERE print_id = ? ORDER BY id", (print_id,))}
    if not set(wanted) <= set(lines):
        raise NotFound("Bobine de l'impression introuvable")
    if not any(wanted.get(i, _wanted(l)) for i, l in lines.items()):
        raise Invalid("Pour tout remettre, choisissez « Annuler le retrait »")
    kept = []
    for i, grams in wanted.items():
        line = conn.execute("SELECT * FROM print_lines WHERE id = ?", (i,)).fetchone()  # relue : la ligne d'avant a pu la refaire
        if grams == _wanted(line):
            continue
        if line["spool_id"] is None:  # supprimée : seul le chiffre de l'impression change
            conn.execute("UPDATE print_lines SET removed_g = ?, after_g = NULL WHERE id = ?", (grams, i))
            continue
        before = _left(conn, line["spool_id"])
        kept += _kept(conn, line["spool_id"], _regram(conn, line, p["ended_at"], grams))
        _stock_if_finished(conn, line["spool_id"])
        if not _quick(p):
            _expect(conn, line["spool_id"], _left(conn, line["spool_id"]) - before)
    return list(dict.fromkeys(kept))


# ---------- Annuler ----------

def undo(conn, print_id: int) -> list[str]:
    """Remet les grammes retirés, ou reprend une impression ignorée : elle est de nouveau à valider. Renvoie les bobines dont le
    restant, noté depuis, n'a pas bougé."""
    p = _require(conn, print_id, "retiree", "ignoree")
    kept = []
    if p["status"] == "retiree":
        if label := _exited(conn, print_id):
            raise Conflict(f"Impossible d'annuler : « {label} » n'est plus en stock")
        for i in [r[0] for r in conn.execute("SELECT id FROM print_lines WHERE print_id = ? AND removed_g IS NOT NULL ORDER BY id DESC", (print_id,))]:
            line = conn.execute("SELECT * FROM print_lines WHERE id = ?", (i,)).fetchone()
            spool_id = line["spool_id"]
            if spool_id is None or not (line["removed_g"] or line["event_id"]):
                continue
            before = _left(conn, spool_id)
            kept += _kept(conn, spool_id, _give_back(conn, line, p["ended_at"], False))
            conn.execute("UPDATE print_lines SET spool_id = ? WHERE id = ?", (spool_id, i))
            if not _quick(p):
                change = _left(conn, spool_id) - before
                _expect(conn, spool_id, change)
                conn.execute("UPDATE print_lines SET left_g = left_g + ? WHERE id = ?", (line["removed_g"] - change, i))
        conn.execute("DELETE FROM print_lines WHERE print_id = ? AND added = 1", (print_id,))
        conn.execute("UPDATE print_lines SET grams = COALESCE(grams, removed_g), removed_g = NULL WHERE print_id = ?", (print_id,))
    answered(conn, print_id)  # la question se posera en validant
    conn.execute("UPDATE prints SET status = 'attente', auto = 0 WHERE id = ?", (print_id,))
    return list(dict.fromkeys(kept))


def forget(conn, print_id: int) -> None:
    """Efface une impression notée à la main par erreur et remet ses grammes, comme si elle n'avait jamais été notée."""
    if not require_row(conn, "prints", print_id, WHAT)["manual"]:
        raise Conflict("Seule une impression notée à la main peut être effacée")
    _require(conn, print_id, "retiree")
    if kept := undo(conn, print_id):
        raise Conflict(f"Impossible d'annuler : le restant de « {kept[0]} » a changé depuis")
    conn.execute("DELETE FROM prints WHERE id = ?", (print_id,))
