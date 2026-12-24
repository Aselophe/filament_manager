"""Résultat des impressions : le noter, et compter grammes et coût de chacun, par période ou par bobine.

Une impression arrêtée est toujours ratée ; une impression terminée est réussie, sauf si la personne choisit un autre
résultat (table print_results) ou, retirée toute seule, n'a pas répondu (table unanswered_prints). Seules comptent celles retirées du stock."""
import sqlite3
from typing import Literal, get_args

from ..errors import Conflict
from ..routers._common import require_row
from . import print_trace
from .ledger import in_period, spool_costs

WHAT = "Impression"  # « … introuvable »
Result = Literal["reussie", "defauts", "ratee", "test"]  # defauts : terminée, utilisable quand même
UNANSWERED = "sans_reponse"  # terminée, la personne n'a pas dit comment est la pièce
Shown = Literal[Result, "sans_reponse"]
RESULTS = (*get_args(Result), UNANSWERED)
OPEN_QUESTIONS = 3  # messages de fin gardés sur l'accueil
ALWAYS_FAILED = "Une impression arrêtée est toujours ratée"


def results(conn) -> dict[int, str]:
    """{ impression : résultat } de celles qui ne sont pas réussies."""
    return {**{r[0]: UNANSWERED for r in conn.execute("SELECT print_id FROM unanswered_prints")},
            **dict(conn.execute("SELECT print_id, result FROM print_results").fetchall()),
            **{r[0]: "ratee" for r in conn.execute("SELECT id FROM prints WHERE completed = 0")}}


def mark(conn, print_id: int, result: Result) -> None:
    """Note le résultat d'une impression terminée."""
    if not require_row(conn, "prints", print_id, WHAT)["completed"]:
        if result != "ratee":
            raise Conflict(ALWAYS_FAILED)
        return
    conn.execute("DELETE FROM print_results WHERE print_id = ?", (print_id,))
    answered(conn, print_id)
    if result != "reussie":
        conn.execute("INSERT INTO print_results(print_id, result) VALUES (?, ?)", (print_id, result))


def ask(conn, print_id: int) -> None:
    """Retirée toute seule et terminée : sans réponse jusqu'à ce que la personne en donne une (voir mark)."""
    conn.execute("INSERT OR IGNORE INTO unanswered_prints(print_id) SELECT id FROM prints WHERE id = ? AND completed = 1", (print_id,))


def answered(conn, print_id: int) -> None:
    conn.execute("DELETE FROM unanswered_prints WHERE print_id = ?", (print_id,))


def close_older(conn) -> None:
    """Ferme pour de bon les questions plus anciennes que les dernières ; celles dont rien n'est encore retiré restent."""
    conn.execute("INSERT OR IGNORE INTO seen_prints(print_id) SELECT id FROM prints WHERE status = 'retiree' AND auto = 1 AND id NOT IN"
                 " (SELECT id FROM prints WHERE status = 'attente' OR (status = 'retiree' AND auto = 1"
                 " AND id NOT IN (SELECT print_id FROM seen_prints)) ORDER BY id DESC LIMIT ?)", (OPEN_QUESTIONS,))


def seen(conn, print_id: int) -> None:
    """La personne a répondu au message de fin : l'accueil ne le montre plus."""
    require_row(conn, "prints", print_id, WHAT)
    close_older(conn)  # avant : sinon une plus ancienne prendrait sa place
    conn.execute("INSERT OR IGNORE INTO seen_prints(print_id) VALUES (?)", (print_id,))


def known_costs(conn) -> dict[int, int]:
    """Coût au kilo des bobines dont le prix est connu."""
    known = {r[0] for r in conn.execute("SELECT id FROM spools WHERE price_cents IS NOT NULL")}
    return {i: c["cost_per_kg_cents"] for i, c in spool_costs(conn).items() if i in known}


