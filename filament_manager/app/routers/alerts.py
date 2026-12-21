"""Alertes de stock (« À racheter ») : une matière (toutes marques) ou une référence, seuil en grammes
(restant des bobines neuves et entamées) ou en bobines neuves ; déclenchée sous le seuil (strictement)."""
import sqlite3
from typing import Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..db import DB
from ..errors import Conflict, Invalid
from ._common import require_row, spool_state
from .catalog import filament_label

router = APIRouter(prefix="/stock-alerts", tags=["alertes de stock"])

ACTIVE = ("neuve", "entamee")


class AlertBody(BaseModel):
    material_id: Optional[int] = None
    filament_id: Optional[int] = None
    unit: Literal["g", "neuves"]
    threshold: int = Field(ge=1)


def _targets(conn: sqlite3.Connection) -> tuple[dict, dict]:
    """Libellés : matières et références, par identifiant."""
    materials = {r["id"]: f"{r['name']} (toutes marques)" for r in conn.execute("SELECT id, name FROM materials")}
    filaments = {r["id"]: filament_label(r["brand"], r["model"], r["material"], r["color_name"], r["translucent"])
                 for r in conn.execute(
                     "SELECT f.id, b.name AS brand, f.model, m.name AS material, f.color_name, f.translucent"
                     " FROM filaments f JOIN brands b ON b.id = f.brand_id JOIN materials m ON m.id = f.material_id")}
    return materials, filaments


def _stock(conn: sqlite3.Connection) -> list[dict]:
    """Toutes les bobines : référence, matière, statut, restant (le compte ne retient que neuves et entamées)."""
    out = []
    for s in conn.execute("SELECT s.*, f.material_id FROM spools s JOIN filaments f ON f.id = s.filament_id"):
        st = spool_state(conn, s)
        out.append({"filament_id": s["filament_id"], "material_id": s["material_id"],
                    "status": st.status, "remaining_g": st.remaining_g})
    return out


def _alert_out(row: sqlite3.Row, labels: tuple[dict, dict], stock: list[dict]) -> dict:
    materials, filaments = labels
    if row["material_id"] is not None:
        mine = [s for s in stock if s["material_id"] == row["material_id"]]
        label = materials[row["material_id"]]
    else:
        mine = [s for s in stock if s["filament_id"] == row["filament_id"]]
        label = filaments[row["filament_id"]]
    active = [s for s in mine if s["status"] in ACTIVE]
    current = (round(sum(s["remaining_g"] for s in active)) if row["unit"] == "g"
               else sum(1 for s in active if s["status"] == "neuve"))
    # has_spools : au moins une bobine achetée (même terminée) ; sinon la liste filtrée serait vide
    return {**dict(row), "target_label": label, "current": current, "triggered": current < row["threshold"],
            "has_spools": bool(mine)}


def list_alerts(conn: sqlite3.Connection) -> list[dict]:
    labels, stock = _targets(conn), _stock(conn)
    out = [_alert_out(r, labels, stock) for r in conn.execute("SELECT * FROM stock_alerts")]
    return sorted(out, key=lambda a: a["target_label"].casefold())


def _get(conn: sqlite3.Connection, alert_id: int) -> dict:
    return next(a for a in list_alerts(conn) if a["id"] == alert_id)


def _check(conn: sqlite3.Connection, body: AlertBody, own_id: int | None = None) -> None:
    if (body.material_id is None) == (body.filament_id is None):
        raise Invalid("Choisissez une matière ou une référence")
    materials, filaments = _targets(conn)
    if body.material_id is not None and body.material_id not in materials:
        raise Invalid("Matière inconnue")
    if body.filament_id is not None and body.filament_id not in filaments:
        raise Invalid("Référence inconnue")
    column, value = ("material_id", body.material_id) if body.material_id is not None \
        else ("filament_id", body.filament_id)
    other = conn.execute(f"SELECT id FROM stock_alerts WHERE {column} = ? AND id IS NOT ?",
                         (value, own_id)).fetchone()
    if other:
        label = materials[value] if column == "material_id" else filaments[value]
        raise Conflict(f"Une alerte existe déjà pour {label}")


@router.get("")
def get_alerts(conn: DB):
    return list_alerts(conn)


@router.post("")
def create_alert(body: AlertBody, conn: DB):
    _check(conn, body)
    cur = conn.execute("INSERT INTO stock_alerts(material_id, filament_id, unit, threshold) VALUES (?, ?, ?, ?)",
                       (body.material_id, body.filament_id, body.unit, body.threshold))
    return _get(conn, cur.lastrowid)


@router.put("/{alert_id}")
def update_alert(alert_id: int, body: AlertBody, conn: DB):
    require_row(conn, "stock_alerts", alert_id, "Alerte")
    _check(conn, body, own_id=alert_id)
    conn.execute("UPDATE stock_alerts SET material_id = ?, filament_id = ?, unit = ?, threshold = ? WHERE id = ?",
                 (body.material_id, body.filament_id, body.unit, body.threshold, alert_id))
    return _get(conn, alert_id)


@router.delete("/{alert_id}")
def delete_alert(alert_id: int, conn: DB):
    require_row(conn, "stock_alerts", alert_id, "Alerte")
    conn.execute("DELETE FROM stock_alerts WHERE id = ?", (alert_id,))
    return {"ok": True}
