"""Commandes (lots) : fournisseur, date, frais ; répartition des frais sur leurs bobines."""
import sqlite3
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from ..db import DB
from ..errors import Invalid, NotFound
from ..locations import ORDERED, location_kind
from ..services.ledger import spool_costs
from .catalog import _url, filament_label
from ._common import normalize_date, require_row, spool_state

router = APIRouter()

FEE_COLS = ("shipping_cents", "customs_cents", "taxes_cents", "other_cents")
ORDER_COLS = ("supplier_id", "order_date", "order_number") + FEE_COLS + ("note", "order_url")


class ParcelBody(BaseModel):
    carrier: Optional[str] = Field(default=None, max_length=100)
    tracking_number: Optional[str] = Field(default=None, max_length=200)
    tracking_url: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("carrier", "tracking_number")
    @classmethod
    def _blank(cls, v):
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("tracking_url")
    @classmethod
    def _tracking_url(cls, v):
        return _url(v)


def _save_parcels(conn, order_id: int, parcels: Optional[list[ParcelBody]]) -> None:
    if parcels is None:
        return
    conn.execute("DELETE FROM order_parcels WHERE order_id = ?", (order_id,))
    conn.executemany("INSERT INTO order_parcels(order_id, carrier, tracking_number, tracking_url) VALUES (?, ?, ?, ?)",
                     [(order_id, p.carrier, p.tracking_number, p.tracking_url) for p in parcels
                      if p.carrier or p.tracking_number or p.tracking_url])


class OrderBody(BaseModel):
    supplier_id: Optional[int] = None
    order_date: str
    order_number: Optional[str] = None
    shipping_cents: int = Field(default=0, ge=0)
    customs_cents: int = Field(default=0, ge=0)
    taxes_cents: int = Field(default=0, ge=0)
    other_cents: int = Field(default=0, ge=0)
    note: Optional[str] = None
    order_url: Optional[str] = Field(default=None, max_length=1000)
    # colis : la liste complète remplace l'ancienne ; absente (None) = colis inchangés
    parcels: Optional[list[ParcelBody]] = None

    @field_validator("order_url")
    @classmethod
    def _order_url(cls, v):
        return _url(v)

    @field_validator("order_date")
    @classmethod
    def _date(cls, v: str) -> str:
        return normalize_date(v)


ORDER_SELECT = ("SELECT o.*, su.name AS supplier, su.website AS supplier_website, su.phone AS supplier_phone,"
                " su.email AS supplier_email,"
                " (SELECT COUNT(*) FROM spools s WHERE s.order_id = o.id) AS spool_count"
                " FROM orders o LEFT JOIN suppliers su ON su.id = o.supplier_id")


