"""Calculs de coûts purs : répartition des frais, FIFO, arrondis. Stdlib uniquement."""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Lot:
    spool_id: int
    purchase_date: str
    initial_g: int
    cost_cents: int


@dataclass(frozen=True)
class Outflow:
    at: str
    seq: int
    spool_id: int
    grams: int
    kind: str  # conso | vendue | donnee | jetee


def allocate_fees(total_cents: int, prices_cents: list[int]) -> list[int]:
    """Répartit total_cents au prorata des prix (plus fort reste, égalité -> indice le plus petit).

    Somme des prix nulle -> parts égales. La somme du résultat vaut toujours total_cents.
    """
    n = len(prices_cents)
    if n == 0:
        return []
    weights = list(prices_cents)
    if sum(weights) == 0:
        weights = [1] * n
    s = sum(weights)
    shares = [total_cents * w // s for w in weights]
    rems = [total_cents * w % s for w in weights]
    left = total_cents - sum(shares)
    order = sorted(range(n), key=lambda i: (-rems[i], i))
    for i in order[:left]:
        shares[i] += 1
    return shares


def _sorted_lots(lots: list[Lot]) -> list[Lot]:
    return sorted(lots, key=lambda l: (l.purchase_date, l.spool_id))


def fifo_allocation(lots: list[Lot], consumed_g: int) -> dict[int, int]:
    """Grammes imputés à chaque spool_id, du lot le plus ancien au plus récent."""
    remaining = max(0, consumed_g)
    result: dict[int, int] = {}
    for lot in _sorted_lots(lots):
        take = min(remaining, lot.initial_g)
        result[lot.spool_id] = take
        remaining -= take
    return result


def fifo_cost(lots: list[Lot], consumed_g: int) -> Fraction:
    """Coût FIFO exact (en centimes) de consumed_g grammes, borné à [0, Σ initial_g]."""
    remaining = max(0, consumed_g)
    total = Fraction(0)
    for lot in _sorted_lots(lots):
        if remaining <= 0:
            break
        take = min(remaining, lot.initial_g)
        if lot.initial_g > 0:
            total += Fraction(take * lot.cost_cents, lot.initial_g)
        remaining -= take
    return total


def round_cents(x: Fraction) -> int:
    """Arrondi au centime, demi vers le haut en valeur absolue (-0.5 -> -1), sur la valeur exacte."""
    x = Fraction(x)
    sign = -1 if x < 0 else 1
    # Arithmétique entière exacte (équivaut à ROUND_HALF_UP, sans précision flottante).
    n, d = abs(x).numerator, abs(x).denominator
    return sign * ((2 * n + d) // (2 * d))


def group_key(filament_row, by_color: bool) -> tuple:
    key = (
        filament_row["brand_id"],
        (filament_row["model"] or "").casefold().strip(),
        filament_row["material_id"],
        filament_row["diameter_mm"],
    )
    if by_color:
        key += ((filament_row["color_name"] or "").casefold().strip(), bool(filament_row["translucent"]))
    return key


def outflow_costs(lots: list[Lot], outflows: list[Outflow]) -> list[Fraction]:
    """Coût FIFO de chaque mouvement (chronologique par (at, seq)), aligné sur l'ordre d'entrée."""
    order = sorted(range(len(outflows)), key=lambda i: (outflows[i].at, outflows[i].seq))
    costs: list[Fraction] = [Fraction(0)] * len(outflows)
    cumul = 0
    before = fifo_cost(lots, 0)
    for i in order:
        cumul += outflows[i].grams
        after = fifo_cost(lots, cumul)
        costs[i] = after - before
        before = after
    return costs
