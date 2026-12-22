"""Comptabilité : coût réel de chaque bobine ; consommations et sorties au coût de leur propre bobine.

Les montants ne sont jamais stockés : tout est recalculé à partir des faits (prix, frais,
relevés de restant, sorties).
"""
import sqlite3
from dataclasses import dataclass, field
from fractions import Fraction

from ..costing import Lot, Outflow, allocate_fees, outflow_costs, round_cents
from ..spool_state import spool_outflows


def spool_costs(conn: sqlite3.Connection) -> dict[int, dict]:
    """Par bobine : fee_share_cents, real_cost_cents (prix ou 0 + quote-part), cost_per_kg_cents.

    Les frais de chaque commande sont répartis par allocate_fees sur ses bobines dans l'ordre de id.
    """
    fees = {r["id"]: r["fees"] for r in conn.execute(
        "SELECT id, shipping_cents + customs_cents + taxes_cents + other_cents AS fees FROM orders")}
    rows = conn.execute("SELECT id, order_id, price_cents, initial_net_g FROM spools ORDER BY id").fetchall()
    by_order: dict[int, list[sqlite3.Row]] = {}
    for r in rows:
        if r["order_id"] is not None:
            by_order.setdefault(r["order_id"], []).append(r)
    share: dict[int, int] = {}
    for order_id, spools in by_order.items():
        parts = allocate_fees(fees[order_id], [s["price_cents"] or 0 for s in spools])
        share.update({s["id"]: p for s, p in zip(spools, parts)})
    out: dict[int, dict] = {}
    for r in rows:
        fee = share.get(r["id"], 0)
        real = (r["price_cents"] or 0) + fee
        per_kg = round_cents(Fraction(real * 1000, r["initial_net_g"])) if r["initial_net_g"] > 0 else 0
        out[r["id"]] = {"fee_share_cents": fee, "real_cost_cents": real, "cost_per_kg_cents": per_kg}
    return out


@dataclass
class Group:
    lots: list[Lot] = field(default_factory=list)
    spools: list[sqlite3.Row] = field(default_factory=list)  # ordre de spool id
    events: dict[int, list[tuple[int, str, int]]] = field(default_factory=dict)  # (event_id, at, g), ordre (at, id)


def load_groups(conn: sqlite3.Connection) -> dict[tuple, Group]:
    """Un groupe par bobine (clé `(spool_id,)`), avec son lot et ses relevés : chaque gramme consommé
    ou sorti est valorisé au coût de sa propre bobine."""
    costs = spool_costs(conn)
    rows = conn.execute(
        "SELECT * FROM spools ORDER BY id").fetchall()
    events: dict[int, list[tuple[int, str, int]]] = {}
    for e in conn.execute("SELECT id, spool_id, at, remaining_g FROM remaining_events ORDER BY at, id"):
        events.setdefault(e["spool_id"], []).append((e["id"], e["at"], e["remaining_g"]))
    groups: dict[tuple, Group] = {}
    for r in rows:
        g = groups.setdefault((r["id"],), Group())
        g.spools.append(r)
        g.lots.append(Lot(r["id"], r["purchase_date"], r["initial_net_g"], costs[r["id"]]["real_cost_cents"]))
        g.events[r["id"]] = events.get(r["id"], [])
    return groups


def _exit_of(spool: sqlite3.Row) -> tuple[str, str] | None:
    return (spool["exit_type"], spool["exit_at"]) if spool["exit_at"] else None


def group_movements(group: Group,
                    exit_override: dict[int, tuple[str, str] | None] | None = None
                    ) -> list[tuple[Outflow, Fraction]]:
    """Mouvements (consommations et sorties) de toutes les bobines du groupe, avec leur coût.

    `exit_override` remplace la sortie enregistrée de certaines bobines (simulation).
    """
    exit_override = exit_override or {}
    outflows: list[Outflow] = []
    for s in group.spools:
        exit = exit_override[s["id"]] if s["id"] in exit_override else _exit_of(s)
        outflows += spool_outflows(s["id"], s["initial_net_g"], group.events[s["id"]], exit)
    return list(zip(outflows, outflow_costs(group.lots, outflows)))


def exit_cost_preview(group: Group, spool_id: int, at: str) -> int:
    """Coût (centimes arrondis) qu'aurait la sortie de la bobine à l'instant `at`."""
    moves = group_movements(group, {spool_id: ("preview", at)})
    return next(round_cents(cost) for o, cost in moves if o.spool_id == spool_id and o.kind == "preview")


def exit_costs(conn: sqlite3.Connection) -> dict[int, int]:
    """Coût de sortie (centimes arrondis) de chaque bobine sortie du stock : son restant, à son coût réel."""
    return {o.spool_id: round_cents(cost) for g in load_groups(conn).values()
            for o, cost in group_movements(g) if o.kind != "conso"}


def in_period(at: str, start: str | None, end: str | None) -> bool:
    """`at` (date ou instant) appartient-il à [start, end) ? Comparaison sur la partie date YYYY-MM-DD.

    Même règle que `consumed_between` appelé avec des dates YYYY-MM-DD : un relevé du
    2026-04-01T09:00 appartient à avril.
    """
    day = at[:10]
    return (start is None or day >= start) and (end is None or day < end)


def group_stock_value(group: Group, moves: list[tuple[Outflow, Fraction]] | None = None) -> Fraction:
    """Valeur exacte (centimes, non arrondie) du stock du groupe : Σ coûts des lots − Σ coûts des mouvements.

    `moves` : résultat de `group_movements(group)` s'il est déjà calculé.
    """
    if moves is None:
        moves = group_movements(group)
    return sum((Fraction(lot.cost_cents) for lot in group.lots), Fraction(0)) - sum(
        (cost for _, cost in moves), Fraction(0))