def _order_out(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["fees_total_cents"] = sum(d[c] for c in FEE_COLS)
    return d


def _get_order(conn, order_id: int) -> dict:
    row = conn.execute(ORDER_SELECT + " WHERE o.id = ?", (order_id,)).fetchone()
    if row is None:
        raise NotFound("Commande introuvable")
    d = _order_out(row)
    d["parcels"] = [dict(p) for p in conn.execute(
        "SELECT id, carrier, tracking_number, tracking_url FROM order_parcels WHERE order_id = ? ORDER BY id", (order_id,))]
    costs = spool_costs(conn)
    rows = conn.execute(
        "SELECT s.*, b.name AS brand, f.model, m.name AS material, f.color_name, f.translucent"
        " FROM spools s JOIN filaments f ON f.id = s.filament_id JOIN brands b ON b.id = f.brand_id"
        " JOIN materials m ON m.id = f.material_id WHERE s.order_id = ? ORDER BY s.id", (order_id,)).fetchall()
    d["spools"] = []
    for r in rows:
        st = spool_state(conn, r)  # état visible sur la fiche commande : statut, sortie, emplacement, restant
        d["spools"].append({
            "id": r["id"], "price_cents": r["price_cents"], **costs[r["id"]],
            "label": filament_label(r["brand"], r["model"], r["material"], r["color_name"], r["translucent"]),
            "status": st.status, "exit_type": r["exit_type"], "location": r["location"],
            "percent": st.percent, "remaining_g": st.remaining_g,
            "finished_at": st.finished_at, "exit_at": r["exit_at"]})
    return d


def _check_supplier(conn, supplier_id: int | None) -> None:
    if supplier_id is not None and conn.execute(
            "SELECT 1 FROM suppliers WHERE id = ?", (supplier_id,)).fetchone() is None:
        raise Invalid("Fournisseur inconnu")


@router.get("/orders")
def list_orders(conn: DB):
    return [_order_out(r) for r in conn.execute(ORDER_SELECT + " ORDER BY o.order_date DESC, o.id DESC")]


@router.post("/orders")
def create_order(body: OrderBody, conn: DB):
    _check_supplier(conn, body.supplier_id)
    cur = conn.execute(f"INSERT INTO orders({', '.join(ORDER_COLS)}) VALUES ({', '.join('?' * len(ORDER_COLS))})",
                       [getattr(body, c) for c in ORDER_COLS])
    _save_parcels(conn, cur.lastrowid, body.parcels)
    return _get_order(conn, cur.lastrowid)


@router.get("/orders/{order_id}")
def get_order(order_id: int, conn: DB):
    return _get_order(conn, order_id)


@router.put("/orders/{order_id}")
def update_order(order_id: int, body: OrderBody, conn: DB):
    old = require_row(conn, "orders", order_id, "Commande")
    _check_supplier(conn, body.supplier_id)
    conn.execute(f"UPDATE orders SET {', '.join(c + ' = ?' for c in ORDER_COLS)} WHERE id = ?",
                 [getattr(body, c) for c in ORDER_COLS] + [order_id])
    _save_parcels(conn, order_id, body.parcels)
    if body.order_date != old["order_date"]:
        # correction après coup : seules les bobines encore à l'ancienne date suivent ; une date saisie à la main est conservée
        conn.execute("UPDATE spools SET purchase_date = ? WHERE order_id = ? AND purchase_date = ?",
                     (body.order_date, order_id, old["order_date"]))
    return _get_order(conn, order_id)


@router.delete("/orders/{order_id}")
def delete_order(order_id: int, conn: DB):
    require_row(conn, "orders", order_id, "Commande")
    # les bobines restent, détachées ; leur date d'achat est conservée
    conn.execute("UPDATE spools SET order_id = NULL WHERE order_id = ?", (order_id,))
    conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))
    return {"ok": True}


class ReceiveBody(BaseModel):
    location: str


class ReceiveSpoolsBody(BaseModel):
    order_id: Optional[int] = None  # None : bobines commandées sans commande
    filament_id: Optional[int] = None  # None : toutes les références
    count: Optional[int] = Field(default=None, ge=1)  # None : toutes
    location: str


def _receive(conn, order_id: Optional[int], filament_id: Optional[int], count: Optional[int], location: str) -> int:
    """Range dans « Stock » ou un emplacement de stock les bobines « Commandé » visées, les plus anciennes
    d'abord ; renvoie leur nombre."""
    if location_kind(conn, location) not in ("stock", "storage"):
        raise Invalid("Choisissez Stock ou un emplacement de stock")
    sql = "SELECT id FROM spools WHERE location = ? AND order_id IS ?"
    params: list = [ORDERED, order_id]
    if filament_id is not None:
        sql += " AND filament_id = ?"
        params.append(filament_id)
    ids = [r[0] for r in conn.execute(sql + " ORDER BY id", params)]
    if count is not None and count > len(ids):
        n = len(ids)
        raise Invalid(f"Seulement {n} bobine{'s' if n > 1 else ''} commandée{'s' if n > 1 else ''}")
    ids = ids[:count] if count is not None else ids
    conn.executemany("UPDATE spools SET location = ? WHERE id = ?", [(location, i) for i in ids])
    return len(ids)


@router.post("/orders/{order_id}/receive")
def receive_order(order_id: int, body: ReceiveBody, conn: DB):
    """Commande reçue : ses bobines « Commandé » vont dans « Stock » ou un emplacement de stock."""
    require_row(conn, "orders", order_id, "Commande")
    return {"moved": _receive(conn, order_id, None, None, body.location), "order": _get_order(conn, order_id)}


@router.post("/spools/receive")
def receive_spools(body: ReceiveSpoolsBody, conn: DB):
    """Réception partielle : `count` bobines commandées d'une référence (d'une commande, ou sans commande)."""
    if body.order_id is not None:
        require_row(conn, "orders", body.order_id, "Commande")
    return {"moved": _receive(conn, body.order_id, body.filament_id, body.count, body.location)}
