"""Fiche fabricant et réglages d'impression, par gamme (marque + modèle + matière) et par couleur.

Chaque couleur (référence) reprend les valeurs de sa gamme, champ par champ, sauf celles qu'elle
renseigne elle-même (NULL = valeur de la gamme). Les réponses donnent la valeur effective et sa source
(« gamme » ou « couleur »).
"""
import re
import sqlite3
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from ..db import DB
from ..errors import NotFound
from ._common import require_row

router = APIRouter()

SPEC_COLS = ("nozzle_min_c", "nozzle_max_c", "bed_min_c", "bed_max_c", "chamber_min_c", "chamber_max_c",
             "speed_max_mm_s", "fan_min_pct", "fan_max_pct", "dry_temp_c", "dry_hours", "softening_c",
             "density_g_cm3", "plate", "datasheet_url", "note")
SPEC_RANGES = (("nozzle_min_c", "nozzle_max_c", "Température buse"), ("bed_min_c", "bed_max_c", "Température plateau"),
               ("chamber_min_c", "chamber_max_c", "Température caisson"), ("fan_min_pct", "fan_max_pct", "Ventilateur"))
SETTING_COLS = ("nozzle_temp_c", "bed_temp_c", "chamber_temp_c", "speed_mm_s", "k_factor", "flow_ratio",
                "max_volumetric_mm3_s", "note")
URL = re.compile(r"^https?://\S+$", re.IGNORECASE)


def model_key(model: str) -> str:
    """Clé de gamme d'un modèle, comme SQLite la compare (TRIM, COLLATE NOCASE) : espaces de bord retirés,
    majuscules ASCII seules confondues (« Élite » et « élite » restent deux gammes)."""
    return "".join(c.lower() if c.isascii() else c for c in model.strip(" "))


