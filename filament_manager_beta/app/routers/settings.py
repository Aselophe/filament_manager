"""Paramètres de l'application : supports externes, nom de « Stock », affichage des commandes,
sauvegarde automatique."""
import os
import sqlite3
import time
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from ..db import DB
from ..locations import check_storage_name, installation_settings, set_external_count
from ..services.normal_module import is_beta
from ..services.notify import TARGET_PATTERN

router = APIRouter(prefix="/settings", tags=["paramètres"])


class AppSettings(BaseModel):
    # seuil bas : retiré (0.4.4) ; encore accepté pour les anciens clients, ignoré
    low_threshold_g: int | None = Field(default=None, ge=0)
    external_slots: int | None = Field(default=None, ge=0, le=2)  # absent : inchangé (anciens clients)
    stock_name: str | None = None
    # liste des commandes : ordre des regroupements, commandes dont toutes les bobines sont consommées
    orders_grouping: Literal["annee-fournisseur-mois", "annee-mois-fournisseur"] | None = None
    consumed_orders: Literal["gris", "masquer", "normal"] | None = None
    # références : liste simple, ou groupes repliables marque > matière > modèle > couleur
    references_view: Literal["liste", "groupes"] | None = None
    # sauvegarde automatique : où (module, dossier partagé, les deux, désactivée), sauvegardes mensuelles gardées
    auto_backup_target: Literal["module", "share", "both", "off"] | None = None
    auto_backup_monthly: Literal["all", "12"] | None = None
    # accueil, places d'AMS : températures et réglages (K, débit…), températures seulement, ou rien
    home_print_info: Literal["tout", "temperatures", "rien"] | None = None
    # alertes « À racheter » annoncées dans Home Assistant : voir services/notify ; langue du message
    notify_target: str | None = Field(default=None, pattern=TARGET_PATTERN)
    notify_lang: Literal["fr", "en"] | None = None
    # impression finie : proposer les grammes, ou les retirer quand tout est sûr ; messages : aucun, bobine insuffisante, tout
    print_mode: Literal["proposer", "auto"] | None = None
    print_notify: Literal["off", "manque", "tout"] | None = None
    # devise affichée (les montants ne sont pas convertis : seul le symbole change)
    currency: Literal["CHF", "EUR", "USD", "GBP", "CAD", "AUD"] | None = None

    @field_validator("stock_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("le nom ne peut pas être vide")
        return v


ORDER_DISPLAY_DEFAULTS = {"orders_grouping": "annee-fournisseur-mois", "consumed_orders": "gris"}
AUTO_BACKUP_DEFAULTS = {"auto_backup_target": "module", "auto_backup_monthly": "12"}
HOME_DEFAULTS = {"home_print_info": "tout", "currency": "CHF"}
REFERENCES_DEFAULTS = {"references_view": "liste"}
NOTIFY_DEFAULTS = {"notify_target": "off", "notify_lang": "fr"}
PRINT_DEFAULTS = {"print_mode": "proposer", "print_notify": "manque"}
CHOICE_DEFAULTS = {**ORDER_DISPLAY_DEFAULTS, **AUTO_BACKUP_DEFAULTS, **HOME_DEFAULTS, **REFERENCES_DEFAULTS, **NOTIFY_DEFAULTS,
                   **PRINT_DEFAULTS}


def timezone_name() -> str:
    """Fuseau horaire du module : celui de Home Assistant (variable TZ donnée par le Supervisor au démarrage)."""
    return os.environ.get("TZ") or time.strftime("%Z") or "UTC"


def read_settings(conn: sqlite3.Connection) -> dict:
    kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    return {**installation_settings(conn), "timezone": timezone_name(),
            **{k: kv.get(k, default) for k, default in CHOICE_DEFAULTS.items()}}


def _set(conn, key: str, value: str) -> None:
    conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)"
                 " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


@router.get("")
def get_settings(request: Request, conn: DB):
    # beta : Paramètres propose de copier les données du module normal
    return {**read_settings(conn), "beta": is_beta(request.app.state.slug)}


@router.put("")
def put_settings(body: AppSettings, conn: DB):
    if body.external_slots is not None:
        # les autres imprimantes se règlent dans routers/printers
        if body.external_slots != installation_settings(conn)["external_slots"]:
            set_external_count(conn, conn.execute("SELECT MIN(id) FROM printers").fetchone()[0], body.external_slots)
    if body.stock_name is not None:
        check_storage_name(conn, body.stock_name, own_id=0)
        _set(conn, "stock_name", body.stock_name)
    for key in CHOICE_DEFAULTS:
        if getattr(body, key) is not None:
            _set(conn, key, getattr(body, key))
    return read_settings(conn)
