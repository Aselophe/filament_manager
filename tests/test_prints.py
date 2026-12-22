"""Fin d'impression (bêta) : grammes proposés d'après Home Assistant, retirés seulement une fois validés."""
import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from conftest import ADDON_DIR, make_filament

if not (ADDON_DIR / "app" / "services" / "prints.py").is_file():
    pytest.skip("module sans suivi des impressions", allow_module_level=True)

from app.db import SCHEMA_VERSION, connect  # noqa: E402
from app.services.prints import watch_prints  # noqa: E402

PRINTER = "a" * 32
OTHER = "b" * 32
STATUSES = ["failed", "finish", "idle", "init", "offline", "pause", "prepare", "running", "slicing", "unknown"]


def sensors(status, progress=0, total=0, trays=None, name="Support casque", device=PRINTER, printer="P1S"):
    """Capteurs rendus par le modèle Home Assistant, avec des noms français comme dans une vraie installation."""
    def row(entity, state, **extra):
        return {"entity": f"sensor.{printer.lower()}_{entity}", "device": device, "printer": printer, "state": str(state),
                "unit": None, "icon": None, "options": [], "mapped": False, "numbers": [], **extra}
    return [
        row("etat_de_l_impression", status, options=STATUSES),
        row("type_d_impression", "cloud", options=["cloud", "idle", "local"]),
        row("ventilateur", 40, unit="%", icon="mdi:fan"),
        row("progression", progress, unit="%", icon="mdi:progress-clock"),
        row("poids", total, unit="g", numbers=[[k, v] for k, v in (trays or {}).items()]),
        row("nom_de_la_tache", name, mapped=True)]


@pytest.fixture
def ha(monkeypatch):
    """Faux Home Assistant : `ha.rows` = capteurs, `ha.status` = code de réponse."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.asked.append((self.path, body, self.headers["Authorization"]))
            data = json.dumps(self.server.rows).encode()
            self.send_response(self.server.status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.rows, server.status, server.asked = [], 200, []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("SUPERVISOR_TOKEN", "jeton")
    yield server
    server.shutdown()


@pytest.fixture
def follow(client, ha):
    """Suit l'imprimante ; `follow(rows)` = Home Assistant montre `rows`, puis le module regarde."""
    assert client.put("/api/settings", json={"print_watch": PRINTER}).status_code == 200

    def look(rows):
        ha.rows = rows
        return watch_prints(client.data_dir)
    return look


def spool(client, location="STOCK", color="Noir", **extra):
    f = make_filament(client, color_name=color)
    r = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01", "location": location, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def prints(client):
    r = client.get("/api/prints")
    assert r.status_code == 200, r.text
    return r.json()


def remaining(client, s):
    return client.get(f"/api/spools/{s['id']}").json()["remaining_g"]


TWO = {"AMS 1 Tray 2": 41.6, "AMS 1 Tray 4": 8.2}


def finished(follow, total=49.8, trays=None):
    follow(sensors("running", 60, total, trays))
    assert follow(sensors("finish", 100, total, trays)) == 1


# ---------- Suivi ----------

def test_off_by_default_asks_nothing(client, ha):
    assert client.get("/api/settings").json()["print_watch"] == "off"
    ha.rows = sensors("running", 10, 20, TWO)
    assert watch_prints(client.data_dir) == 0
    assert ha.asked == []


def test_finished_print_proposes_grams_per_spool_and_removes_nothing(client, follow):
    black, white = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    p, = prints(client)
    assert (p["name"], p["completed"], p["total_g"]) == ("Support casque", True, 50)
    assert [(l["spool_id"], l["grams"], l["place"]) for l in p["lines"]] == [
        (black["id"], 42, "AMS 1 · 2"), (white["id"], 8, "AMS 1 · 4")]
    assert p["lines"][0]["label"] == black["label"] and p["lines"][0]["remaining_g"] == 1000
    assert remaining(client, black) == 1000


def test_proposed_only_once(client, follow):
    finished(follow, trays=TWO)
    assert follow(sensors("finish", 100, 49.8, TWO)) == 0
    assert follow(sensors("idle", 0, 0)) == 0
    assert len(prints(client)) == 1


def test_already_finished_when_first_seen_is_not_proposed(client, follow):
    assert follow(sensors("finish", 100, 49.8, TWO)) == 0
    assert prints(client) == []


def test_failed_print_is_estimated_from_its_progress(client, follow):
    spool(client, "AMS1-2")
    follow(sensors("running", 25, 40, {"AMS 1 Tray 2": 40}))
    assert follow(sensors("failed", 0, 40, {"AMS 1 Tray 2": 40})) == 1
    p, = prints(client)
    assert (p["completed"], p["lines"][0]["grams"], p["total_g"]) == (False, 10, 10)