def _blank_to_none(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class SpecBody(BaseModel):
    nozzle_min_c: Optional[int] = Field(default=None, ge=0, le=500)
    nozzle_max_c: Optional[int] = Field(default=None, ge=0, le=500)
    bed_min_c: Optional[int] = Field(default=None, ge=0, le=200)
    bed_max_c: Optional[int] = Field(default=None, ge=0, le=200)
    chamber_min_c: Optional[int] = Field(default=None, ge=0, le=150)
    chamber_max_c: Optional[int] = Field(default=None, ge=0, le=150)
    speed_max_mm_s: Optional[int] = Field(default=None, ge=0, le=2000)
    fan_min_pct: Optional[int] = Field(default=None, ge=0, le=100)
    fan_max_pct: Optional[int] = Field(default=None, ge=0, le=100)
    dry_temp_c: Optional[int] = Field(default=None, ge=0, le=200)
    dry_hours: Optional[float] = Field(default=None, ge=0, le=96)
    softening_c: Optional[int] = Field(default=None, ge=0, le=500)
    density_g_cm3: Optional[float] = Field(default=None, gt=0, le=5)
    plate: Optional[str] = Field(default=None, max_length=200)
    datasheet_url: Optional[str] = Field(default=None, max_length=1000)
    note: Optional[str] = Field(default=None, max_length=2000)

    _blank = field_validator("plate", "datasheet_url", "note", mode="before")(_blank_to_none)

    @field_validator("datasheet_url")
    @classmethod
    def _url(cls, v):
        if v is not None and not URL.match(v):
            raise ValueError("Lien de la fiche technique : adresse http:// ou https:// attendue")
        return v

    @model_validator(mode="after")
    def _ranges(self):
        for lo, hi, label in SPEC_RANGES:
            a, b = getattr(self, lo), getattr(self, hi)
            if a is not None and b is not None and a > b:
                raise ValueError(f"{label} : le minimum dépasse le maximum")
        return self


class SettingsBody(BaseModel):
    nozzle_temp_c: Optional[int] = Field(default=None, ge=0, le=500)
    bed_temp_c: Optional[int] = Field(default=None, ge=0, le=200)
    chamber_temp_c: Optional[int] = Field(default=None, ge=0, le=150)
    speed_mm_s: Optional[int] = Field(default=None, ge=0, le=2000)
    k_factor: Optional[float] = Field(default=None, ge=0, le=2)
    flow_ratio: Optional[float] = Field(default=None, gt=0, le=2)
    max_volumetric_mm3_s: Optional[float] = Field(default=None, gt=0, le=200)
    note: Optional[str] = Field(default=None, max_length=2000)

    _blank = field_validator("note", mode="before")(_blank_to_none)


class LineKey(BaseModel):
    brand_id: int
    material_id: int
    model: str

    @field_validator("model")
    @classmethod
    def _model(cls, v):
        return v.strip(" ")


class LineSpecBody(SpecBody, LineKey):
    pass


class LineSettingsBody(SettingsBody, LineKey):
    pass


# ---------- Aides ----------

def line_of(conn: sqlite3.Connection, filament_id: int) -> tuple[int, int, str]:
    f = require_row(conn, "filaments", filament_id, "Référence")
    return f["brand_id"], f["material_id"], f["model"].strip(" ")


def _require_line(conn, brand_id: int, material_id: int, model: str) -> list[sqlite3.Row]:
    """Références de la gamme (au moins une, sinon NotFound)."""
    rows = conn.execute(
        "SELECT f.*, b.name AS brand, m.name AS material FROM filaments f JOIN brands b ON b.id = f.brand_id"
        " JOIN materials m ON m.id = f.material_id"
        " WHERE f.brand_id = ? AND f.material_id = ? AND TRIM(f.model) = ? COLLATE NOCASE ORDER BY f.id",
        (brand_id, material_id, model.strip(" "))).fetchall()
    if not rows:
        raise NotFound("Gamme introuvable (aucune référence de cette marque, de ce modèle et de cette matière)")
    return rows


LINE_WHERE = "brand_id = ? AND material_id = ? AND model = ?"


def _values(row, cols) -> dict:
    return {c: (row[c] if row is not None else None) for c in cols}


def _merge(gamme: dict, own: dict, cols) -> tuple[dict, dict]:
    effective, sources = {}, {}
    for c in cols:
        if own.get(c) is not None:
            effective[c], sources[c] = own[c], "couleur"
        elif gamme.get(c) is not None:
            effective[c], sources[c] = gamme[c], "gamme"
        else:
            effective[c], sources[c] = None, None
    return effective, sources


def _upsert(conn, table: str, keys: dict, values: dict, cols) -> None:
    """Enregistre les valeurs ; toutes vides : la ligne est supprimée (tout revient à la gamme / à rien)."""
    where = " AND ".join(f"{k} = ?" for k in keys)
    if all(values.get(c) is None for c in cols):
        conn.execute(f"DELETE FROM {table} WHERE {where}", list(keys.values()))
        return
    names = list(keys) + list(cols)
    conn.execute(
        f"INSERT INTO {table}({', '.join(names)}) VALUES ({', '.join('?' * len(names))})"
        f" ON CONFLICT({', '.join(keys)}) DO UPDATE SET " + ", ".join(f"{c} = excluded.{c}" for c in cols),
        list(keys.values()) + [values.get(c) for c in cols])


def follow_rename(conn: sqlite3.Connection, old: tuple[int, int, str], new: tuple[int, int, str]) -> None:
    """Une référence change de marque, de matière ou de modèle : ses valeurs de gamme la suivent.

    Nouvelle gamme sans aucune autre référence : elle reçoit les valeurs de l'ancienne (copiées si
    l'ancienne garde d'autres couleurs). Nouvelle gamme déjà existante : la référence prend ses valeurs.
    Ancienne gamme sans plus aucune référence : ses valeurs sont retirées.
    À appeler après la mise à jour de la référence."""
    ob, om, omodel = old
    nb, nm, nmodel = new
    if (ob, om, model_key(omodel)) == (nb, nm, model_key(nmodel)):
        return
    members = lambda b, m, model: conn.execute(
        "SELECT COUNT(*) FROM filaments WHERE brand_id = ? AND material_id = ? AND TRIM(model) = ? COLLATE NOCASE",
        (b, m, model.strip(" "))).fetchone()[0]
    old_key, new_key = (ob, om, omodel.strip(" ")), (nb, nm, nmodel.strip(" "))
    if members(*new_key) == 1:  # la référence renommée est seule dans sa nouvelle gamme
        for table, extra, cols in (("line_specs", (), SPEC_COLS), ("line_print_settings", ("nozzle_id",), SETTING_COLS),
                                   ("line_warnings", ("warning_id",), ())):
            conn.execute(f"DELETE FROM {table} WHERE {LINE_WHERE}", new_key)
            names = ", ".join(extra + cols)
            conn.execute(f"INSERT INTO {table}(brand_id, material_id, model, {names})"
                         f" SELECT ?, ?, ?, {names} FROM {table} WHERE {LINE_WHERE}", new_key + old_key)
    if members(*old_key) == 0:
        for table in ("line_specs", "line_print_settings", "line_warnings"):
            conn.execute(f"DELETE FROM {table} WHERE {LINE_WHERE}", old_key)


def _nozzles(conn) -> dict[int, sqlite3.Row]:
    return {r["id"]: r for r in conn.execute(
        "SELECT n.*, t.name AS type_name FROM nozzles n JOIN nozzle_types t ON t.id = n.type_id")}


def _nozzle_label(n) -> str:
    return f"{n['brand']} {n['type_name']} {n['diameter_mm']:g} mm"


def settings_list(conn: sqlite3.Connection, filament_id: int) -> list[dict]:
    """Réglages effectifs par buse (gamme, puis valeurs de la couleur), avec leur source."""
    line = line_of(conn, filament_id)
    gamme = {r["nozzle_id"]: _values(r, SETTING_COLS) for r in conn.execute(
        f"SELECT * FROM line_print_settings WHERE {LINE_WHERE}", line)}
    own = {r["nozzle_id"]: _values(r, SETTING_COLS) for r in conn.execute(
        "SELECT * FROM print_settings WHERE filament_id = ?", (filament_id,))}
    nozzles = _nozzles(conn)
    out = []
    for nid in sorted(set(gamme) | set(own), key=lambda i: (nozzles[i]["brand"].casefold(), nozzles[i]["diameter_mm"], i)):
        effective, sources = _merge(gamme.get(nid, {}), own.get(nid, {}), SETTING_COLS)
        out.append({"nozzle_id": nid, "nozzle_label": _nozzle_label(nozzles[nid]), **effective,
                    "sources": sources, "own": nid in own, "own_values": own.get(nid), "gamme": gamme.get(nid)})
    return out


# ---------- Fiche fabricant d'une couleur ----------

@router.get("/filaments/{filament_id}/spec")
def get_filament_spec(filament_id: int, conn: DB):
    line = line_of(conn, filament_id)
    gamme = _values(conn.execute(f"SELECT * FROM line_specs WHERE {LINE_WHERE}", line).fetchone(), SPEC_COLS)
    own = _values(conn.execute("SELECT * FROM filament_specs WHERE filament_id = ?", (filament_id,)).fetchone(), SPEC_COLS)
    effective, sources = _merge(gamme, own, SPEC_COLS)
    names = conn.execute("SELECT b.name AS brand, m.name AS material FROM brands b, materials m"
                         " WHERE b.id = ? AND m.id = ?", line[:2]).fetchone()
    return {"line": {"brand_id": line[0], "material_id": line[1], "model": line[2],
                     "brand": names["brand"], "material": names["material"]},
            "gamme": gamme, "own": own, "effective": effective, "sources": sources}


@router.put("/filaments/{filament_id}/spec")
def put_filament_spec(filament_id: int, body: SpecBody, conn: DB):
    require_row(conn, "filaments", filament_id, "Référence")
    _upsert(conn, "filament_specs", {"filament_id": filament_id}, body.model_dump(), SPEC_COLS)
    return get_filament_spec(filament_id, conn)


# ---------- Réglages par buse d'une couleur ----------

@router.get("/filaments/{filament_id}/settings")
def list_print_settings(filament_id: int, conn: DB):
    return settings_list(conn, filament_id)


def _one(conn, filament_id: int, nozzle_id: int) -> Optional[dict]:
    return next((s for s in settings_list(conn, filament_id) if s["nozzle_id"] == nozzle_id), None)


@router.put("/filaments/{filament_id}/settings/{nozzle_id}")
def put_print_settings(filament_id: int, nozzle_id: int, body: SettingsBody, conn: DB):
    require_row(conn, "filaments", filament_id, "Référence")
    require_row(conn, "nozzles", nozzle_id, "Buse")
    _upsert(conn, "print_settings", {"filament_id": filament_id, "nozzle_id": nozzle_id}, body.model_dump(), SETTING_COLS)
    return _one(conn, filament_id, nozzle_id)


@router.delete("/filaments/{filament_id}/settings/{nozzle_id}")
def delete_print_settings(filament_id: int, nozzle_id: int, conn: DB):
    """Valeurs propres à la couleur supprimées : celles de la gamme s'appliquent de nouveau."""
    cur = conn.execute("DELETE FROM print_settings WHERE filament_id = ? AND nozzle_id = ?", (filament_id, nozzle_id))
    if cur.rowcount == 0:
        raise NotFound("Réglage introuvable")
    return {"ok": True}


@router.post("/filaments/{filament_id}/settings/{nozzle_id}/copy-from/{other_nozzle_id}")
def copy_print_settings(filament_id: int, nozzle_id: int, other_nozzle_id: int, conn: DB):
    """Valeurs de la couleur pour une autre buse, recopiées pour cette buse."""
    require_row(conn, "filaments", filament_id, "Référence")
    require_row(conn, "nozzles", nozzle_id, "Buse")
    src = conn.execute("SELECT * FROM print_settings WHERE filament_id = ? AND nozzle_id = ?",
                       (filament_id, other_nozzle_id)).fetchone()
    if src is None:
        raise NotFound("Aucun réglage à copier pour cette buse")
    _upsert(conn, "print_settings", {"filament_id": filament_id, "nozzle_id": nozzle_id},
            _values(src, SETTING_COLS), SETTING_COLS)
    return _one(conn, filament_id, nozzle_id)


# ---------- Gammes ----------

@router.get("/lines")
def list_lines(conn: DB):
    spec_rows = {(r["brand_id"], r["material_id"], model_key(r["model"])): r for r in conn.execute("SELECT * FROM line_specs")}
    settings_count: dict[tuple, int] = {}
    for r in conn.execute("SELECT brand_id, material_id, model FROM line_print_settings"):
        k = (r["brand_id"], r["material_id"], model_key(r["model"]))
        settings_count[k] = settings_count.get(k, 0) + 1
    own_spec = {r["filament_id"]: sum(r[c] is not None for c in SPEC_COLS) for r in conn.execute("SELECT * FROM filament_specs")}
    own_settings: dict[int, int] = {}
    for r in conn.execute("SELECT filament_id FROM print_settings"):
        own_settings[r[0]] = own_settings.get(r[0], 0) + 1
    lines: dict[tuple, dict] = {}
    for f in conn.execute(
            "SELECT f.*, b.name AS brand, m.name AS material FROM filaments f JOIN brands b ON b.id = f.brand_id"
            " JOIN materials m ON m.id = f.material_id ORDER BY f.id"):
        k = (f["brand_id"], f["material_id"], model_key(f["model"]))
        line = lines.setdefault(k, {
            "brand_id": f["brand_id"], "brand": f["brand"], "material_id": f["material_id"], "material": f["material"],
            "model": f["model"].strip(" "),
            "spec_count": sum(spec_rows[k][c] is not None for c in SPEC_COLS) if k in spec_rows else 0,
            "settings_count": settings_count.get(k, 0), "colors": []})
        line["colors"].append({"id": f["id"], "color_name": f["color_name"], "color_hex": f["color_hex"],
                               "translucent": bool(f["translucent"]), "own_spec_count": own_spec.get(f["id"], 0),
                               "own_settings_count": own_settings.get(f["id"], 0)})
    out = sorted(lines.values(), key=lambda x: (x["brand"].casefold(), (x["model"] or x["material"]).casefold(), x["material"].casefold()))
    for line in out:
        line["colors"].sort(key=lambda c: (c["color_name"].casefold(), c["id"]))
    return out


@router.get("/lines/detail")
def line_detail(conn: DB, brand_id: int = Query(), material_id: int = Query(), model: str = Query()):
    rows = _require_line(conn, brand_id, material_id, model)
    key = (brand_id, material_id, model.strip(" "))
    spec = _values(conn.execute(f"SELECT * FROM line_specs WHERE {LINE_WHERE}", key).fetchone(), SPEC_COLS)
    nozzles = _nozzles(conn)
    settings = [{"nozzle_id": r["nozzle_id"], "nozzle_label": _nozzle_label(nozzles[r["nozzle_id"]]),
                 **_values(r, SETTING_COLS)}
                for r in conn.execute(f"SELECT * FROM line_print_settings WHERE {LINE_WHERE}", key)]
    settings.sort(key=lambda x: (x["nozzle_label"].casefold(), x["nozzle_id"]))
    line = next(x for x in list_lines(conn) if (x["brand_id"], x["material_id"], model_key(x["model"]))
                == (brand_id, material_id, model_key(model)))
    return {"brand_id": brand_id, "material_id": material_id, "brand": rows[0]["brand"], "material": rows[0]["material"],
            "model": rows[0]["model"].strip(" "), "spec": spec, "settings": settings, "colors": line["colors"]}


@router.put("/lines/spec")
def put_line_spec(body: LineSpecBody, conn: DB):
    _require_line(conn, body.brand_id, body.material_id, body.model)
    values = body.model_dump()
    keys = {"brand_id": body.brand_id, "material_id": body.material_id, "model": body.model}
    _upsert(conn, "line_specs", keys, values, SPEC_COLS)
    return line_detail(conn, body.brand_id, body.material_id, body.model)


@router.put("/lines/settings/{nozzle_id}")
def put_line_settings(nozzle_id: int, body: LineSettingsBody, conn: DB):
    _require_line(conn, body.brand_id, body.material_id, body.model)
    require_row(conn, "nozzles", nozzle_id, "Buse")
    keys = {"brand_id": body.brand_id, "material_id": body.material_id, "model": body.model, "nozzle_id": nozzle_id}
    _upsert(conn, "line_print_settings", keys, body.model_dump(), SETTING_COLS)
    return line_detail(conn, body.brand_id, body.material_id, body.model)


@router.delete("/lines/settings/{nozzle_id}")
def delete_line_settings(nozzle_id: int, conn: DB, brand_id: int = Query(), material_id: int = Query(),
                         model: str = Query()):
    cur = conn.execute(f"DELETE FROM line_print_settings WHERE {LINE_WHERE} AND nozzle_id = ?",
                       (brand_id, material_id, model.strip(" "), nozzle_id))
    if cur.rowcount == 0:
        raise NotFound("Réglage introuvable")
    return {"ok": True}


# ---------- Avertissements (gamme ou référence) ----------

class WarningIds(BaseModel):
    ids: list[int] = []


class LineWarningsBody(WarningIds, LineKey):
    pass


def _check_warning_ids(conn, ids: list[int]) -> list[int]:
    ids = sorted(set(ids))
    known = {r["id"] for r in conn.execute("SELECT id FROM warnings")}
    unknown = [i for i in ids if i not in known]
    if unknown:
        raise NotFound(f"Avertissement introuvable : {unknown[0]}")
    return ids


def warning_names(conn: sqlite3.Connection, filament_id: int) -> list[str]:
    """Avertissements d'une référence : ceux de sa gamme et les siens, sans doublon, par nom."""
    line = line_of(conn, filament_id)
    return [r["name"] for r in conn.execute(
        "SELECT name FROM warnings WHERE id IN ("
        f" SELECT warning_id FROM line_warnings WHERE {LINE_WHERE}"
        " UNION SELECT warning_id FROM filament_warnings WHERE filament_id = ?) ORDER BY name COLLATE NOCASE",
        line + (filament_id,))]


@router.get("/filaments/{filament_id}/warnings")
def get_filament_warnings(filament_id: int, conn: DB):
    """Avertissements cochés : pour la gamme (« line ») et pour la référence seule (« own »)."""
    line = line_of(conn, filament_id)
    return {
        "line": [r[0] for r in conn.execute(f"SELECT warning_id FROM line_warnings WHERE {LINE_WHERE}", line)],
        "own": [r[0] for r in conn.execute("SELECT warning_id FROM filament_warnings WHERE filament_id = ?",
                                           (filament_id,))],
        "names": warning_names(conn, filament_id)}


@router.put("/filaments/{filament_id}/warnings")
def put_filament_warnings(filament_id: int, body: WarningIds, conn: DB):
    require_row(conn, "filaments", filament_id, "Référence")
    ids = _check_warning_ids(conn, body.ids)
    conn.execute("DELETE FROM filament_warnings WHERE filament_id = ?", (filament_id,))
    conn.executemany("INSERT INTO filament_warnings(filament_id, warning_id) VALUES (?, ?)",
                     [(filament_id, i) for i in ids])
    return get_filament_warnings(filament_id, conn)


@router.get("/lines/warnings")
def get_line_warnings(conn: DB, brand_id: int = Query(), material_id: int = Query(), model: str = Query()):
    _require_line(conn, brand_id, material_id, model)
    return [r[0] for r in conn.execute(f"SELECT warning_id FROM line_warnings WHERE {LINE_WHERE}",
                                       (brand_id, material_id, model.strip(" ")))]


@router.put("/lines/warnings")
def put_line_warnings(body: LineWarningsBody, conn: DB):
    _require_line(conn, body.brand_id, body.material_id, body.model)
    ids = _check_warning_ids(conn, body.ids)
    key = (body.brand_id, body.material_id, body.model)
    conn.execute(f"DELETE FROM line_warnings WHERE {LINE_WHERE}", key)
    conn.executemany("INSERT INTO line_warnings(brand_id, material_id, model, warning_id) VALUES (?, ?, ?, ?)",
                     [key + (i,) for i in ids])
    return ids


def all_warning_names(conn: sqlite3.Connection) -> dict[int, list[str]]:
    """Avertissements de chaque référence (gamme et les siens, sans doublon, par nom), en une fois pour les listes."""
    names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM warnings")}
    if not names:
        return {}
    by_line: dict[tuple, set] = {}
    for r in conn.execute("SELECT brand_id, material_id, model, warning_id FROM line_warnings"):
        by_line.setdefault((r["brand_id"], r["material_id"], model_key(r["model"])), set()).add(r["warning_id"])
    own: dict[int, set] = {}
    for r in conn.execute("SELECT filament_id, warning_id FROM filament_warnings"):
        own.setdefault(r["filament_id"], set()).add(r["warning_id"])
    out = {}
    for f in conn.execute("SELECT id, brand_id, material_id, model FROM filaments"):
        ids = by_line.get((f["brand_id"], f["material_id"], model_key(f["model"])), set()) | own.get(f["id"], set())
        if ids:
            out[f["id"]] = sorted((names[i] for i in ids), key=str.casefold)
    return out
