"""« À racheter » annoncé dans Home Assistant : une fois par déclenchement (bêta)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from conftest import ADDON_DIR, make_filament

if not (ADDON_DIR / "app" / "services" / "notify.py").is_file():
    pytest.skip("module sans notifications", allow_module_level=True)

from app.services.notify import notify_alerts  # noqa: E402

SERVICES = [
    {"domain": "light", "services": {"turn_on": {}}},
    {"domain": "notify", "services": {"mobile_app_pixel": {"name": "Send a notification via mobile_app_pixel"},
                                      "persistent_notification": {}, "send_message": {}, "notify": {}}}]
STATES = [{"entity_id": "notify.tablette", "attributes": {"friendly_name": "Tablette"}},
          {"entity_id": "light.salon", "attributes": {}}]


@pytest.fixture
def ha(monkeypatch):
    """Faux Home Assistant : garde ce qu'il reçoit ; `ha.status` = réponse aux envois."""
    class Handler(BaseHTTPRequestHandler):
        def _reply(self, status, data):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._reply(200, SERVICES if self.path == "/services" else STATES)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.server.status == 200:
                self.server.sent.append((self.path, body, self.headers["Authorization"]))
            self._reply(self.server.status, [])

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.sent, server.status = [], 200
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("SUPERVISOR_TOKEN", "jeton")
    yield server
    server.shutdown()


@pytest.fixture
def alert(client):
    f = make_filament(client)
    r = client.post("/api/stock-alerts", json={"filament_id": f["id"], "unit": "neuves", "threshold": 1})
    assert r.status_code == 200, r.text
    return f


def _target(client, target, lang="fr"):
    r = client.put("/api/settings", json={"notify_target": target, "notify_lang": lang})
    assert r.status_code == 200, r.text


def test_off_by_default(client, ha, alert):
    assert client.get("/api/settings").json()["notify_target"] == "off"
    assert notify_alerts(client.data_dir) == 0
    assert ha.sent == []


def test_once_per_trigger_then_again_after_restock(client, ha, alert):
    _target(client, "notify.mobile_app_pixel")
    assert notify_alerts(client.data_dir) == 1
    assert notify_alerts(client.data_dir) == 0
    (path, body, auth), = ha.sent
    assert path == "/services/notify/mobile_app_pixel"
    assert auth == "Bearer jeton"
    assert body["title"] == "Filament à racheter"
    assert alert["label"] in body["message"] and "aucune bobine neuve" in body["message"]
    s = client.post("/api/spools", json={"filament_id": alert["id"], "purchase_date": "2026-12-01"}).json()
    assert notify_alerts(client.data_dir) == 0  # stock revenu : l'alerte est réarmée
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 100})
    assert notify_alerts(client.data_dir) == 1
    assert len(ha.sent) == 2


def test_home_assistant_down_is_retried(client, ha, alert):
    _target(client, "persistent")
    ha.status = 500
    assert notify_alerts(client.data_dir) == 0
    ha.status = 200
    assert notify_alerts(client.data_dir) == 1
    assert ha.sent[0][0] == "/services/persistent_notification/create"


def test_entity_target_and_english(client, ha, alert):
    _target(client, "entity:notify.tablette", "en")
    assert notify_alerts(client.data_dir) == 1
    path, body, _ = ha.sent[0]
    assert path == "/services/notify/send_message"
    assert body["entity_id"] == "notify.tablette"
    assert body["title"] == "Filament to buy again"
    assert "no new spool" in body["message"]


def test_targets_offered(client, ha):
    r = client.get("/api/notifications/targets").json()
    assert r["available"] is True
    assert [t["value"] for t in r["targets"]] == ["notify.mobile_app_pixel", "notify.notify", "entity:notify.tablette"]
    assert r["targets"][0]["label"] == "mobile_app_pixel"
    assert r["targets"][2]["label"] == "Tablette"


def test_targets_without_home_assistant(client, monkeypatch):
    monkeypatch.delenv("SUPERVISOR_TOKEN", raising=False)
    assert client.get("/api/notifications/targets").json() == {"available": False, "targets": []}
    r = client.post("/api/notifications/test", json={"target": "persistent"})
    assert r.status_code == 400
    assert "Home Assistant" in r.json()["detail"]


def test_trial_message(client, ha):
    assert client.post("/api/notifications/test", json={"target": "notify.mobile_app_pixel"}).status_code == 200
    assert ha.sent[0][0] == "/services/notify/mobile_app_pixel"
    assert client.post("/api/notifications/test", json={"target": "light/turn_on"}).status_code == 400
    assert client.put("/api/settings", json={"notify_target": "../light"}).status_code == 400


def test_choice_kept_when_restoring_an_older_backup(client, ha, tmp_path):
    archive = client.get("/api/backup").content  # d'avant ce réglage
    _target(client, "notify.mobile_app_pixel")
    r = client.post("/api/backup", files={"file": ("s.zip", archive, "application/zip")})
    assert r.status_code == 200, r.text
    assert client.get("/api/settings").json()["notify_target"] == "notify.mobile_app_pixel"


def _material_alert(client, name):
    mat = next(m["id"] for m in client.get("/api/materials").json() if m["name"] == name)
    return client.post("/api/stock-alerts", json={"material_id": mat, "unit": "neuves", "threshold": 1}).json()


def test_new_alert_reusing_a_deleted_number_is_announced(client, ha):
    _target(client, "notify.mobile_app_pixel")
    first = _material_alert(client, "PLA")
    assert notify_alerts(client.data_dir) == 1
    client.delete(f"/api/stock-alerts/{first['id']}")
    assert _material_alert(client, "PETG")["id"] == first["id"]
    assert notify_alerts(client.data_dir) == 1
    assert "PETG" in ha.sent[1][1]["message"]


def test_edited_alert_is_announced_again(client, ha, alert):
    _target(client, "notify.mobile_app_pixel")
    assert notify_alerts(client.data_dir) == 1
    a = client.get("/api/stock-alerts").json()[0]
    client.put(f"/api/stock-alerts/{a['id']}", json={"filament_id": alert["id"], "unit": "g", "threshold": 500})
    assert notify_alerts(client.data_dir) == 1


def test_bell_keeps_the_earlier_alerts_and_the_trial_erases_nothing(client, ha):
    _target(client, "persistent")
    _material_alert(client, "PLA")
    notify_alerts(client.data_dir)
    _material_alert(client, "PETG")
    notify_alerts(client.data_dir)
    client.post("/api/notifications/test", json={"target": "persistent"})
    _, second, trial = (body for _, body, _ in ha.sent)
    assert "PLA" in second["message"] and "PETG" in second["message"]
    assert trial["notification_id"] != second["notification_id"]


def test_forged_target_in_a_backup_is_ignored(client, ha, alert):
    from app.db import connect
    conn = connect(client.data_dir)
    conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('notify_target', 'notify.x/../../homeassistant/stop')")
    conn.commit()
    conn.close()
    assert notify_alerts(client.data_dir) == 0
    assert ha.sent == []
