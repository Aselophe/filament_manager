"""Catalogue : marques, fournisseurs, matières, types de buse, buses, références, codes-barres, réglages."""
import re
import sqlite3
from typing import Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from ..db import DB
from ..errors import Conflict, Invalid, NotFound
from ..text_search import matcher
from ._common import refuse_if_used, require_row, spool_state
from .lines import all_warning_names, follow_rename, line_of

router = APIRouter()


# ---------- Listes simples (nom unique, insensible à la casse) ----------

class NameBody(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("le nom ne peut pas être vide")
        return v


def _url(v):
    """Lien web facultatif : vide → None ; « www.x.ch » → « https://www.x.ch » ; sinon http(s):// attendu."""
    if v is None or not str(v).strip():
        return None
    v = str(v).strip()
    if not re.match(r"^https?://", v, re.IGNORECASE):
        if re.match(r"^[\w-]+(\.[\w-]+)+(/|$)", v):
            return "https://" + v
        raise ValueError("adresse http:// ou https:// attendue")
    return v


class SupplierBody(NameBody):
    website: Optional[str] = Field(default=None, max_length=500)
    phone: Optional[str] = Field(default=None, max_length=50)
    email: Optional[str] = Field(default=None, max_length=200)

    @field_validator("website")
    @classmethod
    def _website(cls, v):
        return _url(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v):
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("adresse e-mail attendue (nom@exemple.ch)")
        return v


class BrandBody(NameBody):
    default_tare_g: Optional[int] = Field(default=None, ge=0)


def _check_name_free(conn, table: str, name: str, what: str, own_id: int | None = None) -> None:
    # casefold en Python : le lower() de SQLite ne gère pas les accents.
    for row in conn.execute(f"SELECT id, name FROM {table}").fetchall():
        if row["id"] != own_id and row["name"].casefold() == name.casefold():
            raise Conflict(f"{what} « {row['name']} » existe déjà")


def _simple_crud(path: str, table: str, what: str, body_model, extra_cols: tuple[str, ...],
                 used_by: list[tuple[str, str, str]]) -> None:
    cols = ("name",) + extra_cols

    def values(body) -> list:
        return [getattr(body, c) for c in cols]

    @router.get(f"/{path}", name=f"list_{table}")
    def list_items(conn: DB):
        return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY name COLLATE NOCASE")]

    @router.post(f"/{path}", name=f"create_{table}")
    def create_item(body: body_model, conn: DB):
        _check_name_free(conn, table, body.name, what)
        cur = conn.execute(
            f"INSERT INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", values(body))
        return dict(require_row(conn, table, cur.lastrowid, what))

    @router.put(f"/{path}/{{item_id}}", name=f"update_{table}")
    def update_item(item_id: int, body: body_model, conn: DB):
        require_row(conn, table, item_id, what)
        _check_name_free(conn, table, body.name, what, own_id=item_id)
        conn.execute(f"UPDATE {table} SET {', '.join(c + ' = ?' for c in cols)} WHERE id = ?",
                     values(body) + [item_id])
        return dict(require_row(conn, table, item_id, what))

    @router.delete(f"/{path}/{{item_id}}", name=f"delete_{table}")
    def delete_item(item_id: int, conn: DB):
        require_row(conn, table, item_id, what)
        refuse_if_used(conn, used_by, item_id)
        conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))
        return {"ok": True}


_simple_crud("materials", "materials", "Matière", NameBody, (), [("filaments", "material_id", "filament")])
_simple_crud("nozzle-types", "nozzle_types", "Type de buse", NameBody, (), [("nozzles", "type_id", "buse")])
_simple_crud("brands", "brands", "Marque", BrandBody, ("default_tare_g",), [("filaments", "brand_id", "filament")])
_simple_crud("suppliers", "suppliers", "Fournisseur", SupplierBody, ("website", "phone", "email"),
             [("orders", "supplier_id", "commande")])
_simple_crud("warnings", "warnings", "Avertissement", NameBody, (), [])


# ---------- Buses ----------

class NozzleBody(BaseModel):
    brand: str
    type_id: int
    diameter_mm: float = Field(gt=0)
    note: Optional[str] = None

    @field_validator("brand")
    @classmethod
    def _brand(cls, v: str) -> str:
        return v.strip()


NOZZLE_SELECT = ("SELECT n.*, t.name AS type_name FROM nozzles n JOIN nozzle_types t ON t.id = n.type_id")


