"""Tableau de bord, comptabilité, statistiques et exports CSV.

Tout est recalculé à chaque requête depuis les faits enregistrés. Les montants exacts (Fraction,
en centimes) sont sommés d'abord ; seul le total affiché est arrondi par `round_cents`.

Périodes : `start` / `end` au format AAAA-MM-JJ, `end` exclu, absents = sans borne. Un mouvement
appartient à la période selon la partie date de son instant (`ledger.in_period`).
"""
import csv
import io
import re
import sqlite3
from datetime import date, timedelta
from fractions import Fraction
from typing import Optional

from fastapi import APIRouter, Query
from fastapi.responses import Response

from ..costing import round_cents
from ..db import DB
from ..errors import Invalid
from ..services.ledger import (Group, group_movements, group_stock_value, in_period, load_groups,
                               spool_costs)
from ..spool_state import consumed_between
from ._common import normalize_date
from .catalog import NOZZLE_SELECT, _nozzle_out
from .lines import get_filament_spec, settings_list, warning_names
from .customers import customer_name
from .catalog import filament_label
from ..locations import ORDERED, all_locations
from .spools import SPOOL_SELECT, _spool_out
from .alerts import list_alerts

router = APIRouter()

INACTIVE = ("terminee", "sortie", "commandee")  # commandée : pas encore arrivée, hors du stock
NO_SUPPLIER = "(sans fournisseur)"
FEE_COLS = ("shipping_cents", "customs_cents", "taxes_cents", "other_cents")
BREAKDOWN_KEYS = {
    "brand": lambda r: r["brand"],
    "material": lambda r: r["material"],
    "supplier": lambda r: r["supplier"] or NO_SUPPLIER,
}
# identifiant de la marque / matière / du fournisseur d'une ligne (lien vers ses bobines) ; None sans fournisseur
BREAKDOWN_IDS = {"brand": "brand_id", "material": "material_id", "supplier": "supplier_id"}
MAX_MONTHS = 24  # au-delà, « Par mois » regroupe par année


# ---------- Aides ----------

