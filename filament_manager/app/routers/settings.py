"""Paramètres de l'application (seuil bas, regroupement par couleur)."""
import sqlite3

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..db import DB

router = APIRouter(prefix="/settings", tags=["paramètres"])


class AppSettings(BaseModel):
    low_threshold_g: int = Field(ge=0)
    group_by_color: bool


def read_settings(conn: sqlite3.Connection) -> dict:
    kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    return {"low_threshold_g": int(kv.get("low_threshold_g", 100)),
            "group_by_color": kv.get("group_by_color", "1") == "1"}


@router.get("")
def get_settings(conn: DB):
    return read_settings(conn)


@router.put("")
def put_settings(body: AppSettings, conn: DB):
    for key, value in (("low_threshold_g", str(body.low_threshold_g)),
                       ("group_by_color", "1" if body.group_by_color else "0")):
        conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)"
                     " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    return read_settings(conn)
