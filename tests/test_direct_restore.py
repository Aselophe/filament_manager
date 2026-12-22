"""Restauration en un bouton : sauvegarde automatique, copie de sécurité, données du module normal (bêta)."""
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.auto_backup import run_auto_backup
from conftest import ADDON_DIR, beta_only

if not (ADDON_DIR / "app" / "services" / "normal_module.py").is_file():
    pytest.skip("module sans restauration directe", allow_module_level=True)

from app.services import normal_module  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("NORMAL_URL", "http://127.0.0.1:9")  # personne n'écoute : module normal arrêté
    data, share = tmp_path / "data", tmp_path / "share"
    share.mkdir()
    with TestClient(create_app(data, share_dir=share / "filament_manager_beta")) as c:
        c.app.state.slug = "filament_manager_beta"  # la copie du module normal n'existe que dans la bêta
        yield c, data, share


def _brands(client):
    return {b["name"] for b in client.get("/api/brands").json()}


def _add(client, name):
    assert client.post("/api/brands", json={"name": name}).status_code == 200


def test_restore_auto_backup(env):
    client, data, share = env
    _add(client, "Avant")
    run_auto_backup(data, None, date(2026, 12, 21))
    _add(client, "Après")
    r = client.post("/api/backup/auto/module/auto-2026-12-21.zip/restore")
    assert r.status_code == 200, r.text
    assert "Avant" in _brands(client) and "Après" not in _brands(client)
    # les données remplacées restent récupérables, en un bouton aussi
    copy = client.get("/api/backup/safety-copies").json()[0]["name"]
    assert r.json()["safety_copy"] == f"backups/{copy}"
    assert client.post(f"/api/backup/safety-copies/{copy}/restore").status_code == 200
    assert "Après" in _brands(client)


def test_restore_unknown_or_forbidden_name(env):
    client, data, _ = env
    assert client.post("/api/backup/auto/module/auto-2020-01-01.zip/restore").status_code == 404
    assert client.post("/api/backup/auto/ailleurs/auto-2020-01-01.zip/restore").status_code == 404
    assert client.post("/api/backup/safety-copies/filaments.db/restore").status_code == 404


def test_restore_damaged_backup_changes_nothing(env):
    client, data, _ = env
    _add(client, "Gardée")
    folder = data / "backups" / "auto"
    folder.mkdir(parents=True)
    (folder / "auto-2026-12-20.zip").write_bytes(b"abc")
    assert client.post("/api/backup/auto/module/auto-2026-12-20.zip/restore").status_code == 400
    assert "Gardée" in _brands(client)


def test_restore_oldest_safety_copy_while_a_new_one_replaces_it(env):
    client, data, _ = env
    _add(client, "Première")
    run_auto_backup(data, None, date(2026, 12, 21))
    for _ in range(5):
        assert client.post("/api/backup/auto/module/auto-2026-12-21.zip/restore").status_code == 200
        _add(client, "Ajoutée")
    copies = client.get("/api/backup/safety-copies").json()
    assert len(copies) == 5
    assert client.post(f"/api/backup/safety-copies/{copies[-1]['name']}/restore").status_code == 200
    assert "Première" in _brands(client)


def _archive(tmp_path, brand):
    """Archive et marque d'un « module normal » séparé."""
    with TestClient(create_app(tmp_path / "normal")) as other:
        _add(other, brand)
        return other.get("/api/backup").content


@pytest.fixture
def normal_server(tmp_path, monkeypatch):
    archive = _archive(tmp_path, "Du normal")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b'{"ok": true, "version": "0.5.3"}' if self.path == "/api/health" else archive
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_copy_from_running_normal_module(env, normal_server, monkeypatch):
    client, _, _ = env
    monkeypatch.setenv("NORMAL_URL", normal_server)
    _add(client, "De la bêta")
    client.put("/api/settings", json={"auto_backup_target": "both", "references_view": "groupes"})
    assert client.get("/api/backup/normal").json() == {"source": "module", "version": "0.5.3", "date": None}
    r = client.post("/api/backup/normal")
    assert r.status_code == 200, r.text
    assert "Du normal" in _brands(client) and "De la bêta" not in _brands(client)
    # réglages propres à cette installation de la bêta : gardés
    assert client.get("/api/settings").json()["auto_backup_target"] == "both"
    assert client.get("/api/settings").json()["references_view"] == "groupes"