def test_stopped_before_any_filament_is_not_proposed(client, follow):
    follow(sensors("running", 0, 40, {"AMS 1 Tray 2": 40}))
    assert follow(sensors("failed", 0, 40, {"AMS 1 Tray 2": 40})) == 0


def test_offline_in_the_middle_keeps_the_print(client, follow, ha):
    follow(sensors("running", 50, 49.8, TWO))
    assert follow(sensors("offline", 50, 49.8, TWO)) == 0
    assert follow(sensors("unavailable", "unavailable", "unavailable", name="unavailable")) == 0
    ha.status = 500
    assert watch_prints(client.data_dir) == 0
    ha.status = 200
    assert follow([]) == 0
    assert follow(sensors("pause", 70, 49.8, TWO)) == 0
    assert follow(sensors("finish", 100, 49.8, TWO)) == 1


def test_figures_cleared_at_the_end_come_from_the_print_seen_running(client, follow):
    black = spool(client, "AMS1-2")
    follow(sensors("running", 99, 30, {"AMS 1 Tray 2": 30}))
    assert follow(sensors("idle", 0, 0, name="")) == 1
    p, = prints(client)
    assert (p["name"], p["completed"], p["lines"][0]["spool_id"], p["lines"][0]["grams"]) == (
        "Support casque", True, black["id"], 30)


def test_next_print_already_done_uses_its_own_figures(client, follow):
    follow(sensors("running", 50, 30, {"AMS 1 Tray 2": 30}, name="A"))
    follow(sensors("finish", 100, 12, {"AMS 1 Tray 1": 12}, name="B"))
    p, = prints(client)
    assert (p["name"], p["lines"][0]["place"], p["lines"][0]["grams"]) == ("B", "AMS 1 · 1", 12)


def test_without_split_each_loaded_spool_is_listed_without_grams(client, follow):
    a, b = spool(client, "AMS1-1"), spool(client, "EXT", "Blanc")
    spool(client, "STOCK", "Rouge")
    finished(follow, total=50)
    p, = prints(client)
    assert p["total_g"] == 50
    assert [(l["spool_id"], l["grams"]) for l in p["lines"]] == [(a["id"], None), (b["id"], None)]


def test_without_split_a_single_loaded_spool_gets_everything(client, follow):
    a = spool(client, "EXT")
    finished(follow, total=50)
    assert [(l["spool_id"], l["grams"]) for l in prints(client)[0]["lines"]] == [(a["id"], 50)]


def test_no_weight_at_all_is_still_proposed_to_fill_in(client, follow):
    a = spool(client, "AMS1-1")
    finished(follow, total=0)
    p, = prints(client)
    assert (p["total_g"], p["lines"][0]["spool_id"], p["lines"][0]["grams"]) == (None, a["id"], None)


def test_empty_or_unknown_place_leaves_the_spool_to_choose(client, follow):
    finished(follow, total=30, trays={"AMS 1 Tray 3": 10, "AMS 9 Tray 1": 20})
    assert [(l["place"], l["spool_id"], l["grams"]) for l in prints(client)[0]["lines"]] == [
        ("AMS 1 · 3", None, 10), ("AMS 9 Tray 1", None, 20)]


def test_single_slot_and_external_places(client, follow):
    n = client.post("/api/ams-units", json={"name": "HT", "slots": 1}).json()["number"]
    ht, ext = spool(client, f"AMS{n}-1"), spool(client, "EXT", "Blanc")
    finished(follow, total=30, trays={"AMS HT 1": 10, "External Spool": 20})
    assert [l["spool_id"] for l in prints(client)[0]["lines"]] == [ht["id"], ext["id"]]


def test_only_the_chosen_printer_counts(client, follow):
    other = lambda status: sensors(status, 100, 99, {"AMS 1 Tray 1": 99}, "Autre", OTHER, "X1C")
    follow(sensors("running", 50, 49.8, TWO) + other("running"))
    assert follow(sensors("running", 60, 49.8, TWO) + other("finish")) == 0
    assert follow(other("idle") + sensors("finish", 100, 49.8, TWO)) == 1
    assert prints(client)[0]["name"] == "Support casque"


def test_changing_printer_forgets_the_print_in_progress(client, follow):
    follow(sensors("running", 50, 49.8, TWO))
    client.put("/api/settings", json={"print_watch": OTHER})
    assert follow(sensors("finish", 100, 49.8, TWO, device=OTHER)) == 0


