"""Tableau de bord, comptabilité, statistiques et exports CSV.

Tout est recalculé à chaque requête depuis les faits enregistrés. Les montants exacts (Fraction,
en centimes) sont sommés d'abord ; seul le total affiché est arrondi par `round_cents`.

Périodes : `start` / `end` au format AAAA-MM-JJ, `end` exclu, absents = sans borne. Un mouvement
appartient à la période selon la partie date de son instant (`ledger.in_period`).
"""
import csv
import io
import sqlite3
from datetime import date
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
from .catalog import NOZZLE_SELECT, _nozzle_out, _settings_list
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

    def with_settings(spool: dict) -> dict:
        settings = None
        if mounted is not None:
            settings = next((p for p in _settings_list(conn, spool["filament_id"])
                             if p["nozzle_id"] == mounted["id"]), None)
        return {**spool, "settings": settings}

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
        "ordered": _ordered(spools, costs),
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
    for sid, r in rows.items():
        if in_period(r["purchase_date"], start, end):
            k = key_of(r)
            spent[k] = spent.get(k, 0) + costs[sid]["real_cost_cents"]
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
        row = {"key": k, "spent_cents": spent.get(k, 0), "consumed_g": grams.get(k, 0),
               "consumed_cost_cents": round_cents(cost.get(k, Fraction(0)))}
        if row["spent_cents"] or row["consumed_g"] or cost.get(k, 0):
            out.append(row)
    return out


# ---------- Synthèse et sorties ----------

@router.get("/stats/summary")
def summary(conn: DB, start: Optional[str] = None, end: Optional[str] = None):
    start, end = _period(start, end)
    rows = _spool_rows(conn)
    costs = spool_costs(conn)
    groups, moves = _ledger(conn)
    consumed_g = 0
    by_kind = {k: Fraction(0) for k in ("conso", "vendue", "donnee", "jetee")}
    sales = 0
    for ms in moves.values():
        for o, c in ms:
            if not in_period(o.at, start, end):
                continue
            by_kind[o.kind] += c
            if o.kind == "conso":
                consumed_g += o.grams
            elif o.kind == "vendue":
                sales += rows[o.spool_id]["sale_price_cents"] or 0
    sold_cost = round_cents(by_kind["vendue"])
    return {
        "consumed_g": consumed_g,
        "consumed_cost_cents": round_cents(by_kind["conso"]),
        "stock_value_cents": _total_stock_value(conn, groups, moves),
        "spent_cents": sum(costs[sid]["real_cost_cents"] for sid, r in rows.items()
                           if in_period(r["purchase_date"], start, end)),
        "sales_cents": sales,
        "sold_cost_cents": sold_cost,
        "sales_result_cents": sales - sold_cost,
        "given_cost_cents": round_cents(by_kind["donnee"]),
        "discarded_cost_cents": round_cents(by_kind["jetee"]),
    }


@router.get("/stats/exits")
def exits(conn: DB, start: Optional[str] = None, end: Optional[str] = None):
    start, end = _period(start, end)
    rows = _spool_rows(conn)
    _, moves = _ledger(conn)
    out = []
    for ms in moves.values():
        for o, c in ms:
            if o.kind == "conso" or not in_period(o.at, start, end):
                continue
            r = rows[o.spool_id]
            exit_cost = round_cents(c)
            sale = r["sale_price_cents"] if o.kind == "vendue" else None
            out.append({"spool_id": o.spool_id, "label": _label(r), "type": o.kind, "at": o.at,
                        "grams": o.grams, "exit_cost_cents": exit_cost, "sale_price_cents": sale,
                        "result_cents": None if sale is None else sale - exit_cost})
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
    """Montant en CHF, point décimal, 2 décimales (1234.50) ; vide si inconnu."""
    if cents is None:
        return ""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def _csv_response(rows: list[list], filename: str) -> Response:
    buf = io.StringIO()
    csv.writer(buf, delimiter=";", lineterminator="\r\n").writerows(rows)
    return Response(("\ufeff" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


SUPPORT_FR = {"marque": "Livrée avec sa bobine", "personnel": "Recharge"}

SPOOLS_CSV_HEADER = [
    "Référence", "N° bobine", "Marque", "Matière", "Couleur", "Fournisseur", "Date d'achat",
    "Prix (CHF)", "Quote-part des frais (CHF)", "Coût réel (CHF)", "Coût au kg (CHF)",
    "Poids initial (g)", "Conditionnement", "Restant (g)", "Statut", "Emplacement", "Sortie", "Date de sortie",
    "Prix de vente (CHF)", "Note"]


@router.get("/export/spools.csv")
def export_spools(conn: DB):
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
    return _csv_response(out, "bobines.csv")


SPENDING_CSV_HEADER = ["Mois", "Bobines (CHF)", "Port (CHF)", "Douane (CHF)", "Taxes (CHF)", "Autres (CHF)",
                       "Total (CHF)"]
SPENDING_AMOUNTS = ("spools_cents",) + FEE_COLS + ("total_cents",)


@router.get("/export/spending.csv")
def export_spending(conn: DB, year: Optional[int] = YearQuery):
    d = _spending(conn, year or date.today().year)
    out = [SPENDING_CSV_HEADER]
    out += [[m["month"]] + [_chf(m[c]) for c in SPENDING_AMOUNTS] for m in d["months"]]
    out.append(["Total"] + [_chf(d["totals"][c]) for c in SPENDING_AMOUNTS])
    return _csv_response(out, f"depenses-{d['year']}.csv")
