"""Bobines : fiche, relevés de restant, sorties de stock, emplacements, duplication."""
import sqlite3
from fractions import Fraction
from typing import Literal, Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from ..costing import allocate_fees, round_cents
from ..db import DB
from ..errors import Conflict, Invalid, NotFound
from ..services import print_chips
from ..services.ledger import exit_cost_preview, exit_costs, load_groups, spool_costs  # noqa: F401 (spool_costs partagé)
from .photos import delete_spool_photo_files, photo_filenames
from ..locations import ORDERED, STOCK, all_locations, is_printer, location_kind
from ..text_search import matcher
from .catalog import filament_label
from .lines import warning_names
from .customers import customer_out, sale_profit
from ._common import normalize_at, normalize_date, now_at, require_row, spool_state

router = APIRouter()

SUPPORTS = ("marque", "personnel")
EXIT_TYPES = ("vendue", "donnee", "jetee")
EXITED = "Bobine sortie du stock"


def _optional_at(v: Optional[str]) -> Optional[str]:
    return None if v is None else normalize_at(v)


# ---------- Corps des requêtes ----------

class SpoolBody(BaseModel):
    filament_id: int
    order_id: Optional[int] = None
    purchase_date: Optional[str] = None
    price_cents: Optional[int] = Field(default=None, ge=0)
    initial_net_g: Optional[int] = Field(default=None, gt=0)
    support: Optional[str] = None
    tare_g: Optional[int] = Field(default=None, ge=0)
    location: str = "STOCK"
    note: Optional[str] = None

    @field_validator("purchase_date")
    @classmethod
    def _date(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None or not v.strip() else normalize_date(v)

    @field_validator("support")
    @classmethod
    def _support(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in SUPPORTS:
            raise ValueError("support attendu : marque ou personnel")
        return v



class LocationBody(BaseModel):
    location: str



class AtBody(BaseModel):
    at: Optional[str] = None

    @field_validator("at")
    @classmethod
    def _at(cls, v: Optional[str]) -> Optional[str]:
        return _optional_at(v)


class RemainingBody(AtBody):
    mode: str
    value: float = Field(allow_inf_nan=False)

    @field_validator("mode")
    @classmethod
    def _mode(cls, v: str) -> str:
        if v not in ("percent", "net", "gross"):
            raise ValueError("mode attendu : percent, net ou gross")
        return v


class ExitBody(AtBody):
    type: str
    sale_price_cents: Optional[int] = Field(default=None, ge=0)
    customer_id: Optional[int] = None  # vente : client (facultatif)

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if v not in EXIT_TYPES:
            raise ValueError("motif attendu : vendue, donnee ou jetee")
        return v


class EventBody(BaseModel):
    at: str
    remaining_g: int = Field(ge=0)

    @field_validator("at")
    @classmethod
    def _at(cls, v: str) -> str:
        return normalize_at(v)


# ---------- Lecture ----------

SPOOL_SELECT = (
    "SELECT s.*, b.name AS brand, m.name AS material, f.material_id, f.brand_id, o.supplier_id, f.model, f.color_name, f.color_hex, f.translucent, f.rating, f.usage_status,"
    " b.default_tare_g, su.name AS supplier, o.order_date,"
    " TRIM(COALESCE(cu.first_name, '') || ' ' || COALESCE(cu.last_name, '')) AS sale_customer_name"
    " FROM spools s JOIN filaments f ON f.id = s.filament_id JOIN brands b ON b.id = f.brand_id"
    " JOIN materials m ON m.id = f.material_id"
    " LEFT JOIN orders o ON o.id = s.order_id LEFT JOIN suppliers su ON su.id = o.supplier_id"
    " LEFT JOIN customers cu ON cu.id = s.sale_customer_id")


def _events(conn, spool_id: int) -> list[sqlite3.Row]:
    """Relevés de la bobine, dans l'ordre (at, id)."""
    return conn.execute("SELECT * FROM remaining_events WHERE spool_id = ? ORDER BY at, id",
                        (spool_id,)).fetchall()


def _state(conn, spool: sqlite3.Row):
    return spool_state(conn, spool)


def _spool_out(conn, row: sqlite3.Row, costs: dict[int, dict]) -> dict:
    d = dict(row)
    model, color_name, default_tare = d.pop("model"), d.pop("color_name"), d.pop("default_tare_g")
    d["label"] = filament_label(d["brand"], model, d["material"], color_name, d["translucent"])
    d["translucent"] = bool(d["translucent"])
    d["model"], d["color_name"] = model, color_name
    st = _state(conn, row)
    d.update(remaining_g=st.remaining_g, percent=st.percent, status=st.status,
             opened_at=st.opened_at, finished_at=st.finished_at)
    if d["tare_g"] is not None:
        d["effective_tare_g"] = d["tare_g"]
    elif d["support"] == "marque":
        d["effective_tare_g"] = default_tare
    else:
        d["effective_tare_g"] = None
    d.update(costs[d["id"]])
    return d


def spool_out_by_id(conn, spool_id: int) -> dict:
    row = conn.execute(SPOOL_SELECT + " WHERE s.id = ?", (spool_id,)).fetchone()
    if row is None:
        raise NotFound("Bobine introuvable")
    out = {**_spool_out(conn, row, spool_costs(conn)), "warnings": warning_names(conn, row["filament_id"]),
           "chip": print_chips.has_chip(conn, spool_id)}  # puce Bambu Lab retenue : l'AMS la reconnaît
    c = conn.execute("SELECT * FROM customers WHERE id = ?", (row["sale_customer_id"],)).fetchone() \
        if row["sale_customer_id"] else None
    out["sale_customer"] = customer_out(c) if c else None
    # bénéfice de la vente, comme sur la fiche client ; None si non vendue ou si un prix manque
    out["sale_profit_cents"] = sale_profit(row, exit_costs(conn)) if row["exit_type"] == "vendue" else None
    return out


# ---------- Règles partagées ----------

def require_spool(conn, spool_id: int) -> sqlite3.Row:
    return require_row(conn, "spools", spool_id, "Bobine")


def _refuse_if_exited(spool: sqlite3.Row) -> None:
    if spool["exit_at"]:
        raise Conflict(EXITED)


def _location_kind(conn, location: str) -> str:
    """Type de l'emplacement (ams, external, stock, storage) ; 400 s'il n'existe pas dans la configuration."""
    kind = location_kind(conn, location)
    if kind is None:
        raise Invalid(f"Emplacement inconnu : {location}")
    return kind


def _check_move(conn, spool: sqlite3.Row, location: str) -> None:
    """Une bobine sortie du stock ou terminée n'est plus rangée nulle part (reste en « Stock ») ;
    seule une bobine sans relevé va dans « Commandé »."""
    kind = _location_kind(conn, location)
    if location != STOCK:
        _refuse_if_exited(spool)
    if location != STOCK and _state(conn, spool).status == "terminee":
        raise Conflict("Bobine terminée : elle n'est plus rangée nulle part")
    if location == ORDERED and spool["location"] != ORDERED and _events(conn, spool["id"]):
        raise Conflict("Seule une bobine pas encore entamée peut aller dans « Commandé »")


def place_spool(conn, spool_id: int, location: str) -> Optional[int]:
    """Place la bobine ; sur une place d'imprimante, l'occupant éventuel passe en STOCK (son id est renvoyé)."""
    occupant = None
    if is_printer(location_kind(conn, location)):
        row = conn.execute("SELECT id FROM spools WHERE location = ? AND id <> ?", (location, spool_id)).fetchone()
        if row is not None:
            occupant = row["id"]
            conn.execute("UPDATE spools SET location = 'STOCK' WHERE id = ?", (occupant,))
    conn.execute("UPDATE spools SET location = ? WHERE id = ?", (location, spool_id))
    return occupant


def _stock_if_finished(conn, spool_id: int) -> None:
    """Une bobine terminée n'est plus rangée nulle part : elle repasse en STOCK (emplacement neutre,
    jamais affiché pour une terminée), quel que soit son emplacement ; la place ou l'étagère se libère."""
    spool = require_spool(conn, spool_id)
    if spool["location"] != STOCK and _state(conn, spool).status == "terminee":
        conn.execute("UPDATE spools SET location = 'STOCK' WHERE id = ?", (spool_id,))


def last_event_at(conn, spool_id: int) -> Optional[str]:
    return conn.execute("SELECT MAX(at) FROM remaining_events WHERE spool_id = ?", (spool_id,)).fetchone()[0]


def add_event(conn, spool: sqlite3.Row, at: Optional[str], grams: int, finished: bool = False) -> dict:
    """Relevé de restant. À 0 g, la bobine n'est terminée que si `finished` : la personne l'a dit, ou l'AMS l'a vue se vider ;
    sinon elle reste à sa place, à vérifier."""
    _refuse_if_exited(spool)
    finished = finished or _state(conn, spool).status == "terminee"  # retaper 0 g ne la remet pas en doute
    if spool["location"] == ORDERED:
        raise Conflict("Bobine commandée : rangez-la d'abord")
    event_id = conn.execute("INSERT INTO remaining_events(spool_id, at, remaining_g) VALUES (?, ?, ?)",
                            (spool["id"], at or now_at(), grams)).lastrowid
    if grams == 0 and not finished:
        conn.execute("INSERT INTO unsure_empty(event_id) VALUES (?)", (event_id,))
    _stock_if_finished(conn, spool["id"])
    return spool_out_by_id(conn, spool["id"])


def _resolve_spool_body(conn, body: SpoolBody) -> dict:
    """Valeurs à enregistrer : références vérifiées, défauts appliqués."""
    filament = conn.execute("SELECT nominal_net_g FROM filaments WHERE id = ?", (body.filament_id,)).fetchone()
    if filament is None:
        raise Invalid("Référence inconnue")
    purchase_date = body.purchase_date
    if body.order_id is not None:
        order = conn.execute("SELECT order_date FROM orders WHERE id = ?", (body.order_id,)).fetchone()
        if order is None:
            raise Invalid("Commande inconnue")
        purchase_date = purchase_date or order["order_date"]
    if purchase_date is None:
        raise Invalid("Date d'achat requise")
    v = body.model_dump()
    v["purchase_date"] = purchase_date
    v["initial_net_g"] = body.initial_net_g or filament["nominal_net_g"]
    return v


SPOOL_COLS = ("filament_id", "order_id", "purchase_date", "price_cents", "initial_net_g", "support", "tare_g", "note")


# ---------- Bobines ----------

@router.get("/spools")
def list_spools(conn: DB, status: str = "", material_id: Optional[int] = None,
                brand_id: Optional[int] = None, location: str = "", q: str = "", include_finished: int = 0):
    where, params = [], []
    for cond, value in (("f.material_id = ?", material_id), ("f.brand_id = ?", brand_id)):
        if value is not None:
            where.append(cond)
            params.append(value)
    # emplacement : un code, ou « @printer » (places d'AMS et supports externes), « @stock » (Stock et
    # emplacements de stock), « @ams-<n> » (toutes les places de l'AMS numéro n)
    if location.startswith("@ams-"):
        where.append("s.location LIKE ?")
        params.append(f"AMS{location[5:]}-%")
    elif location == "@stock":
        where.append("(s.location = 'STOCK' OR s.location LIKE 'STO-%')")
    elif location == "@printer":
        codes = [l["code"] for l in all_locations(conn) if is_printer(l["kind"])] or [""]
        where.append(f"s.location IN ({', '.join('?' * len(codes))})")
        params += codes
    elif location:
        where.append("s.location = ?")
        params.append(location)
    sql = SPOOL_SELECT + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY s.id"
    costs = spool_costs(conn)
    out = [_spool_out(conn, r, costs) for r in conn.execute(sql, params).fetchall()]
    # état : « @all » (toutes), un statut, ou un type de sortie (vendue, donnee, jetee)
    if status in EXIT_TYPES:
        out = [s for s in out if s["status"] == "sortie" and s["exit_type"] == status]
    elif status and status != "@all":
        out = [s for s in out if s["status"] == status]
    elif not status and not include_finished:
        out = [s for s in out if s["status"] not in ("terminee", "sortie")]
    if location:  # un lieu : seulement les bobines qui y sont vraiment (ni terminées ni sorties du stock)
        out = [s for s in out if s["status"] not in ("terminee", "sortie")]
    if q.strip():
        found = matcher(q)
        out = [s for s in out if found((s["label"], s["note"], s["supplier"], s["sale_customer_name"]), s["id"])]
    return out


def _insert_spool(conn, v: dict) -> int:
    cur = conn.execute(
        f"INSERT INTO spools({', '.join(SPOOL_COLS)}, location, created_at)"
        f" VALUES ({', '.join('?' * len(SPOOL_COLS))}, 'STOCK', ?)",
        [v[c] for c in SPOOL_COLS] + [now_at()])
    return cur.lastrowid


@router.post("/spools")
def create_spool(body: SpoolBody, conn: DB):
    _location_kind(conn, body.location)
    spool_id = _insert_spool(conn, _resolve_spool_body(conn, body))
    moved = place_spool(conn, spool_id, body.location)
    return {**spool_out_by_id(conn, spool_id), "moved_to_stock": moved}


class BatchBody(BaseModel):
    spool: SpoolBody
    quantity: int = Field(ge=1, le=50)
    price_mode: Literal["unit", "lot"] = "unit"


@router.post("/spools/batch")
def create_spools_batch(body: BatchBody, conn: DB):
    """N bobines identiques en une fois (tout ou rien : une erreur annule la transaction de la requête).

    price_mode « lot » : spool.price_cents est le prix du lot, réparti à parts égales, centimes
    restants aux premières bobines."""
    if body.quantity > 1 and is_printer(_location_kind(conn, body.spool.location)):
        raise Invalid("Plusieurs bobines : choisissez Stock ou un emplacement de stock")
    _location_kind(conn, body.spool.location)
    v = _resolve_spool_body(conn, body.spool)
    price = body.spool.price_cents
    if body.price_mode == "lot" and price is not None:
        prices = allocate_fees(price, [1] * body.quantity)
    else:
        prices = [price] * body.quantity
    ids = [_insert_spool(conn, {**v, "price_cents": p}) for p in prices]
    for i in ids:  # quantité > 1 : jamais une place d'imprimante, donc personne n'est délogé
        place_spool(conn, i, body.spool.location)
    costs = spool_costs(conn)
    rows = [conn.execute(SPOOL_SELECT + " WHERE s.id = ?", (i,)).fetchone() for i in ids]
    return {"spools": [_spool_out(conn, r, costs) for r in rows]}


@router.get("/spools/{spool_id}")
def get_spool(spool_id: int, conn: DB):
    return spool_out_by_id(conn, spool_id)


@router.put("/spools/{spool_id}")
def update_spool(spool_id: int, body: SpoolBody, conn: DB):
    spool = require_spool(conn, spool_id)
    _check_move(conn, spool, body.location)
    v = _resolve_spool_body(conn, body)
    top = conn.execute("SELECT MAX(remaining_g) FROM remaining_events WHERE spool_id = ?", (spool_id,)).fetchone()[0]
    if top is not None and v["initial_net_g"] < top:
        raise Invalid(f"Filament au départ inférieur à un relevé de restant ({top} g)")
    conn.execute(f"UPDATE spools SET {', '.join(c + ' = ?' for c in SPOOL_COLS)} WHERE id = ?",
                 [v[c] for c in SPOOL_COLS] + [spool_id])
    moved = place_spool(conn, spool_id, body.location)
    return {**spool_out_by_id(conn, spool_id), "moved_to_stock": moved}


@router.delete("/spools/{spool_id}")
def delete_spool(spool_id: int, request: Request, conn: DB):
    require_spool(conn, spool_id)
    files = photo_filenames(conn, spool_id)
    # relevés et photos (lignes) partent avec la bobine (ON DELETE CASCADE)
    conn.execute("DELETE FROM spools WHERE id = ?", (spool_id,))
    conn.commit()  # fichiers supprimés seulement une fois la ligne définitivement supprimée
    delete_spool_photo_files(request.app.state.data_dir, files)
    return {"ok": True}


@router.post("/spools/{spool_id}/duplicate")
def duplicate_spool(spool_id: int, conn: DB):
    src = require_spool(conn, spool_id)
    # ni relevés, ni photos, ni sortie de stock ; emplacement STOCK (« Commandé » pour une bobine commandée)
    location = ORDERED if src["location"] == ORDERED else STOCK
    cur = conn.execute(
        f"INSERT INTO spools({', '.join(SPOOL_COLS)}, location, created_at)"
        f" VALUES ({', '.join('?' * len(SPOOL_COLS))}, ?, ?)",
        [src[c] for c in SPOOL_COLS] + [location, now_at()])
    return spool_out_by_id(conn, cur.lastrowid)


@router.put("/spools/{spool_id}/location")
def set_location(spool_id: int, body: LocationBody, conn: DB):
    spool = require_spool(conn, spool_id)
    _check_move(conn, spool, body.location)
    moved = place_spool(conn, spool_id, body.location)
    return {"spool": spool_out_by_id(conn, spool_id), "moved_to_stock": moved}


# ---------- Restant ----------

@router.post("/spools/{spool_id}/remaining")
def record_remaining(spool_id: int, body: RemainingBody, conn: DB):
    spool = require_spool(conn, spool_id)
    _refuse_if_exited(spool)
    initial = spool["initial_net_g"]
    value = Fraction(repr(body.value))  # valeur décimale exacte saisie
    if body.mode == "percent":
        if not 0 <= value <= 100:
            raise Invalid("Pourcentage hors limites (0 à 100)")
        net = initial * value / 100
    elif body.mode == "net":
        if not 0 <= value <= initial:
            raise Invalid(f"Restant hors limites (0 à {initial} g)")
        net = value
    else:
        tare = spool_out_by_id(conn, spool_id)["effective_tare_g"]
        if tare is None:
            raise Invalid("Poids de la bobine vide inconnu")
        net = value - tare
        if net < 0:
            raise Invalid(f"Poids sur la balance inférieur à celui de la bobine vide ({tare} g)")
        if net > initial:
            raise Invalid(f"Restant supérieur au filament au départ ({initial} g)")
    return add_event(conn, spool, body.at, round_cents(net))  # arrondi au gramme, demi vers le haut


@router.post("/spools/{spool_id}/finish")
def finish_spool(conn: DB, spool_id: int, body: Optional[AtBody] = None):
    # jamais avant le dernier relevé : daté plus tard, il cacherait cette confirmation
    at = max((body.at if body else None) or now_at(), last_event_at(conn, spool_id) or "")
    return add_event(conn, require_spool(conn, spool_id), at, 0, finished=True)


@router.get("/spools/{spool_id}/events")
def list_events(spool_id: int, conn: DB):
    spool = require_spool(conn, spool_id)
    out, before = [], spool["initial_net_g"]
    for e in _events(conn, spool_id):
        out.append({**dict(e), "before_g": before})
        before = e["remaining_g"]
    return out


def _require_event(conn, event_id: int) -> sqlite3.Row:
    return require_row(conn, "remaining_events", event_id, "Relevé")


@router.put("/events/{event_id}")
def update_event(event_id: int, body: EventBody, conn: DB):
    event = _require_event(conn, event_id)
    spool = require_spool(conn, event["spool_id"])
    if body.remaining_g > spool["initial_net_g"]:
        raise Invalid(f"Restant hors limites (0 à {spool['initial_net_g']} g)")
    if spool["exit_at"] and body.at > spool["exit_at"]:
        raise Invalid(f"Le relevé ne peut pas être postérieur à la sortie du stock ({spool['exit_at']})")
    conn.execute("UPDATE remaining_events SET at = ?, remaining_g = ? WHERE id = ?",
                 (body.at, body.remaining_g, event_id))
    if body.remaining_g:
        conn.execute("DELETE FROM unsure_empty WHERE event_id = ?", (event_id,))
    elif event["remaining_g"]:  # corrigé à 0 g : à vérifier ; déjà à 0 g : confirmé ou non, rien ne change
        conn.execute("INSERT INTO unsure_empty(event_id) VALUES (?)", (event_id,))
    _stock_if_finished(conn, spool["id"])
    return dict(_require_event(conn, event_id))


@router.delete("/events/{event_id}")
def delete_event(event_id: int, conn: DB):
    spool_id = _require_event(conn, event_id)["spool_id"]
    conn.execute("DELETE FROM remaining_events WHERE id = ?", (event_id,))
    _stock_if_finished(conn, spool_id)
    return {"ok": True}


# ---------- Sortie du stock ----------

def _exit_at(conn, spool_id: int, at: Optional[str]) -> str:
    """Date de sortie validée ; par défaut maintenant (ou le dernier relevé s'il est plus récent)."""
    last = last_event_at(conn, spool_id)
    if at is None:
        return max(now_at(), last or "")
    if last is not None and at < last:
        raise Invalid(f"La date de sortie précède le dernier relevé de restant ({last})")
    return at


def _save_exit(conn, spool_id: int, body: ExitBody) -> dict:
    if body.type == "vendue" and body.sale_price_cents is None:
        raise Invalid("Prix de vente requis")
    at = _exit_at(conn, spool_id, body.at)
    price = body.sale_price_cents if body.type == "vendue" else None
    customer = body.customer_id if body.type == "vendue" else None
    if customer is not None:
        require_row(conn, "customers", customer, "Client")
    conn.execute("UPDATE spools SET exit_type = ?, exit_at = ?, sale_price_cents = ?, sale_customer_id = ? WHERE id = ?",
                 (body.type, at, price, customer, spool_id))
    place_spool(conn, spool_id, "STOCK")
    return spool_out_by_id(conn, spool_id)


@router.post("/spools/{spool_id}/exit")
def exit_spool(spool_id: int, body: ExitBody, conn: DB):
    spool = require_spool(conn, spool_id)
    if spool["exit_at"]:
        raise Conflict("Bobine déjà sortie du stock")
    return _save_exit(conn, spool_id, body)


@router.put("/spools/{spool_id}/exit")
def correct_exit(spool_id: int, body: ExitBody, conn: DB):
    if not require_spool(conn, spool_id)["exit_at"]:
        raise Conflict("Bobine non sortie du stock")
    return _save_exit(conn, spool_id, body)


@router.delete("/spools/{spool_id}/exit")
def cancel_exit(spool_id: int, conn: DB):
    if not require_spool(conn, spool_id)["exit_at"]:
        raise Conflict("Bobine non sortie du stock")
    conn.execute("UPDATE spools SET exit_type = NULL, exit_at = NULL, sale_price_cents = NULL, sale_customer_id = NULL"
                 " WHERE id = ?", (spool_id,))
    return spool_out_by_id(conn, spool_id)


@router.get("/spools/{spool_id}/exit-preview")
def exit_preview(conn: DB, spool_id: int, at: Optional[str] = None):
    require_spool(conn, spool_id)
    try:
        at = _optional_at(at)
    except ValueError as exc:
        raise Invalid(f"Champ « at » invalide : {exc}") from None
    at = _exit_at(conn, spool_id, at)
    groups = load_groups(conn)
    group = next(g for g in groups.values() if any(s["id"] == spool_id for s in g.spools))
    return {"exit_cost_cents": exit_cost_preview(group, spool_id, at)}
