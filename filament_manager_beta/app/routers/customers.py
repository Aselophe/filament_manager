"""Clients : à qui l'on vend des bobines (sortie du stock « vendue »). Nom ou prénom au moins ; adresse, e-mail,
téléphone et note facultatifs. Supprimer un client garde ses ventes, sans client."""
import re
import sqlite3
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator, model_validator

from ..db import DB
from ..errors import Invalid
from ..services.ledger import exit_costs
from ._common import require_row

router = APIRouter(tags=["clients"])

COLS = ("first_name", "last_name", "address", "email", "phone", "note")


class CustomerBody(BaseModel):
    first_name: Optional[str] = Field(default=None, max_length=100)
    last_name: Optional[str] = Field(default=None, max_length=100)
    address: Optional[str] = Field(default=None, max_length=500)
    email: Optional[str] = Field(default=None, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=50)
    note: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("first_name", "last_name", "address", "phone", "note", mode="before")
    @classmethod
    def _blank(cls, v):
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("email", mode="before")
    @classmethod
    def _email(cls, v):
        if not isinstance(v, str) or not v.strip():
            return None
        v = v.strip()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("adresse e-mail attendue (nom@exemple.ch)")
        return v

    @model_validator(mode="after")
    def _name(self):
        if not self.first_name and not self.last_name:
            raise ValueError("indiquez au moins un nom ou un prénom")
        return self


def customer_name(row) -> str:
    """« Prénom Nom », ou celui des deux qui est rempli."""
    return " ".join(p for p in (row["first_name"], row["last_name"]) if p)


def customer_out(row) -> dict:
    d = dict(row)
    d["name"] = customer_name(row)
    return d


def _profit(row, costs: dict[int, int]) -> Optional[int]:
    """Bénéfice d'une vente = prix de vente − coût de sortie (restant vendu, au coût réel de la bobine), comme le
    « Résultat » de la compta ; None si l'un des prix est inconnu."""
    if row["price_cents"] is None or row["sale_price_cents"] is None:
        return None
    return row["sale_price_cents"] - costs[row["id"]]


def _totals(sales: list[tuple[Optional[int], Optional[int]]]) -> dict:
    """Totaux d'un client depuis ses ventes (prix de vente, bénéfice) ; le bénéfice total ne compte que les ventes
    dont il est connu (None s'il n'y en a aucune), les autres sont dénombrées."""
    known = [p for _, p in sales if p is not None]
    return {"sales_count": len(sales), "sales_cents": sum(s or 0 for s, _ in sales),
            "profit_cents": sum(known) if known else None, "profit_unknown_count": len(sales) - len(known)}


def _sales(conn: sqlite3.Connection, customer_id: int) -> list[dict]:
    """Ventes au client, la plus récente d'abord."""
    from .catalog import filament_label  # import tardif : catalog importe déjà ce module indirectement
    rows = conn.execute(
        "SELECT s.id, s.exit_at, s.sale_price_cents, s.price_cents, b.name AS brand, f.model,"
        " m.name AS material, f.color_name, f.translucent FROM spools s JOIN filaments f ON f.id = s.filament_id JOIN brands b ON b.id = f.brand_id"
        " JOIN materials m ON m.id = f.material_id WHERE s.sale_customer_id = ? AND s.exit_type = 'vendue'"
        " ORDER BY s.exit_at DESC, s.id DESC", (customer_id,)).fetchall()
    costs = exit_costs(conn) if rows else {}
    return [{"spool_id": r["id"], "at": r["exit_at"], "sale_price_cents": r["sale_price_cents"],
             "purchase_price_cents": r["price_cents"], "exit_cost_cents": costs[r["id"]],
             "profit_cents": _profit(r, costs),
             "label": filament_label(r["brand"], r["model"], r["material"], r["color_name"], r["translucent"])}
            for r in rows]


@router.get("/customers")
def list_customers(conn: DB, q: Optional[str] = None):
    """Clients par nom ; `q` : mots cherchés dans le nom, le prénom, l'e-mail, le téléphone et l'adresse."""
    sold = conn.execute("SELECT id, sale_customer_id, sale_price_cents, price_cents FROM spools"
                        " WHERE sale_customer_id IS NOT NULL AND exit_type = 'vendue'").fetchall()
    costs = exit_costs(conn) if sold else {}
    sales: dict[int, list] = {}
    for r in sold:
        sales.setdefault(r["sale_customer_id"], []).append((r["sale_price_cents"], _profit(r, costs)))
    words = [w.casefold() for w in (q or "").split() if w]
    out = []
    for r in conn.execute("SELECT * FROM customers"):
        hay = " ".join(str(r[c] or "") for c in ("first_name", "last_name", "email", "phone", "address")).casefold()
        if all(w in hay for w in words):
            d = customer_out(r)
            d.update(_totals(sales.get(r["id"], [])))
            out.append(d)
    return sorted(out, key=lambda d: ((d["last_name"] or d["first_name"] or "").casefold(), d["name"].casefold()))


@router.post("/customers")
def create_customer(body: CustomerBody, conn: DB):
    cur = conn.execute(f"INSERT INTO customers({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})",
                       [getattr(body, c) for c in COLS])
    return get_customer(cur.lastrowid, conn)


@router.get("/customers/{customer_id}")
def get_customer(customer_id: int, conn: DB):
    d = customer_out(require_row(conn, "customers", customer_id, "Client"))
    d["sales"] = _sales(conn, customer_id)
    d.update(_totals([(s["sale_price_cents"], s["profit_cents"]) for s in d["sales"]]))
    return d


@router.put("/customers/{customer_id}")
def update_customer(customer_id: int, body: CustomerBody, conn: DB):
    require_row(conn, "customers", customer_id, "Client")
    conn.execute(f"UPDATE customers SET {', '.join(c + ' = ?' for c in COLS)} WHERE id = ?",
                 [getattr(body, c) for c in COLS] + [customer_id])
    return get_customer(customer_id, conn)


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: int, conn: DB):
    require_row(conn, "customers", customer_id, "Client")
    if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:  # garde-fou : les ventes doivent rester
        raise Invalid("Suppression impossible pour l'instant")
    conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))  # ventes gardées, sans client (SET NULL)
    return {"ok": True}
