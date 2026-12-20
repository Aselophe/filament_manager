"""Connexion SQLite, schéma et valeurs initiales."""
import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
SCHEMA_VERSION = 2


def connect(data_dir: Path) -> sqlite3.Connection:
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    # Une connexion par requête, utilisée par un seul fil à la fois, mais FastAPI peut ouvrir
    # la dépendance et exécuter la route dans deux fils différents du pool.
    conn = sqlite3.connect(data_dir / "filaments.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        # executescript valide toute transaction en cours ; le schéma et la
        # version sont appliqués ensemble pour rester atomiques.
        conn.executescript(
            "BEGIN;\n" + SCHEMA_FILE.read_text(encoding="utf-8")
            + f"\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
        )
    elif version == 1:
        # 1 -> 2 : drapeau « translucide » sur les références ; aucune ligne modifiée.
        conn.executescript(
            "BEGIN;\n"
            "ALTER TABLE filaments ADD COLUMN translucent INTEGER NOT NULL DEFAULT 0"
            " CHECK (translucent IN (0,1));\n"
            "PRAGMA user_version = 2;\nCOMMIT;"
        )
    return conn


def get_db(request: Request):
    """Dépendance FastAPI : une connexion par requête.

    À utiliser via l'alias `DB` (portée « function ») : la transaction est validée
    avant l'envoi de la réponse, et un échec de validation produit une erreur."""
    conn = connect(request.app.state.data_dir)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Portée « function » : le code après `yield` (commit) s'exécute à la fin de la route,
# avant l'envoi de la réponse. Avec la portée par défaut (« request »), le commit aurait
# lieu après l'envoi : un client pourrait relire des données périmées, et un échec du
# commit après un 200 passerait inaperçu.
DB = Annotated[sqlite3.Connection, Depends(get_db, scope="function")]
