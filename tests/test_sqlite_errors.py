"""Erreurs SQLite traduites : base occupée -> 409 « Réessayez dans un instant »."""
import sqlite3

from fastapi.testclient import TestClient

from app.main import create_app


def test_busy_and_integrity_errors(tmp_path):
    app = create_app(tmp_path)

    @app.get("/api/_locked")
    def locked():
        raise sqlite3.OperationalError("database is locked")

    @app.get("/api/_integrity")
    def integrity():
        raise sqlite3.IntegrityError("UNIQUE constraint failed: spools.location")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/_locked")
        assert r.status_code == 409 and "Réessayez dans un instant" in r.json()["detail"]
        r = c.get("/api/_integrity")
        assert r.status_code == 409 and "Réessayez" in r.json()["detail"]
