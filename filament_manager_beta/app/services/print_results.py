"""Impressions réussies et ratées : marquer, et compter grammes et coût, par période ou par bobine.

Une impression arrêtée est toujours ratée ; une impression terminée est réussie, sauf si la personne la marque ratée
(failed_prints). Seules comptent celles retirées du stock."""
import sqlite3

from ..errors import Conflict
from ..routers._common import require_row
from .ledger import in_period, spool_costs

WHAT = "Impression"  # « … introuvable »
ALWAYS_FAILED = "Une impression arrêtée est toujours ratée"


def failed_ids(conn) -> set[int]:
    """Impressions ratées."""
    return {r[0] for r in conn.execute("SELECT id FROM prints WHERE completed = 0 UNION SELECT print_id FROM failed_prints")}


def mark(conn, print_id: int, failed: bool) -> None:
    """Marque une impression terminée ratée ou réussie."""
    if not require_row(conn, "prints", print_id, WHAT)["completed"]:
        if not failed:
            raise Conflict(ALWAYS_FAILED)
    elif failed:
        conn.execute("INSERT OR IGNORE INTO failed_prints(print_id) VALUES (?)", (print_id,))
    else:
        conn.execute("DELETE FROM failed_prints WHERE print_id = ?", (print_id,))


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
        "SELECT p.id, p.name, p.ended_at, p.completed, l.spool_id, l.removed_g, l.label, l.color_hex"
        " FROM prints p JOIN print_lines l ON l.print_id = p.id WHERE p.status = 'retiree' AND l.removed_g IS NOT NULL"
        " AND (? IS NULL OR l.spool_id = ?) ORDER BY p.ended_at DESC, p.id DESC, l.id", (spool_id, spool_id)).fetchall()


def _figures(rows: list[sqlite3.Row], failed: set[int], costs: dict[int, int]) -> dict:
    """{ done, failed } : impressions, grammes et coût de ces lignes."""
    out = {}
    for key, wanted in (("done", False), ("failed", True)):
        mine = [r for r in rows if (r["id"] in failed) is wanted]
        prices = [line_cost(r["removed_g"], r["spool_id"], costs) for r in mine if r["removed_g"]]
        out[key] = {"count": len({r["id"] for r in mine}), "grams": sum(r["removed_g"] for r in mine),
                    "cost_cents": sum(c for c in prices if c is not None), "unknown_cost": None in prices}
    return out


def for_period(conn, start: str | None, end: str | None) -> dict:
    """Chiffres de la période (`end` exclu), et de chaque bobine : celles qui ont le plus de grammes ratés d'abord."""
    rows, failed, costs = [r for r in _removed(conn) if in_period(r["ended_at"], start, end)], failed_ids(conn), known_costs(conn)
    by_spool: dict = {}
    for r in rows:  # bobine supprimée : reconnue à son nom
        by_spool.setdefault(r["spool_id"] or r["label"], []).append(r)
    spools = [{"spool_id": rs[0]["spool_id"], "label": rs[0]["label"], "color_hex": rs[0]["color_hex"], **_figures(rs, failed, costs)}
              for rs in by_spool.values()]
    spools.sort(key=lambda s: (-s["failed"]["grams"], -s["failed"]["count"], -s["done"]["grams"]))
    return {**_figures(rows, failed, costs), "spools": spools}


def failed_lines(conn) -> list[tuple[str, int | None, int, int]]:
    """(fin, bobine, grammes, coût) de chaque retrait d'une impression ratée ; coût 0 si le prix est inconnu."""
    failed, costs = failed_ids(conn), known_costs(conn)
    return [(r["ended_at"], r["spool_id"], r["removed_g"], line_cost(r["removed_g"], r["spool_id"], costs) or 0)
            for r in _removed(conn) if r["id"] in failed]


def for_spool(conn, spool_id: int) -> dict:
    """Chiffres d'une bobine et ses impressions, la plus récente d'abord ; grammes et coût de cette bobine seule."""
    rows, failed = _removed(conn, spool_id), failed_ids(conn)
    prints: dict[int, dict] = {}
    for r in rows:
        p = prints.setdefault(r["id"], {"id": r["id"], "name": r["name"], "ended_at": r["ended_at"], "completed": bool(r["completed"]),
                                        "failed": r["id"] in failed, "grams": 0})
        p["grams"] += r["removed_g"]
    return {**_figures(rows, failed, known_costs(conn)), "prints": list(prints.values())}