def test_copy_from_shared_folder_when_normal_module_is_stopped(env, tmp_path):
    client, _, share = env
    (share / "filament_manager").mkdir()
    (share / "filament_manager" / "auto-2026-12-20.zip").write_bytes(b"ancienne")
    (share / "filament_manager" / "auto-2026-12-21.zip").write_bytes(_archive(tmp_path, "Du partage"))
    assert client.get("/api/backup/normal").json() == {"source": "share", "version": None, "date": "2026-12-21"}
    assert client.post("/api/backup/normal").status_code == 200
    assert "Du partage" in _brands(client)


def test_copy_impossible_says_so(env):
    client, _, _ = env
    assert client.get("/api/backup/normal").json() == {"source": None, "version": None, "date": None}
    r = client.post("/api/backup/normal")
    assert r.status_code == 404
    assert "module normal" in r.json()["detail"]


@beta_only
def test_copy_from_normal_module_keeps_beta_choices_never_set(env, tmp_path):
    """Réglages propres à la bêta, jamais choisis : ils restent par défaut, sans prendre ceux du module normal
    (sinon les deux modules envoient chacun la même alerte au même téléphone)."""
    client, data, share = env
    before = client.get("/api/settings").json()
    with TestClient(create_app(tmp_path / "normal")) as normal:
        choices = {"notify_target": "notify.mobile_app_tel", "notify_lang": "en", "auto_backup_target": "both",
                   "auto_backup_monthly": "all", "references_view": "groupes", "currency": "EUR"}
        assert normal.put("/api/settings", json=choices).status_code == 200
        archive = normal.get("/api/backup").content
    (share / "filament_manager").mkdir()
    (share / "filament_manager" / "auto-2026-12-21.zip").write_bytes(archive)
    assert client.post("/api/backup/normal").status_code == 200
    after = client.get("/api/settings").json()
    for key in ("notify_target", "notify_lang", "auto_backup_target", "auto_backup_monthly", "references_view"):
        assert after[key] == before[key], key
    assert after["currency"] == "EUR"  # le reste vient bien du module normal


def test_normal_module_never_copies_itself(env):
    client, _, _ = env
    client.app.state.slug = "filament_manager"
    assert client.get("/api/backup/normal").json() is None
    assert client.post("/api/backup/normal").status_code == 404


def test_address_on_home_assistant_network(monkeypatch):
    monkeypatch.delenv("NORMAL_URL", raising=False)
    assert normal_module.address("a1b2c3d4-filament-manager-beta") == "http://a1b2c3d4-filament-manager:8099"
    assert normal_module.address("mon-pc") is None


def test_refused_archives_leave_the_safety_copies_alone(env):
    import json
    import zipfile
    client, data, _ = env
    run_auto_backup(data, None, date(2026, 12, 21))
    client.post("/api/backup/auto/module/auto-2026-12-21.zip/restore")
    good = client.get("/api/backup/safety-copies").json()
    # archive d'une version plus récente : colonne inconnue, refusée seulement au moment de l'écriture
    with zipfile.ZipFile(data / "backups" / "auto" / "auto-2026-12-21.zip") as zf:
        payload = json.loads(zf.read("backup.json"))
    payload["tables"]["materials"][0]["colonne_future"] = 1
    with zipfile.ZipFile(data / "backups" / "auto" / "auto-2026-12-22.zip", "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    for _ in range(6):
        assert client.post("/api/backup/auto/module/auto-2026-12-22.zip/restore").status_code == 400
    assert client.get("/api/backup/safety-copies").json() == good


def test_two_restores_never_overlap(env, monkeypatch):
    import time
    from app.routers import backup
    client, data, _ = env
    run_auto_backup(data, None, date(2026, 12, 21))
    archive = data / "backups" / "auto" / "auto-2026-12-21.zip"
    running, seen = [], []
    swap = backup._swap_photos

    def slow_swap(*args):
        running.append(1)
        seen.append(len(running))
        time.sleep(0.2)
        swap(*args)
        running.pop()

    monkeypatch.setattr(backup, "_swap_photos", slow_swap)
    threads = [threading.Thread(target=backup.restore_archive, args=(data, archive)) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert seen == [1, 1, 1]
