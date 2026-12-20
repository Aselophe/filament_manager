import sqlite3

from app.db import SCHEMA_FILE, connect


def test_migrates_v1_to_v2(tmp_path):
    raw = sqlite3.connect(tmp_path / "filaments.db")
    raw.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    raw.execute("ALTER TABLE filaments DROP COLUMN translucent")
    raw.execute("PRAGMA user_version = 1")
    raw.execute("INSERT INTO brands(name) VALUES ('Bambu Lab')")
    raw.execute("INSERT INTO filaments(brand_id, model, material_id, color_name, color_hex)"
                " VALUES (1, 'PLA Basic', 1, 'Rouge', '#D32F2F')")
    raw.commit()
    raw.close()

    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
    row = conn.execute("SELECT * FROM filaments").fetchone()
    assert row["color_name"] == "Rouge" and row["model"] == "PLA Basic"
    assert row["translucent"] == 0
    conn.close()
    # deuxième ouverture : rien à refaire
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM filaments").fetchone()[0] == 1
    conn.close()


def test_new_database_is_v2(tmp_path):
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
    cols = [r[1] for r in conn.execute("PRAGMA table_info(filaments)")]
    assert "translucent" in cols
    conn.close()