def _period(start: Optional[str], end: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    out = []
    for name, value in (("start", start), ("end", end)):
        if value is None or not value.strip():
            out.append(None)
            continue
        try:
            out.append(normalize_date(value))
        except ValueError as exc:
            raise Invalid(f"Champ « {name} » invalide : {exc}") from None
    return out[0], out[1]


def _label(row: sqlite3.Row) -> str:
    """Libellé de la référence d'une ligne SPOOL_SELECT (même format que les fiches bobine)."""
    return filament_label(row["brand"], row["model"], row["material"], row["color_name"], row["translucent"])


def _spool_rows(conn) -> dict[int, sqlite3.Row]:
    return {r["id"]: r for r in conn.execute(SPOOL_SELECT + " ORDER BY s.id")}


def _ledger(conn) -> tuple[dict[tuple, Group], dict[tuple, list]]:
    """Groupes (un par bobine) et leurs mouvements coûtés."""
    groups = load_groups(conn)
    return groups, {key: group_movements(g) for key, g in groups.items()}


def _physical_consumed(group: Group, spool: sqlite3.Row, start: Optional[str], end: Optional[str]) -> int:
    """Grammes physiquement consommés par une bobine du groupe sur [start, end) (relevés de restant)."""
    events = [(at, g) for _, at, g in group.events[spool["id"]]]
    return consumed_between(spool["initial_net_g"], events, start, end)


def _total_stock_value(conn, groups: dict[tuple, Group], moves: dict[tuple, list]) -> int:
    """Valeur du stock ; les bobines commandées (pas encore arrivées) n'en font pas partie."""
    ordered = {r[0] for r in conn.execute("SELECT id FROM spools WHERE location = ?", (ORDERED,))}
    return round_cents(sum((group_stock_value(g, moves[k]) for k, g in groups.items() if k[0] not in ordered),
                           Fraction(0)))


# ---------- Tableau de bord ----------

def _add_value(tree: dict, path: list, spool: dict, value: Fraction) -> None:
    """Ajoute la valeur d'une bobine à chaque niveau du chemin (marque > matière > couleur…) ;
    le dernier niveau est une couleur (clé (nom sans casse, translucide))."""
    level = tree
    for depth, key in enumerate(path):
        node = level.setdefault(key, {"new": Fraction(0), "started": Fraction(0), "new_count": 0,
                                      "started_count": 0, "grams": 0, "children": {}})
        if depth == len(path) - 1:
            node.update(name=spool["color_name"], hex=spool["color_hex"], translucent=bool(spool["translucent"]))
        else:
            node["name"] = key
        new = spool["status"] == "neuve"
        node["new" if new else "started"] += value
        node["new_count" if new else "started_count"] += 1
        node["grams"] += spool["remaining_g"]
        level = node["children"]


def _value_rows(tree: dict) -> list[dict]:
    """Lignes du plus gros au plus petit montant, puis par nom ; `children` sauf au dernier niveau."""
    rows = []
    for node in tree.values():
        new, started = round_cents(node["new"]), round_cents(node["started"])
        row = {"name": node["name"], "cents": round_cents(node["new"] + node["started"]),
               "new_cents": new, "started_cents": started, "new_count": node["new_count"],
               "started_count": node["started_count"], "grams": node["grams"]}
        if "hex" in node:
            row.update(hex=node["hex"], translucent=node["translucent"])
        else:
            row["children"] = _value_rows(node["children"])
        rows.append(row)
    return sorted(rows, key=lambda r: (-r["cents"], r["name"].casefold()))


@router.get("/dashboard")
def dashboard(conn: DB):
    costs = spool_costs(conn)
    spools = [_spool_out(conn, r, costs) for r in _spool_rows(conn).values()]
    active = [s for s in spools if s["status"] not in INACTIVE]
    mounted_row = conn.execute(NOZZLE_SELECT + " WHERE n.mounted = 1 ORDER BY n.id").fetchone()
    mounted = _nozzle_out(mounted_row) if mounted_row else None

    # réserve de chaque référence : bobines neuves (hors celle de la place) et commandées
    reserve: dict[int, dict] = {}
    for s in spools:
        r = reserve.setdefault(s["filament_id"], {"new": 0, "ordered": 0})
        if s["status"] == "neuve":
            r["new"] += 1
        elif s["status"] == "commandee":
            r["ordered"] += 1

    def with_settings(spool: dict) -> dict:
        settings = None
        if mounted is not None:
            settings = next((p for p in settings_list(conn, spool["filament_id"])
                             if p["nozzle_id"] == mounted["id"]), None)
        r = reserve.get(spool["filament_id"], {"new": 0, "ordered": 0})
        own_new = 1 if spool["status"] == "neuve" else 0
        return {**spool, "settings": settings, "warnings": warning_names(conn, spool["filament_id"]),
                # fiche fabricant (gamme comprise) : plages de température quand le réglage de la buse manque
                "spec": get_filament_spec(spool["filament_id"], conn)["effective"],
                "reserve": {"new": r["new"] - own_new, "ordered": r["ordered"]}}

    # une section par unité d'AMS déclarée, puis les supports externes (aucune section s'il n'y en a pas)
    by_location = {s["location"]: s for s in active}
    sections: list[dict] = []
    for loc in all_locations(conn):
        if loc["kind"] not in ("ams", "external"):
            continue
        title = loc["unit_name"] if loc["kind"] == "ams" else "Supports externes"
        if not sections or sections[-1]["title"] != title:
            sections.append({"title": title, "slots": []})
        spool = by_location.get(loc["code"])
        sections[-1]["slots"].append({"location": loc["code"], "label": loc["label"],
                                      "spool": with_settings(spool) if spool else None})
    # stock par matière : restant, nombre de bobines neuves, couleurs présentes (neuves et entamées)
    by_material: dict[int, dict] = {}
    for s in active:
        m = by_material.setdefault(s["material_id"], {"material": s["material"], "material_id": s["material_id"],
                                                       "grams": 0, "new_count": 0, "colors": {}})
        m["grams"] += s["remaining_g"]
        m["new_count"] += s["status"] == "neuve"
        m["colors"].setdefault((s["color_name"].casefold(), bool(s["translucent"])),
                               {"name": s["color_name"], "hex": s["color_hex"], "translucent": bool(s["translucent"])})
    for m in by_material.values():
        m["colors"] = sorted(m["colors"].values(), key=lambda c: (c["name"].casefold(), c["translucent"]))
    groups, moves = _ledger(conn)
    # valeur du stock : par bobine (clé (spool_id,)), séparée entre neuves et entamées
    by_id = {s["id"]: s for s in spools}
    value_by = {"neuve": Fraction(0), "entamee": Fraction(0)}
    count_by = {"neuve": 0, "entamee": 0}
    grams_by = {"neuve": 0, "entamee": 0}
    brand_tree: dict = {}
    material_tree: dict = {}
    for key, g in groups.items():
        s = by_id.get(key[0])
        if s is None or s["status"] not in value_by:
            continue
        v = group_stock_value(g, moves[key])
        value_by[s["status"]] += v
        count_by[s["status"]] += 1
        grams_by[s["status"]] += s["remaining_g"]
        color = (s["color_name"].casefold(), bool(s["translucent"]))
        _add_value(brand_tree, [s["brand"], s["material"], color], s, v)
        _add_value(material_tree, [s["material"], color], s, v)

    return {
        "groups": sections,
        "has_spools": bool(spools),
        "restock": [a for a in list_alerts(conn) if a["triggered"]],
        # total = neuves + entamées telles qu'affichées (les terminées et sorties valent 0)
        "stock_value_cents": round_cents(value_by["neuve"]) + round_cents(value_by["entamee"]),
        "stock_value_new_cents": round_cents(value_by["neuve"]),
        "stock_value_started_cents": round_cents(value_by["entamee"]),
        "stock_count_new": count_by["neuve"], "stock_count_started": count_by["entamee"],
        "stock_grams_new": grams_by["neuve"], "stock_grams_started": grams_by["entamee"],
        "stock_value_by_brand": _value_rows(brand_tree),
        "stock_value_by_material": _value_rows(material_tree),
        "stock_by_material": sorted(by_material.values(), key=lambda m: m["material"].casefold()),
        "ordered": _with_tracking(conn, _ordered(spools, costs)),
        "mounted_nozzle": mounted,
    }


def _ordered(spools: list[dict], costs: dict[int, dict]) -> list[dict]:
    """Bobines en commande : une entrée par commande (la plus ancienne d'abord ; sans commande à la fin),
    une ligne par référence ; prix réel (prix + quote-part des frais)."""
    orders: dict = {}
    for s in spools:
        if s["status"] != "commandee":
            continue
        cents = costs[s["id"]]["real_cost_cents"]
        o = orders.setdefault(s["order_id"], {"order_id": s["order_id"], "supplier": s["supplier"],
                                              "order_date": s["order_date"], "count": 0, "cents": 0, "lines": {}})
        o["count"] += 1
        o["cents"] += cents
        line = o["lines"].setdefault(s["filament_id"], {
            "filament_id": s["filament_id"], "label": s["label"], "brand": s["brand"], "material": s["material"],
            "color_name": s["color_name"], "color_hex": s["color_hex"], "translucent": s["translucent"],
            "count": 0, "cents": 0})
        line["count"] += 1
        line["cents"] += cents
    out = sorted(orders.values(), key=lambda o: (o["order_id"] is None, o["order_date"] or "", o["order_id"] or 0))
    for o in out:
        o["lines"] = sorted(o["lines"].values(), key=lambda l: l["label"].casefold())
    return out


def _with_tracking(conn, ordered: list[dict]) -> list[dict]:
    """Accueil, « En commande » : numéro de la commande et ses colis (pour « Suivre »)."""
    for o in ordered:
        o["order_number"], o["parcels"] = None, []
        if o["order_id"] is None:
            continue
        row = conn.execute("SELECT order_number FROM orders WHERE id = ?", (o["order_id"],)).fetchone()
        o["order_number"] = row["order_number"] if row else None
        o["parcels"] = [dict(p) for p in conn.execute(
            "SELECT carrier, tracking_number, tracking_url FROM order_parcels WHERE order_id = ? ORDER BY id",
            (o["order_id"],))]
    return ordered


# ---------- Dépenses ----------

def _spending(conn, year: int) -> dict:
    months = {f"{year:04d}-{m:02d}": {"month": f"{year:04d}-{m:02d}", "spools_cents": 0,
                                      **{c: 0 for c in FEE_COLS}} for m in range(1, 13)}
    prefix = f"{year:04d}-"
    for r in conn.execute("SELECT purchase_date, price_cents FROM spools WHERE substr(purchase_date, 1, 5) = ?",
                          (prefix,)):
        months[r["purchase_date"][:7]]["spools_cents"] += r["price_cents"] or 0
    for r in conn.execute("SELECT * FROM orders WHERE substr(order_date, 1, 5) = ?", (prefix,)):
        for c in FEE_COLS:
            months[r["order_date"][:7]][c] += r[c]
    rows = list(months.values())
    amount_cols = ("spools_cents",) + FEE_COLS
    for row in rows:
        row["total_cents"] = sum(row[c] for c in amount_cols)
    totals = {c: sum(row[c] for row in rows) for c in amount_cols + ("total_cents",)}
    return {"year": year, "months": rows, "totals": totals}


YearQuery = Query(default=None, ge=1, le=9999)


@router.get("/stats/spending")
def spending(conn: DB, year: Optional[int] = YearQuery):
    """Prix des bobines au mois de leur date d'achat ; frais au mois de la date de commande."""
    return _spending(conn, year or date.today().year)


# ---------- Par mois (ou par année) sur une période ----------

def _month_keys(first: str, last: str) -> list[str]:
    """Mois « AAAA-MM » de `first` à `last` compris."""
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _periods(conn, start: Optional[str], end: Optional[str],
             material_id: Optional[int] = None, brand_id: Optional[int] = None) -> dict:
    """Par mois de la période (par année au-delà de MAX_MONTHS mois) : achats (prix des bobines au mois
    d'achat, frais au mois de commande), poids acheté, consommation (g et coût réel), ventes et dons /
    pertes (montant et grammes sortis). Sans début : depuis la première donnée ; sans fin : jusqu'au mois
    en cours (ou la dernière donnée).

    Filtré par matière ou marque : seules ses bobines ; les frais comptent alors par la quote-part de
    chaque bobine, à sa date d'achat (« fees_cents », sans détail port / douane…)."""
    dates = [r[0] for r in conn.execute(
        "SELECT purchase_date FROM spools UNION ALL SELECT order_date FROM orders"
        " UNION ALL SELECT substr(at, 1, 10) FROM remaining_events"
        " UNION ALL SELECT substr(exit_at, 1, 10) FROM spools") if r[0]]
    today = date.today().isoformat()
    first = (start or min(dates, default=today))[:7]
    last = ((date.fromisoformat(end) - timedelta(days=1)).isoformat() if end else max(dates + [today]))[:7]
    months = _month_keys(first, last) if first <= last and (dates or start or end) else []  # base vide : rien
    unit = "year" if len(months) > MAX_MONTHS else "month"
    key = (lambda d: d[:4]) if unit == "year" else (lambda d: d[:7])
    filtered = material_id is not None or brand_id is not None
    spools = _spool_rows(conn)
    kept = {sid for sid, r in spools.items()
            if (material_id is None or r["material_id"] == material_id)
            and (brand_id is None or r["brand_id"] == brand_id)}
    amount_cols = ("spools_cents",) + FEE_COLS
    counters = amount_cols + ("bought_g", "consumed_g", "sales_cents", "sold_g", "given_lost_g")
    rows: dict[str, dict] = {}
    for m in months:
        rows.setdefault(key(m), {"key": key(m), **{c: 0 for c in counters}, "share_cents": 0})
    exact = {k: {"used": Fraction(0), "given_lost": Fraction(0)} for k in rows}

    def row_of(day: Optional[str]) -> Optional[str]:
        return key(day) if day and in_period(day, start, end) and key(day) in rows else None

    costs = spool_costs(conn) if filtered else None
    for sid in kept:
        r = spools[sid]
        k = row_of(r["purchase_date"])
        if k:
            rows[k]["spools_cents"] += r["price_cents"] or 0
            rows[k]["bought_g"] += r["initial_net_g"]
            if filtered:
                rows[k]["share_cents"] += costs[sid]["fee_share_cents"]
    if not filtered:
        for r in conn.execute("SELECT * FROM orders"):
            k = row_of(r["order_date"])
            if k:
                for c in FEE_COLS:
                    rows[k][c] += r[c]
    _, moves = _ledger(conn)
    for ms in moves.values():
        for o, c in ms:
            k = row_of(o.at)
            if not k or o.spool_id not in kept:
                continue
            if o.kind == "conso":
                rows[k]["consumed_g"] += o.grams
                exact[k]["used"] += c
            elif o.kind == "vendue":
                rows[k]["sales_cents"] += spools[o.spool_id]["sale_price_cents"] or 0
                rows[k]["sold_g"] += o.grams
            else:  # donnée ou jetée : au coût de sortie
                rows[k]["given_lost_g"] += o.grams
                exact[k]["given_lost"] += c
    out = list(rows.values())
    for row in out:
        row["fees_cents"] = sum(row[c] for c in FEE_COLS) + row.pop("share_cents")
        row["total_cents"] = row["spools_cents"] + row["fees_cents"]
        row["consumed_cost_cents"] = round_cents(exact[row["key"]]["used"])
        row["given_lost_cents"] = round_cents(exact[row["key"]]["given_lost"])
    cols = counters + ("fees_cents", "total_cents")
    totals = {c: sum(r[c] for r in out) for c in cols}
    totals["consumed_cost_cents"] = round_cents(sum((e["used"] for e in exact.values()), Fraction(0)))
    totals["given_lost_cents"] = round_cents(sum((e["given_lost"] for e in exact.values()), Fraction(0)))
    return {"unit": unit, "rows": out, "totals": totals}


@router.get("/stats/periods")
def periods(conn: DB, start: Optional[str] = None, end: Optional[str] = None,
            material_id: Optional[int] = None, brand_id: Optional[int] = None):
    start, end = _period(start, end)
    return _periods(conn, start, end, material_id, brand_id)


# ---------- Répartition par marque, matière, fournisseur ----------

@router.get("/stats/breakdown")
def breakdown(conn: DB, by: str = "brand", start: Optional[str] = None, end: Optional[str] = None):
    if by not in BREAKDOWN_KEYS:
        raise Invalid("Champ « by » invalide : brand, material ou supplier attendu")
    start, end = _period(start, end)
    key_of = BREAKDOWN_KEYS[by]
    rows = _spool_rows(conn)
    costs = spool_costs(conn)
    spent: dict[str, int] = {}
    grams: dict[str, int] = {}
    cost: dict[str, Fraction] = {}
    bought: dict[str, list[int]] = {}  # [nombre de bobines, poids initial, coût réel] achetés dans la période
    ids: dict[str, Optional[int]] = {}
    for sid, r in rows.items():
        ids.setdefault(key_of(r), r[BREAKDOWN_IDS[by]])
        if in_period(r["purchase_date"], start, end):
            k = key_of(r)
            spent[k] = spent.get(k, 0) + costs[sid]["real_cost_cents"]
            if r["price_cents"] is not None:  # sans prix : ne fausse pas le prix au kg
                b = bought.setdefault(k, [0, 0, 0])
                b[0] += 1
                b[1] += r["initial_net_g"]
                b[2] += costs[sid]["real_cost_cents"]
    groups, moves = _ledger(conn)
    for gkey, group in groups.items():
        # grammes physiques de la période, par clé
        phys: dict[str, int] = {}
        for s in group.spools:
            k = key_of(rows[s["id"]])
            g = _physical_consumed(group, s, start, end)
            phys[k] = phys.get(k, 0) + g
            grams[k] = grams.get(k, 0) + g
        conso = [(o, c) for o, c in moves[gkey] if o.kind == "conso" and in_period(o.at, start, end)]
        group_cost = sum((c for _, c in conso), Fraction(0))
        if group_cost == 0:
            continue
        # coût du groupe réparti au prorata des grammes physiques consommés par clé
        total_g = sum(phys.values())
        if total_g != 0:
            shares = {k: Fraction(g, total_g) for k, g in phys.items()}
        else:  # consommations qui s'annulent : parts égales entre les clés concernées
            keys = sorted({key_of(rows[o.spool_id]) for o, _ in conso})
            shares = {k: Fraction(1, len(keys)) for k in keys}
        for k, share in shares.items():
            cost[k] = cost.get(k, Fraction(0)) + group_cost * share
    out = []
    for k in sorted(set(spent) | set(grams) | set(cost), key=str.casefold):
        count, bought_g, priced_cents = bought.get(k, (0, 0, 0))
        row = {"key": k, "id": ids.get(k), "spent_cents": spent.get(k, 0), "consumed_g": grams.get(k, 0),
               "consumed_cost_cents": round_cents(cost.get(k, Fraction(0))),
               "spool_count": count, "bought_g": bought_g,
               # prix moyen au kg des bobines au prix connu achetées dans la période (coût réel / poids initial)
               "price_per_kg_cents": round_cents(Fraction(priced_cents * 1000, bought_g)) if bought_g else None}
        if row["spent_cents"] or row["consumed_g"] or cost.get(k, 0):
            out.append(row)
    return out


# ---------- Synthèse et sorties ----------

def _previous(start: Optional[str], end: Optional[str]) -> Optional[tuple[str, str]]:
    """Période précédente de même durée, juste avant [start, end) ; None sans début ou sans fin.
    Bornes au 1er du mois (mois, trimestre, année) : même nombre de mois du calendrier ; sinon en jours."""
    if not start or not end:
        return None
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if a.day == 1 and b.day == 1 and b > a:
        n = (b.year - a.year) * 12 + b.month - a.month
        y, m = divmod(a.year * 12 + a.month - 1 - n, 12)
        return date(y, m + 1, 1).isoformat(), start
    return (a - (b - a)).isoformat(), start


@router.get("/stats/summary")
def summary(conn: DB, start: Optional[str] = None, end: Optional[str] = None):
    start, end = _period(start, end)
    out = _summary(conn, start, end)
    prev = _previous(start, end)
    if prev is None:
        out["previous"] = None
    else:
        p = _summary(conn, *prev)
        out["previous"] = {"start": prev[0], "end": prev[1], "spent_cents": p["spent_cents"],
                           "consumed_g": p["consumed_g"], "consumed_cost_cents": p["consumed_cost_cents"]}
    costs = spool_costs(conn)
    out["ordered_cents"] = sum(costs[r[0]]["real_cost_cents"] for r in conn.execute(
        "SELECT id FROM spools WHERE location = ?", (ORDERED,)))
    return out


def _spent_cents(conn, start: Optional[str], end: Optional[str]) -> int:
    """Dépensé : prix des bobines à leur date d'achat, frais des commandes à la date de commande
    (même règle que « Par mois »)."""
    prices = sum(r["price_cents"] or 0 for r in conn.execute("SELECT purchase_date, price_cents FROM spools")
                 if in_period(r["purchase_date"], start, end))
    fees = sum(sum(r[c] for c in FEE_COLS) for r in conn.execute("SELECT * FROM orders")
               if in_period(r["order_date"], start, end))
    return prices + fees


def _sale_known(row) -> bool:
    """Bénéfice calculable : prix d'achat et prix de vente connus (même règle que la fiche client)."""
    return row["price_cents"] is not None and row["sale_price_cents"] is not None


def _summary(conn, start: Optional[str], end: Optional[str]) -> dict:
    rows = _spool_rows(conn)
    costs = spool_costs(conn)
    groups, moves = _ledger(conn)
    consumed_g = 0
    by_kind = {k: Fraction(0) for k in ("conso", "vendue", "donnee", "jetee")}
    sales = 0
    # bénéfice : seulement les ventes dont le prix d'achat et le prix de vente sont connus
    known_sales, known_cost, known_count, unknown_count = 0, Fraction(0), 0, 0
    for ms in moves.values():
        for o, c in ms:
            if not in_period(o.at, start, end):
                continue
            by_kind[o.kind] += c
            if o.kind == "conso":
                consumed_g += o.grams
            elif o.kind == "vendue":
                r = rows[o.spool_id]
                sales += r["sale_price_cents"] or 0
                if _sale_known(r):
                    known_sales += r["sale_price_cents"]
                    known_cost += c
                    known_count += 1
                else:
                    unknown_count += 1
    sold_cost = round_cents(by_kind["vendue"])
    return {
        "consumed_g": consumed_g,
        "consumed_cost_cents": round_cents(by_kind["conso"]),
        "stock_value_cents": _total_stock_value(conn, groups, moves),
        "spent_cents": _spent_cents(conn, start, end),
        "sales_cents": sales,
        "sold_cost_cents": sold_cost,
        "sales_result_cents": known_sales - round_cents(known_cost) if known_count or not unknown_count else None,
        "sales_unknown_count": unknown_count,
        "given_cost_cents": round_cents(by_kind["donnee"]),
        "discarded_cost_cents": round_cents(by_kind["jetee"]),
    }


@router.get("/stats/exits")
def exits(conn: DB, start: Optional[str] = None, end: Optional[str] = None):
    start, end = _period(start, end)
    rows = _spool_rows(conn)
    _, moves = _ledger(conn)
    customer_names = {c["id"]: customer_name(c) for c in conn.execute("SELECT * FROM customers")}
    out = []
    for ms in moves.values():
        for o, c in ms:
            if o.kind == "conso" or not in_period(o.at, start, end):
                continue
            r = rows[o.spool_id]
            exit_cost = round_cents(c)
            sale = r["sale_price_cents"] if o.kind == "vendue" else None
            out.append({"spool_id": o.spool_id, "label": _label(r), "type": o.kind, "at": o.at,
                        "customer": customer_names.get(r["sale_customer_id"]) if o.kind == "vendue" else None,
                        "customer_id": r["sale_customer_id"] if o.kind == "vendue" else None,
                        "grams": o.grams, "exit_cost_cents": exit_cost, "sale_price_cents": sale,
                        "result_cents": sale - exit_cost if o.kind == "vendue" and _sale_known(r) else None})
    out.sort(key=lambda x: (x["at"], x["spool_id"]))
    return out


# ---------- Classements ----------

@router.get("/stats/top")
def top(conn: DB, start: Optional[str] = None, end: Optional[str] = None,
        limit: int = Query(default=10, ge=1)):
    start, end = _period(start, end)
    rows = _spool_rows(conn)
    groups, _ = _ledger(conn)
    spools, filaments = [], {}
    for group in groups.values():
        for s in group.spools:
            g = _physical_consumed(group, s, start, end)
            r = rows[s["id"]]
            spools.append({"spool_id": s["id"], "label": _label(r), "consumed_g": g})
            f = filaments.setdefault(r["filament_id"], {"filament_id": r["filament_id"], "label": _label(r),
                                                        "consumed_g": 0})
            f["consumed_g"] += g

    def ranked(items: list[dict], id_key: str) -> list[dict]:
        kept = [x for x in items if x["consumed_g"] > 0]
        return sorted(kept, key=lambda x: (-x["consumed_g"], x[id_key]))[:limit]

    return {"filaments": ranked(list(filaments.values()), "filament_id"), "spools": ranked(spools, "spool_id")}


# ---------- Exports CSV ----------

STATUS_FR = {"commandee": "commandée", "neuve": "neuve", "entamee": "entamée", "terminee": "terminée", "sortie": "sortie"}
EXIT_FR = {"vendue": "vendue", "donnee": "donnée", "jetee": "jetée"}


def _chf(cents: Optional[int]) -> str:
    """Montant (devise des Paramètres), point décimal, 2 décimales (1234.50) ; vide si inconnu."""
    if cents is None:
        return ""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


NUMBER = re.compile(r"-?\d+(\.\d+)?")


def _cell(v):
    """Texte qui commencerait par = + - @ (formule dans un tableur) : préfixé d'une apostrophe.
    Les nombres, négatifs compris, restent tels quels."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") and not NUMBER.fullmatch(v):
        return "'" + v
    return v


def _currency(conn) -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = 'currency'").fetchone()
    return row[0] if row else "CHF"


# Exports en anglais (interface en anglais) : en-têtes et valeurs fixes (statut, sortie, conditionnement).
CSV_EN = {
    "Référence": "Product", "N° bobine": "Spool no.", "Marque": "Brand", "Matière": "Material", "Couleur": "Colour",
    "Fournisseur": "Supplier", "Date d'achat": "Purchase date", "Prix (CHF)": "Price (CHF)",
    "Quote-part des frais (CHF)": "Share of fees (CHF)", "Coût réel (CHF)": "Real cost (CHF)",
    "Coût au kg (CHF)": "Cost per kg (CHF)", "Poids initial (g)": "Initial weight (g)", "Conditionnement": "Packaging",
    "Restant (g)": "Remaining (g)", "Statut": "Status", "Emplacement": "Location", "Sortie": "Removal",
    "Date de sortie": "Removal date", "Prix de vente (CHF)": "Sale price (CHF)", "Note": "Note", "Mois": "Month",
    "Bobines (CHF)": "Spools (CHF)", "Port (CHF)": "Shipping (CHF)", "Douane (CHF)": "Customs (CHF)",
    "Taxes (CHF)": "Taxes (CHF)", "Autres (CHF)": "Other (CHF)", "Total (CHF)": "Total (CHF)", "Période": "Period",
    "Consommé (g)": "Used (g)", "Coût utilisé (CHF)": "Cost used (CHF)", "Date": "Date",
    "N° de commande": "Order number", "Bobines": "Spools", "Prix des bobines (CHF)": "Spool prices (CHF)",
    "Poids (g)": "Weight (g)", "Coût de sortie (CHF)": "Exit cost (CHF)", "Bénéfice (CHF)": "Profit (CHF)",
    "Client": "Customer", "Inconnu": "Unknown", "Total": "Total", "Commandée": "Ordered", "Neuve": "New", "Entamée": "Started", "Terminée": "Finished",
    "Sortie du stock": "Out of stock", "Vendue": "Sold", "Donnée": "Given away", "Jetée": "Thrown away",
    "vendue": "sold", "donnée": "given away", "jetée": "thrown away", "commandée": "ordered", "neuve": "new",
    "entamée": "started", "terminée": "finished", "sortie": "removed",
    "Livrée avec sa bobine": "Comes with its spool", "Recharge": "Refill", "Externe": "External", "Commandé": "Ordered",
}
CSV_NAMES_EN = {"bobines.csv": "spools.csv", "commandes.csv": "orders.csv", "sorties.csv": "removals.csv",
                "depenses.csv": "spending.csv"}


def _csv_response(rows: list[list], filename: str, currency: str = "CHF", lang: str = "fr") -> Response:
    """CSV « ; » ; les en-têtes « (CHF) » prennent la devise choisie dans Paramètres ; lang="en" : en anglais."""
    if lang == "en":
        rows = [[CSV_EN.get(c, c) if isinstance(c, str) else c for c in row] for row in rows]
        filename = CSV_NAMES_EN.get(filename, filename.replace("depenses-", "spending-"))
    if rows and currency != "CHF":
        rows = [[c.replace("(CHF)", f"({currency})") if isinstance(c, str) else c for c in rows[0]], *rows[1:]]
    buf = io.StringIO()
    csv.writer(buf, delimiter=";", lineterminator="\r\n").writerows([[_cell(v) for v in row] for row in rows])
    return Response(("\ufeff" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


SUPPORT_FR = {"marque": "Livrée avec sa bobine", "personnel": "Recharge"}

SPOOLS_CSV_HEADER = [
    "Référence", "N° bobine", "Marque", "Matière", "Couleur", "Fournisseur", "Date d'achat",
    "Prix (CHF)", "Quote-part des frais (CHF)", "Coût réel (CHF)", "Coût au kg (CHF)",
    "Poids initial (g)", "Conditionnement", "Restant (g)", "Statut", "Emplacement", "Sortie", "Date de sortie",
    "Prix de vente (CHF)", "Note"]


@router.get("/export/spools.csv")
def export_spools(conn: DB, lang: str = "fr"):
    costs = spool_costs(conn)
    out = [SPOOLS_CSV_HEADER]
    labels = {l["code"]: l["label"] for l in all_locations(conn)}
    for r in _spool_rows(conn).values():
        s = _spool_out(conn, r, costs)
        out.append([
            s["label"], s["id"], s["brand"], s["material"], r["color_name"], s["supplier"] or "",
            s["purchase_date"], _chf(s["price_cents"]), _chf(s["fee_share_cents"]), _chf(s["real_cost_cents"]),
            _chf(s["cost_per_kg_cents"]), s["initial_net_g"], SUPPORT_FR.get(s["support"], ""), s["remaining_g"], STATUS_FR[s["status"]],
            labels.get(s["location"], s["location"]), EXIT_FR.get(s["exit_type"], ""), s["exit_at"] or "",
            _chf(s["sale_price_cents"]), s["note"] or ""])
    return _csv_response(out, "bobines.csv", _currency(conn), lang)


SPENDING_CSV_HEADER = ["Mois", "Bobines (CHF)", "Port (CHF)", "Douane (CHF)", "Taxes (CHF)", "Autres (CHF)",
                       "Total (CHF)"]
SPENDING_AMOUNTS = ("spools_cents",) + FEE_COLS + ("total_cents",)


@router.get("/export/spending.csv")
def export_spending(conn: DB, year: Optional[int] = YearQuery, lang: str = "fr"):
    d = _spending(conn, year or date.today().year)
    out = [SPENDING_CSV_HEADER]
    out += [[m["month"]] + [_chf(m[c]) for c in SPENDING_AMOUNTS] for m in d["months"]]
    out.append(["Total"] + [_chf(d["totals"][c]) for c in SPENDING_AMOUNTS])
    return _csv_response(out, f"depenses-{d['year']}.csv", _currency(conn), lang)


PERIODS_CSV_HEADER = ["Période", "Bobines (CHF)", "Port (CHF)", "Douane (CHF)", "Taxes (CHF)", "Autres (CHF)",
                      "Total (CHF)", "Consommé (g)", "Coût utilisé (CHF)"]


@router.get("/export/periods.csv")
def export_periods(conn: DB, start: Optional[str] = None, end: Optional[str] = None, lang: str = "fr"):
    start, end = _period(start, end)
    d = _periods(conn, start, end)
    amounts = ("spools_cents",) + FEE_COLS + ("total_cents",)
    out = [PERIODS_CSV_HEADER]
    out += [[r["key"]] + [_chf(r[c]) for c in amounts] + [r["consumed_g"], _chf(r["consumed_cost_cents"])]
            for r in d["rows"]]
    t = d["totals"]
    out.append(["Total"] + [_chf(t[c]) for c in amounts] + [t["consumed_g"], _chf(t["consumed_cost_cents"])])
    return _csv_response(out, "depenses.csv", _currency(conn), lang)


ORDERS_CSV_HEADER = ["Date", "N° de commande", "Fournisseur", "Bobines", "Prix des bobines (CHF)", "Port (CHF)",
                     "Douane (CHF)", "Taxes (CHF)", "Autres (CHF)", "Total (CHF)", "Note"]


@router.get("/export/orders.csv")
def export_orders(conn: DB, lang: str = "fr"):
    out = [ORDERS_CSV_HEADER]
    for o in conn.execute(
            "SELECT o.*, su.name AS supplier, COUNT(s.id) AS n, COALESCE(SUM(s.price_cents), 0) AS spools_cents"
            " FROM orders o LEFT JOIN suppliers su ON su.id = o.supplier_id LEFT JOIN spools s ON s.order_id = o.id"
            " GROUP BY o.id ORDER BY o.order_date, o.id"):
        fees = [o[c] for c in FEE_COLS]
        out.append([o["order_date"], o["order_number"] or "", o["supplier"] or "", o["n"], _chf(o["spools_cents"]),
                    *[_chf(c) for c in fees], _chf(o["spools_cents"] + sum(fees)), o["note"] or ""])
    return _csv_response(out, "commandes.csv", _currency(conn), lang)


EXITS_CSV_HEADER = ["Date", "N° bobine", "Référence", "Sortie", "Poids (g)", "Coût de sortie (CHF)",
                    "Prix de vente (CHF)", "Bénéfice (CHF)", "Client"]


@router.get("/export/exits.csv")
def export_exits(conn: DB, start: Optional[str] = None, end: Optional[str] = None, lang: str = "fr"):
    out = [EXITS_CSV_HEADER]
    for x in exits(conn, start, end):
        out.append([x["at"], x["spool_id"], x["label"], EXIT_FR.get(x["type"], x["type"]), x["grams"],
                    _chf(x["exit_cost_cents"]), _chf(x["sale_price_cents"]), _chf(x["result_cents"]),
                    x["customer"] or ("Inconnu" if x["type"] == "vendue" else "")])
    return _csv_response(out, "sorties.csv", _currency(conn), lang)
