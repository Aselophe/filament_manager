"""Paramètres de l'application : seuil bas, supports externes, nom de « Stock »."""
import sqlite3

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from ..db import DB
from ..locations import check_storage_name, external_codes, installation_settings, refuse_if_occupied

router = APIRouter(prefix="/settings", tags=["paramètres"])


class AppSettings(BaseModel):
    low_threshold_g: int = Field(ge=0)  # un ancien champ group_by_color envoyé est ignoré
    external_slots: int | None = Field(default=None, ge=0, le=2)  # absent : inchangé (anciens clients)
    stock_name: str | None = None

    @field_validator("stock_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("le nom ne peut pas être vide")
        return v


def read_settings(conn: sqlite3.Connection) -> dict:
    kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    return {"low_threshold_g": int(kv.get("low_threshold_g", 100)), **installation_settings(conn)}


def _set(conn, key: str, value: str) -> None:
    conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)"
                 " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


@router.get("")
def get_settings(conn: DB):
    return read_settings(conn)


@router.put("")
def put_settings(body: AppSettings, conn: DB):
    if body.external_slots is not None:
        current = installation_settings(conn)["external_slots"]
        for i, code in enumerate(external_codes(current)[body.external_slots:], start=body.external_slots + 1):
            refuse_if_occupied(conn, [code], "Externe" if i == 1 else f"Externe {i}")
        _set(conn, "external_slots", str(body.external_slots))
    if body.stock_name is not None:
        check_storage_name(conn, body.stock_name, own_id=0)
        _set(conn, "stock_name", body.stock_name)
    _set(conn, "low_threshold_g", str(body.low_threshold_g))
    return read_settings(conn)
