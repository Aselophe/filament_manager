import sqlite3
from pathlib import Path

from app.db import SCHEMA_VERSION, connect

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _old_db(tmp_path, version: int) -> sqlite3.Connection:
    """Base créée avec le schéma réel de la version `version` (copié de l'historique git)."""
    raw = sqlite3.connect(tmp_path / "filaments.db")
    raw.executescript((FIXTURES / f"schema_v{version}.sql").read_text(encoding="utf-8"))
    raw.execute(f"PRAGMA user_version = {version}")
    return raw


def test_migrates_v1_to_v2(tmp_path):
    raw = _old_db(tmp_path, 1)
    raw.execute("INSERT INTO brands(name) VALUES ('Bambu Lab')")
    raw.execute("INSERT INTO filaments(brand_id, model, material_id, color_name, color_hex)"
                " VALUES (1, 'PLA Basic', 1, 'Rouge', '#D32F2F')")
    raw.commit()
    raw.close()

    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    row = conn.execute("SELECT * FROM filaments").fetchone()
    assert row["color_name"] == "Rouge" and row["model"] == "PLA Basic"
    assert row["translucent"] == 0
    conn.close()
    # deuxième ouverture : rien à refaire
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert conn.execute("SELECT COUNT(*) FROM filaments").fetchone()[0] == 1
    conn.close()


def test_new_database_is_v7(tmp_path):
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    cols = [r[1] for r in conn.execute("PRAGMA table_info(filaments)")]
    assert "translucent" in cols
    conn.close()


def test_migrates_v2_to_v3(tmp_path):
    raw = _old_db(tmp_path, 2)
    raw.execute("INSERT INTO brands(name) VALUES ('Bambu Lab')")
    raw.execute("INSERT INTO filaments(brand_id, model, material_id, color_name) VALUES (1, 'PLA', 1, 'Noir')")
    for loc in ("AMS2-3", "EXT", "STOCK", "STOCK"):
        raw.execute("INSERT INTO spools(filament_id, purchase_date, initial_net_g, location, created_at)"
                    " VALUES (1, '2026-01-01', 1000, ?, '2026-01-01T12:00:00')", (loc,))
    raw.commit()
    raw.close()

    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert [tuple(r) for r in conn.execute("SELECT number, name, slots FROM ams_units ORDER BY number")] == [
        (1, "AMS 1", 4), (2, "AMS 2", 4)]
    assert conn.execute("SELECT COUNT(*) FROM storage_locations").fetchone()[0] == 0
    kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    assert kv["external_slots"] == "1" and kv["stock_name"] == "Stock"
    assert [r[0] for r in conn.execute("SELECT location FROM spools ORDER BY id")] == ["AMS2-3", "EXT", "STOCK", "STOCK"]
    conn.close()


def test_migrates_v3_to_v4(tmp_path):
    raw = _old_db(tmp_path, 3)
    raw.execute("INSERT INTO brands(name) VALUES ('Bambu Lab')")
    raw.execute("INSERT INTO filaments(brand_id, model, material_id, color_name) VALUES (1, 'PLA', 1, 'Noir')")
    raw.execute("INSERT INTO spools(filament_id, purchase_date, initial_net_g, location, created_at)"
                " VALUES (1, '2026-01-01', 1000, 'AMS1-1', '2026-01-01T12:00:00')")
    raw.commit()
    raw.close()

    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert conn.execute("SELECT COUNT(*) FROM stock_alerts").fetchone()[0] == 0
    assert [r[0] for r in conn.execute("SELECT location FROM spools")] == ["AMS1-1"]
    assert conn.execute("SELECT COUNT(*) FROM ams_units").fetchone()[0] == 2
    conn.close()


def test_migrates_v4_to_v5(tmp_path):
    raw = _old_db(tmp_path, 4)
    raw.execute("INSERT INTO stock_alerts(material_id, unit, threshold) VALUES (1, 'neuves', 2)")
    raw.commit()
    raw.close()

    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    row = conn.execute("SELECT * FROM stock_alerts").fetchone()
    assert (row["material_id"], row["color_name"], row["unit"], row["threshold"]) == (1, None, "neuves", 2)
    conn.close()


def test_migrates_v6_to_v7_indexes(tmp_path):
    raw = _old_db(tmp_path, 6)
    raw.close()
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {"remaining_events_by_spool", "photos_by_spool", "spools_by_order"} <= names
    conn.close()