def line_cost(grams: int, spool_id: int | None, costs: dict[int, int]) -> int | None:
    """Coût des grammes retirés d'une bobine ; None si son prix est inconnu."""
    return int(grams * costs[spool_id] / 1000 + 0.5) if spool_id in costs else None


def _removed(conn, spool_id: int | None = None) -> list[sqlite3.Row]:
    """Lignes des impressions retirées du stock, la plus récente d'abord. removed_g peut valoir 0 : bobine déjà à 0 g."""
    return conn.execute(
        "SELECT p.id, p.name, p.started_at, p.ended_at, p.completed, p.reason, l.id AS line_id, l.spool_id, l.removed_g, l.label, l.color_hex"
        " FROM prints p JOIN print_lines l ON l.print_id = p.id WHERE p.status = 'retiree' AND l.removed_g IS NOT NULL"
        " AND (? IS NULL OR l.spool_id = ?) ORDER BY p.ended_at DESC, p.id DESC, l.id", (spool_id, spool_id)).fetchall()


def _figures(rows: list[sqlite3.Row], marks: dict[int, str], costs: dict[int, int]) -> dict:
    """{ résultat : impressions, grammes et coût de ces lignes }, pour chaque résultat."""
    out = {}
    for result in RESULTS:
        mine = [r for r in rows if marks.get(r["id"], "reussie") == result]
        prices = [line_cost(r["removed_g"], r["spool_id"], costs) for r in mine if r["removed_g"]]
        out[result] = {"count": len({r["id"] for r in mine}), "grams": sum(r["removed_g"] for r in mine),
                       "cost_cents": sum(c for c in prices if c is not None), "unknown_cost": None in prices}
    return out


def for_period(conn, start: str | None, end: str | None) -> dict:
    """Chiffres de la période (`end` exclu), et de chaque bobine : celles qui ont le plus de grammes ratés d'abord."""
    rows, marks, costs = [r for r in _removed(conn) if in_period(r["ended_at"], start, end)], results(conn), known_costs(conn)
    by_spool: dict = {}
    for r in rows:  # bobine supprimée : reconnue à son nom
        by_spool.setdefault(r["spool_id"] or r["label"], []).append(r)
    spools = [{"spool_id": rs[0]["spool_id"], "label": rs[0]["label"], "color_hex": rs[0]["color_hex"], **_figures(rs, marks, costs)}
              for rs in by_spool.values()]
    spools.sort(key=lambda s: (-s["ratee"]["grams"], -s["ratee"]["count"], -s["reussie"]["grams"]))
    return {**_figures(rows, marks, costs), "spools": spools}


def removed_lines(conn) -> list[tuple[str, str, int | None, int, int]]:
    """(résultat, fin, bobine, grammes, coût) de chaque retrait d'une impression ; coût 0 si le prix est inconnu."""
    marks, costs = results(conn), known_costs(conn)
    return [(marks.get(r["id"], "reussie"), r["ended_at"], r["spool_id"], r["removed_g"],
             line_cost(r["removed_g"], r["spool_id"], costs) or 0) for r in _removed(conn)]


def for_spool(conn, spool_id: int) -> dict:
    """Chiffres d'une bobine et ses impressions, la plus récente d'abord ; grammes et coût de cette bobine seule."""
    rows, marks = _removed(conn, spool_id), results(conn)
    prints: dict[int, dict] = {}
    for r in rows:
        if r["id"] not in prints:
            used = print_trace.print_conditions(conn, r["id"])
            prints[r["id"]] = {"id": r["id"], "name": r["name"], "ended_at": r["ended_at"], "completed": bool(r["completed"]),
                               **print_trace.times(r, used), "conditions": print_trace.shown(used), "settings": print_trace.line_settings(conn, r["line_id"]),
                               "result": marks.get(r["id"], "reussie"), "grams": 0}
        prints[r["id"]]["grams"] += r["removed_g"]
    return {**_figures(rows, marks, known_costs(conn)), "prints": list(prints.values())}
