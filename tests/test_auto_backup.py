"""Sauvegarde automatique : une par jour, 31 jours, puis une par mois ; module, dossier partagé ou les deux."""
import zipfile
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.auto_backup import keep_dates, run_auto_backup


def test_keep_dates_daily_then_monthly():
    today = date(2026, 12, 21)
    days = [today - timedelta(days=i) for i in range(120)]
    kept = keep_dates(days, today, "all")
    # les 31 derniers jours : tous
    assert all(today - timedelta(days=i) in kept for i in range(31))
    # au-delà : la plus récente de chaque mois (fin novembre est dans les 31 jours)
    old = sorted(d for d in kept if (today - d).days >= 31)
    assert old == [date(2026, 8, 31), date(2026, 9, 30), date(2026, 10, 31)]


def test_keep_dates_month_partly_recent_keeps_its_last_old_day_only_if_needed():
    today = date(2026, 12, 21)
    # novembre : le 15 (ancien de 36 jours) et le 25 (récent) -> le 25 suffit pour novembre
    kept = keep_dates([date(2026, 11, 15), date(2026, 11, 25)], today, "all")
    assert kept == {date(2026, 11, 25)}


def test_keep_dates_twelve_months():
    today = date(2026, 12, 21)
    ends = [date(2024, m, 28) for m in range(1, 13)] + [date(2025, m, 28) for m in range(1, 13)]
    assert min(keep_dates(ends, today, "all")) == date(2024, 1, 28)
    kept = keep_dates(ends, today, "12")
    assert min(kept) == date(2025, 1, 28)  # 12 derniers mois : janvier 2025 à décembre 2025 compris
    assert len(kept) == 12


@pytest.fixture
def env(tmp_path):
    data, share = tmp_path / "data", tmp_path / "share"
    share.mkdir()
    with TestClient(create_app(data, share_dir=share / "filament_manager")) as c:
        yield c, data, share / "filament_manager"


def _set(client, **kv):
    r = client.put("/api/settings", json=kv)
    assert r.status_code == 200, r.text
    return r.json()


def test_settings_defaults(env):
    client, _, _ = env
    s = client.get("/api/settings").json()
    assert (s["auto_backup_target"], s["auto_backup_monthly"]) == ("module", "12")
    s = _set(client, auto_backup_target="both", auto_backup_monthly="12")
    assert (s["auto_backup_target"], s["auto_backup_monthly"]) == ("both", "12")
    assert client.put("/api/settings", json={"auto_backup_target": "ailleurs"}).status_code == 400


def test_daily_backup_in_module_once_per_day(env):
    client, data, share = env
    today = date(2026, 12, 21)
    run_auto_backup(data, share, today)
    path = data / "backups" / "auto" / "auto-2026-12-21.zip"
    assert path.is_file()
    with zipfile.ZipFile(path) as zf:
        assert "backup.json" in zf.namelist()
    mtime = path.stat().st_mtime_ns
    run_auto_backup(data, share, today)
    assert path.stat().st_mtime_ns == mtime  # pas réécrite le même jour
    assert not share.exists() or not any(share.iterdir())


def test_share_and_both_and_off(env):
    client, data, share = env
    _set(client, auto_backup_target="share")
    run_auto_backup(data, share, date(2026, 12, 21))
    assert (share / "auto-2026-12-21.zip").is_file()
    assert not (data / "backups" / "auto").exists()
    _set(client, auto_backup_target="both")
    run_auto_backup(data, share, date(2026, 12, 22))
    assert (share / "auto-2026-12-22.zip").is_file()
    assert (data / "backups" / "auto" / "auto-2026-12-22.zip").is_file()
    _set(client, auto_backup_target="off")
    run_auto_backup(data, share, date(2026, 12, 23))
    assert not (share / "auto-2026-12-23.zip").exists()