def test_unreadable_answer_or_state_file_never_breaks(client, follow, ha):
    (client.data_dir / "print_watch.json").write_text("{pas du json")
    ha.rows = {"pas": "une liste"}
    assert watch_prints(client.data_dir) == 0
    ha.rows = [{"entity": 3}, "x", None]
    assert watch_prints(client.data_dir) == 0
    assert follow(sensors("running", "unknown", "nan", {"AMS 1 Tray 2": -5})) == 0
    assert follow(sensors("finish", 100, 10, {"AMS 1 Tray 2": 10})) == 1


# ---------- Valider, ignorer ----------

def test_apply_removes_the_corrected_grams_once(client, follow):
    black, white = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    url = f"/api/prints/{prints(client)[0]['id']}/apply"
    body = {"lines": [{"spool_id": black["id"], "grams": 45}, {"spool_id": white["id"], "grams": 0}]}
    assert client.post(url, json=body).status_code == 200
    assert (remaining(client, black), remaining(client, white)) == (955, 1000)
    assert client.get(f"/api/spools/{white['id']}/events").json() == []
    assert prints(client) == []
    assert client.post(url, json=body).status_code == 404
    assert remaining(client, black) == 955


def test_a_page_left_open_cannot_apply_a_newer_print(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    old = prints(client)[0]["id"]
    client.delete(f"/api/prints/{old}")
    finished(follow, trays=TWO)
    r = client.post(f"/api/prints/{old}/apply", json={"lines": [{"spool_id": a["id"], "grams": 5}]})
    assert r.status_code == 404
    assert len(prints(client)) == 1


def test_apply_is_all_or_nothing(client, follow):
    black, sold = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    client.post(f"/api/spools/{sold['id']}/exit", json={"type": "donnee"})
    r = client.post(f"/api/prints/{prints(client)[0]['id']}/apply", json={"lines": [
        {"spool_id": black["id"], "grams": 42}, {"spool_id": sold["id"], "grams": 8}]})
    assert r.status_code == 409
    assert remaining(client, black) == 1000
    assert len(prints(client)) == 1


def test_apply_more_than_left_finishes_the_spool(client, follow):
    a = spool(client, "AMS1-2", initial_net_g=30)
    finished(follow, trays=TWO)
    client.post(f"/api/prints/{prints(client)[0]['id']}/apply", json={"lines": [{"spool_id": a["id"], "grams": 42}]})
    s = client.get(f"/api/spools/{a['id']}").json()
    assert (s["remaining_g"], s["status"], s["location"]) == (0, "terminee", "STOCK")


def test_apply_refuses_nothing_to_remove_and_adds_up_the_same_spool(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    url = f"/api/prints/{prints(client)[0]['id']}/apply"
    assert client.post(url, json={"lines": []}).status_code == 400
    assert client.post(url, json={"lines": [{"spool_id": a["id"], "grams": 0}]}).status_code == 400
    assert client.post(url, json={"lines": [{"spool_id": a["id"], "grams": -5}]}).status_code == 400
    line = {"spool_id": a["id"], "grams": 10}
    assert client.post(url, json={"lines": [line, line]}).status_code == 200
    assert remaining(client, a) == 980


def test_ignore_removes_only_the_proposal(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    assert client.delete(f"/api/prints/{pid}").status_code == 200
    assert client.delete(f"/api/prints/{pid}").status_code == 404
    assert prints(client) == [] and remaining(client, a) == 1000


def test_spool_swapped_or_deleted_after_the_print(client, follow):
    used = spool(client, "AMS1-2")
    gone = spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    spool(client, "AMS1-2", "Rouge")  # l'ancienne repasse au stock
    client.delete(f"/api/spools/{gone['id']}")
    lines = prints(client)[0]["lines"]
    assert lines[0]["spool_id"] == used["id"]
    assert (lines[1]["spool_id"], lines[1]["grams"]) == (None, 8)


def test_figures_lost_during_the_print_are_kept(client, follow):
    """Home Assistant redémarré en pleine impression : l'intégration repart sans poids, parfois sans nom."""
    a = spool(client, "AMS1-2")
    spool(client, "AMS1-4", "Blanc")
    follow(sensors("running", 30, 40, {"AMS 1 Tray 2": 40}))
    follow(sensors("running", "unknown", 0, name="unknown"))
    follow(sensors("running", 60, 40))
    assert follow(sensors("finish", 100, 0)) == 1
    p, = prints(client)
    assert (p["name"], p["total_g"]) == ("Support casque", 40)
    assert [(l["spool_id"], l["grams"]) for l in p["lines"]] == [(a["id"], 40)]


def test_name_known_only_later_is_the_same_print(client, follow):
    follow(sensors("running", 5, 40, {"AMS 1 Tray 2": 40}, name="unknown"))
    follow(sensors("running", 50, 0))
    assert follow(sensors("failed", 0, 0)) == 1
    p, = prints(client)
    assert (p["name"], p["total_g"]) == ("Support casque", 20)


def test_place_seen_while_printing_wins_over_the_end(client, follow):
    ext = spool(client, "EXT")
    spool(client, "AMS1-1", "Blanc")
    follow(sensors("running", 60, 40, {"External Spool": 40}))
    follow(sensors("finish", 100, 40, {"AMS 1 Tray 1": 40}))
    assert [l["spool_id"] for l in prints(client)[0]["lines"]] == [ext["id"]]


def test_failed_print_renamed_at_the_end_is_still_proposed(client, follow):
    follow(sensors("running", 50, 40, {"AMS 1 Tray 2": 40}, name="plate_1"))
    assert follow(sensors("failed", 0, 40, {"AMS 1 Tray 2": 40})) == 1
    assert prints(client)[0]["lines"][0]["grams"] == 20


def test_coming_back_to_a_printer_forgets_its_old_print(client, follow):
    follow(sensors("running", 50, 49.8, TWO))
    client.put("/api/settings", json={"print_watch": OTHER})
    follow(sensors("idle", device=OTHER))
    client.put("/api/settings", json={"print_watch": PRINTER})
    assert follow(sensors("finish", 100, 49.8, TWO)) == 0


def test_spool_weighed_after_the_print_is_flagged(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    assert prints(client)[0]["lines"][0]["changed"] is False
    client.post(f"/api/spools/{a['id']}/remaining", json={"mode": "net", "value": 958})
    assert prints(client)[0]["lines"][0]["changed"] is True


def test_validating_another_print_is_not_flagged(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    finished(follow, trays=TWO)
    first = prints(client)[1]["id"]
    client.post(f"/api/prints/{first}/apply", json={"lines": [{"spool_id": a["id"], "grams": 42}]})
    p, = prints(client)
    assert (p["lines"][0]["remaining_g"], p["lines"][0]["changed"]) == (958, False)


def test_apply_counts_even_after_a_reading_dated_later(client, follow):
    a = spool(client, "AMS1-2")
    client.post(f"/api/spools/{a['id']}/remaining", json={"mode": "net", "value": 900, "at": "2099-01-01"})
    finished(follow, trays=TWO)
    client.post(f"/api/prints/{prints(client)[0]['id']}/apply", json={"lines": [{"spool_id": a["id"], "grams": 42}]})
    assert remaining(client, a) == 858


# ---------- Réglage, base, sauvegarde ----------

def test_printers_offered(client, ha, monkeypatch):
    ha.rows = sensors("idle") + sensors("idle", device=OTHER, printer="X1C")
    assert client.get("/api/prints/printers").json() == {"available": True, "printers": [
        {"id": PRINTER, "name": "P1S"}, {"id": OTHER, "name": "X1C"}]}
    path, body, auth = ha.asked[0]
    assert path == "/template" and "bambu_lab" in body["template"] and auth == "Bearer jeton"
    ha.rows = []  # ha-bambulab absent
    assert client.get("/api/prints/printers").json() == {"available": True, "printers": []}
    ha.status = 500
    assert client.get("/api/prints/printers").json() == {"available": False, "printers": []}
    monkeypatch.delenv("SUPERVISOR_TOKEN")
    assert client.get("/api/prints/printers").json() == {"available": False, "printers": []}


def test_setting_is_checked(client):
    assert client.put("/api/settings", json={"print_watch": "../x"}).status_code == 400


def test_migration_keeps_everything(client):
    s = spool(client, "AMS1-2")
    raw = sqlite3.connect(client.data_dir / "filaments.db")
    raw.executescript("DROP TABLE finished_print_lines; DROP TABLE finished_prints; PRAGMA user_version = 11;")
    raw.close()
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 12
    assert conn.execute("SELECT location FROM spools WHERE id = ?", (s["id"],)).fetchone()[0] == "AMS1-2"
    conn.close()
    assert prints(client) == []


def test_backup_with_a_pending_print_and_older_backup(client, follow, tmp_path):
    import io
    import zipfile
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    archive = client.get("/api/backup").content
    client.delete(f"/api/prints/{prints(client)[0]['id']}")
    assert client.post("/api/backup", files={"file": ("s.zip", archive, "application/zip")}).status_code == 200
    assert prints(client)[0]["lines"][0]["spool_id"] == a["id"]
    payload = json.loads(zipfile.ZipFile(io.BytesIO(archive)).read("backup.json"))
    for t in ("finished_prints", "finished_print_lines"):
        del payload["tables"][t]
    payload["tables"]["settings"] = [r for r in payload["tables"]["settings"] if r["key"] != "print_watch"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    r = client.post("/api/backup", files={"file": ("s.zip", buf.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text
    assert prints(client) == []
    assert client.get("/api/settings").json()["print_watch"] == PRINTER