def _nozzle_out(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["label"] = f"{d['brand']} {d.pop('type_name')} {d['diameter_mm']:g} mm"
    return d


def _get_nozzle(conn, nozzle_id: int) -> dict:
    row = conn.execute(NOZZLE_SELECT + " WHERE n.id = ?", (nozzle_id,)).fetchone()
    if row is None:
        raise NotFound("Buse introuvable")
    return _nozzle_out(row)


def _check_nozzle_type(conn, type_id: int) -> None:
    if conn.execute("SELECT 1 FROM nozzle_types WHERE id = ?", (type_id,)).fetchone() is None:
        raise Invalid("Type de buse inconnu")


@router.get("/nozzles")
def list_nozzles(conn: DB):
    return [_nozzle_out(r) for r in conn.execute(NOZZLE_SELECT + " ORDER BY n.brand COLLATE NOCASE, n.diameter_mm")]


@router.post("/nozzles")
def create_nozzle(body: NozzleBody, conn: DB):
    _check_nozzle_type(conn, body.type_id)
    cur = conn.execute("INSERT INTO nozzles(brand, type_id, diameter_mm, note) VALUES (?, ?, ?, ?)",
                       (body.brand, body.type_id, body.diameter_mm, body.note))
    return _get_nozzle(conn, cur.lastrowid)


@router.put("/nozzles/{nozzle_id}")
def update_nozzle(nozzle_id: int, body: NozzleBody, conn: DB):
    require_row(conn, "nozzles", nozzle_id, "Buse")
    _check_nozzle_type(conn, body.type_id)
    conn.execute("UPDATE nozzles SET brand = ?, type_id = ?, diameter_mm = ?, note = ? WHERE id = ?",
                 (body.brand, body.type_id, body.diameter_mm, body.note, nozzle_id))
    return _get_nozzle(conn, nozzle_id)


@router.delete("/nozzles/{nozzle_id}")
def delete_nozzle(nozzle_id: int, conn: DB):
    require_row(conn, "nozzles", nozzle_id, "Buse")
    # les réglages d'impression de cette buse partent avec elle (ON DELETE CASCADE)
    conn.execute("DELETE FROM nozzles WHERE id = ?", (nozzle_id,))
    return {"ok": True}


@router.post("/nozzles/{nozzle_id}/mount")
def mount_nozzle(nozzle_id: int, conn: DB):
    require_row(conn, "nozzles", nozzle_id, "Buse")
    conn.execute("UPDATE nozzles SET mounted = (id = ?)", (nozzle_id,))
    return _get_nozzle(conn, nozzle_id)


# ---------- Références de filament ----------

HEX_PATTERN = r"^#[0-9a-fA-F]{6}$"


class FilamentBody(BaseModel):
    brand_id: int
    model: str  # vide : filament sans nom de modèle (« Bambu Lab ASA »)
    material_id: int
    color_name: str
    color_hex: str = Field(default="#888888", pattern=HEX_PATTERN)
    translucent: bool = False
    diameter_mm: float = Field(default=1.75, gt=0)
    nominal_net_g: int = Field(default=1000, gt=0)
    note: Optional[str] = None
    barcodes: list[str] = []

    @field_validator("model")
    @classmethod
    def _model(cls, v: str) -> str:
        return v.strip()

    @field_validator("color_name")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("ne peut pas être vide")
        return v

    @field_validator("barcodes")
    @classmethod
    def _barcodes(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for code in (c.strip() for c in v):
            if not code:
                raise ValueError("un code-barres ne peut pas être vide")
            if code not in out:
                out.append(code)
        return out


FILAMENT_SELECT = (
    "SELECT f.*, b.name AS brand_name, m.name AS material_name FROM filaments f"
    " JOIN brands b ON b.id = f.brand_id JOIN materials m ON m.id = f.material_id")


def kind_text(model: str, material: str) -> str:
    """Modèle, suivi de la matière s'il ne la nomme pas déjà."""
    named = re.search(rf"(?<![A-Za-z0-9]){re.escape(material)}(?![A-Za-z])", model or "", re.IGNORECASE)
    return " ".join(p for p in (model, None if named else material) if p)


def color_text(name: str, translucent) -> str:
    """Nom de la couleur, suivi de « translucide » s'il ne le dit pas déjà (« Translucide », « Transparent »)."""
    if not translucent or re.search(r"translucid|translucent|transparent", name or "", re.IGNORECASE):
        return name
    return f"{name} translucide"


def filament_label(brand: str, model: str, material: str, color_name: str, translucent) -> str:
    """« Bambu Lab PLA Basic Noir » : la matière n'est pas répétée quand le modèle la nomme déjà
    (« PLA Basic », « PLA+ », « PETG »), mais reste pour « PCTG » avec la matière PC."""
    parts = [brand, kind_text(model, material), color_text(color_name, translucent)]
    return " ".join(p for p in parts if p)


def _filament_out(conn, row: sqlite3.Row) -> dict:
    d = dict(row)
    brand, material = d.pop("brand_name"), d.pop("material_name")
    d["translucent"] = bool(d["translucent"])
    d["label"] = filament_label(brand, d["model"], material, d["color_name"], d["translucent"])
    d["barcodes"] = [r["code"] for r in conn.execute(
        "SELECT code FROM barcodes WHERE filament_id = ? ORDER BY code", (d["id"],))]
    return d


def _get_filament(conn, filament_id: int) -> dict:
    row = conn.execute(FILAMENT_SELECT + " WHERE f.id = ?", (filament_id,)).fetchone()
    if row is None:
        raise NotFound("Filament introuvable")
    return _filament_out(conn, row)


def _check_filament_refs(conn, body: FilamentBody) -> None:
    require_ref = lambda t, i, what: (
        conn.execute(f"SELECT 1 FROM {t} WHERE id = ?", (i,)).fetchone() or _raise_invalid(what))
    require_ref("brands", body.brand_id, "Marque inconnue")
    require_ref("materials", body.material_id, "Matière inconnue")


def _raise_invalid(msg: str):
    raise Invalid(msg)


def _save_barcodes(conn, filament_id: int, codes: list[str]) -> None:
    for code in codes:
        owner = conn.execute("SELECT filament_id FROM barcodes WHERE code = ?", (code,)).fetchone()
        if owner is not None and owner["filament_id"] != filament_id:
            raise Conflict(f"Le code-barres « {code} » est déjà associé à un autre filament")
    conn.execute("DELETE FROM barcodes WHERE filament_id = ?", (filament_id,))
    conn.executemany("INSERT INTO barcodes(code, filament_id) VALUES (?, ?)", [(c, filament_id) for c in codes])


@router.get("/filaments")
def list_filaments(conn: DB, q: str = ""):
    rows = conn.execute(FILAMENT_SELECT + " ORDER BY b.name COLLATE NOCASE, COALESCE(NULLIF(f.model, ''), m.name) COLLATE NOCASE, f.color_name").fetchall()
    out = [_filament_out(conn, r) for r in rows]
    if q.strip():
        found = matcher(q)
        out = [f for f in out if found((f["label"],))]
    return out


@router.post("/filaments")
def create_filament(body: FilamentBody, conn: DB):
    _check_filament_refs(conn, body)
    cur = conn.execute(
        "INSERT INTO filaments(brand_id, model, material_id, color_name, color_hex, translucent,"
        " diameter_mm, nominal_net_g, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (body.brand_id, body.model, body.material_id, body.color_name, body.color_hex, int(body.translucent),
         body.diameter_mm, body.nominal_net_g, body.note))
    _save_barcodes(conn, cur.lastrowid, body.barcodes)
    return _get_filament(conn, cur.lastrowid)


SUMMARY_COUNTS = ("commandee", "neuve", "entamee", "terminee", "vendue", "donnee", "jetee")


@router.get("/filaments/summary")
def filaments_summary(conn: DB):
    """Cumul par référence (tous statuts) : nombre de bobines par état et poids restant."""
    out: dict[int, dict] = {}
    warnings = all_warning_names(conn)
    for r in conn.execute(FILAMENT_SELECT + " ORDER BY f.id").fetchall():
        out[r["id"]] = {
            "filament_id": r["id"],
            "label": filament_label(r["brand_name"], r["model"], r["material_name"], r["color_name"], r["translucent"]),
            "brand_id": r["brand_id"], "brand": r["brand_name"],
            "material_id": r["material_id"], "material": r["material_name"],
            "color_name": r["color_name"], "color_hex": r["color_hex"], "translucent": bool(r["translucent"]),
            "model": r["model"], "counts": dict.fromkeys(SUMMARY_COUNTS, 0), "remaining_g": 0,
            "rating": r["rating"], "usage_status": r["usage_status"], "warnings": warnings.get(r["id"], [])}
    for s in conn.execute("SELECT * FROM spools").fetchall():
        st = spool_state(conn, s)  # même calcul d'état que GET /api/spools
        entry = out[s["filament_id"]]
        key = s["exit_type"] if st.status == "sortie" else st.status
        entry["counts"][key] += 1
        if st.status in ("neuve", "entamee"):
            entry["remaining_g"] += st.remaining_g
    return list(out.values())


@router.get("/colors")
def list_colors(conn: DB):
    """Couleurs déjà utilisées, distinctes par (nom sans casse ni espaces, translucide) ;
    nom et teinte de la référence la plus récente."""
    seen: dict[tuple, dict] = {}
    for r in conn.execute("SELECT color_name, color_hex, translucent FROM filaments ORDER BY id DESC"):
        key = (r["color_name"].casefold().strip(), bool(r["translucent"]))
        seen.setdefault(key, {"name": r["color_name"].strip(), "hex": r["color_hex"],
                              "translucent": bool(r["translucent"])})
    return sorted(seen.values(), key=lambda c: (c["name"].casefold(), c["translucent"]))


@router.get("/filaments/{filament_id}")
def get_filament(filament_id: int, conn: DB):
    return _get_filament(conn, filament_id)


@router.put("/filaments/{filament_id}")
def update_filament(filament_id: int, body: FilamentBody, conn: DB):
    old = line_of(conn, filament_id)
    _check_filament_refs(conn, body)
    conn.execute(
        "UPDATE filaments SET brand_id = ?, model = ?, material_id = ?, color_name = ?, color_hex = ?,"
        " translucent = ?, diameter_mm = ?, nominal_net_g = ?, note = ? WHERE id = ?",
        (body.brand_id, body.model, body.material_id, body.color_name, body.color_hex, int(body.translucent),
         body.diameter_mm, body.nominal_net_g, body.note, filament_id))
    follow_rename(conn, old, (body.brand_id, body.material_id, body.model))
    _save_barcodes(conn, filament_id, body.barcodes)
    return _get_filament(conn, filament_id)


class ColorBody(BaseModel):
    color_hex: str = Field(pattern=HEX_PATTERN)


@router.put("/filaments/{filament_id}/color")
def put_color(filament_id: int, body: ColorBody, conn: DB):
    """La pastille seule, pour toutes les bobines de ce filament ; son nom et le reste ne changent pas."""
    require_row(conn, "filaments", filament_id, "Filament")
    conn.execute("UPDATE filaments SET color_hex = ? WHERE id = ?", (body.color_hex, filament_id))
    return _get_filament(conn, filament_id)


USAGE_STATUSES = ("ok", "plus_livrable", "bloquee", "incompatible")


class ReviewBody(BaseModel):
    """Avis sur une référence : note 1 à 10 (vide = sans note), commentaire, statut d'usage."""
    rating: Optional[int] = Field(default=None, ge=1, le=10)
    review: Optional[str] = Field(default=None, max_length=2000)
    usage_status: Literal["ok", "plus_livrable", "bloquee", "incompatible"] = "ok"

    @field_validator("review", mode="before")
    @classmethod
    def _blank(cls, v):
        return v.strip() or None if isinstance(v, str) else v


@router.put("/filaments/{filament_id}/review")
def put_review(filament_id: int, body: ReviewBody, conn: DB):
    require_row(conn, "filaments", filament_id, "Filament")
    conn.execute("UPDATE filaments SET rating = ?, review = ?, usage_status = ? WHERE id = ?",
                 (body.rating, body.review, body.usage_status, filament_id))
    return _get_filament(conn, filament_id)


@router.delete("/filaments/{filament_id}")
def delete_filament(filament_id: int, conn: DB):
    require_row(conn, "filaments", filament_id, "Filament")
    refuse_if_used(conn, [("spools", "filament_id", "bobine")], filament_id)
    # codes-barres et réglages d'impression partent avec la référence (ON DELETE CASCADE)
    conn.execute("DELETE FROM filaments WHERE id = ?", (filament_id,))
    return {"ok": True}


# Code passé en paramètre de requête : un code peut contenir « / » (ou « .. »),
# qu'un segment de chemin ne transporterait pas tel quel.
@router.get("/barcodes")
def lookup_barcode(code: str, conn: DB):
    row = conn.execute("SELECT filament_id FROM barcodes WHERE code = ?", (code.strip(),)).fetchone()
    if row is None:
        raise NotFound("Code-barres inconnu")
    return {"filament": _get_filament(conn, row["filament_id"])}