def test_prune_applies_retention(env):
    client, data, share = env
    folder = data / "backups" / "auto"
    folder.mkdir(parents=True)
    for d in (date(2026, 10, 5), date(2026, 10, 30), date(2026, 11, 2)):
        (folder / f"auto-{d.isoformat()}.zip").write_bytes(b"x")
    (folder / "notes.txt").write_text("à garder")
    run_auto_backup(data, share, date(2026, 12, 21))
    names = sorted(p.name for p in folder.iterdir())
    assert names == ["auto-2026-10-30.zip", "auto-2026-11-02.zip", "auto-2026-12-21.zip", "notes.txt"]


def test_share_unavailable_does_not_break(tmp_path):
    data = tmp_path / "data"
    with TestClient(create_app(data, share_dir=tmp_path / "absent" / "filament_manager")) as client:
        _set(client, auto_backup_target="both")
        result = run_auto_backup(data, tmp_path / "absent" / "filament_manager", date(2026, 12, 21))
        assert result["share"] == "inaccessible"
        assert (data / "backups" / "auto" / "auto-2026-12-21.zip").is_file()
        listing = client.get("/api/backup/auto").json()
        assert listing["share_available"] is False


def test_list_and_download(env):
    client, data, share = env
    _set(client, auto_backup_target="both")
    run_auto_backup(data, share, date(2026, 12, 21))
    listing = client.get("/api/backup/auto").json()
    assert listing["share_available"] is True
    assert listing["share_path"] == "/share/filament_manager"
    rows = {(b["place"], b["name"]) for b in listing["backups"]}
    assert rows == {("module", "auto-2026-12-21.zip"), ("share", "auto-2026-12-21.zip")}
    assert listing["backups"][0]["date"] == "2026-12-21" and listing["backups"][0]["size"] > 0
    assert listing["total_size"] == sum(b["size"] for b in listing["backups"])
    r = client.get("/api/backup/auto/share/auto-2026-12-21.zip")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert client.get("/api/backup/auto/module/..%2Fsecret.zip").status_code == 404
    assert client.get("/api/backup/auto/ailleurs/auto-2026-12-21.zip").status_code == 404


def test_restore_auto_backup(env):
    client, data, share = env
    client.post("/api/brands", json={"name": "Marque sauvegardée"})
    run_auto_backup(data, share, date(2026, 12, 21))
    archive = (data / "backups" / "auto" / "auto-2026-12-21.zip").read_bytes()
    r = client.post("/api/backup", files={"file": ("a.zip", archive, "application/zip")})
    assert r.status_code == 200, r.text
    assert any(b["name"] == "Marque sauvegardée" for b in client.get("/api/brands").json())


def test_failed_write_still_prunes_and_other_place_continues(env, monkeypatch):
    client, data, share = env
    _set(client, auto_backup_target="both")
    folder = data / "backups" / "auto"
    folder.mkdir(parents=True)
    old = folder / "auto-2026-01-05.zip"
    newer = folder / "auto-2026-01-20.zip"
    old.write_bytes(b"x")
    newer.write_bytes(b"x")
    import app.routers.backup as backup_router
    calls = []

    def failing(conn, data_dir, target):
        calls.append(target)
        if len(calls) == 1:
            raise RuntimeError("disque plein")
        return original(conn, data_dir, target)
    original = backup_router.write_archive
    monkeypatch.setattr(backup_router, "write_archive", failing)
    result = run_auto_backup(data, share, date(2026, 12, 21))
    assert result == {"module": "erreur", "share": "ok"}
    assert not old.exists() and newer.exists()  # tri fait malgré l'échec : place libérée
    assert (share / "auto-2026-12-21.zip").is_file()


def test_auto_backups_excluded_from_home_assistant_backups():
    from pathlib import Path
    config = (Path(__file__).resolve().parent.parent / "filament_manager" / "config.yaml").read_text()
    assert "backup_exclude:\n  - backups/auto" in config
