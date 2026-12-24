"""Suivi des impressions : proposer, retirer, annuler, historique, alertes ; Home Assistant simulé."""
import io
import json
import sqlite3
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from PIL import Image

from conftest import make_filament

from app.db import SCHEMA_VERSION, connect
from app.services import ha_printers, notify, print_checks
from app.services.prints import watch_prints
from ha_sensors import OTHER, PRINTER, ams_humidity, creality, elegoo, klipper, media, prusalink, sensors

ALONE = SCHEMA_VERSION >= 18  # retire tout seul, sauf en cas de doute sur la bobine ou le poids ; corrige et annule après coup
alone = pytest.mark.skipif(not ALONE, reason="demande encore avant de retirer une impression arrêtée")
A2, A4 = "AMS 1 Tray 2", "AMS 1 Tray 4"
TWO = {A2: 41.6, A4: 8.2}


@pytest.fixture
def ha(monkeypatch):
    """Faux Home Assistant : `ha.rows` = capteurs, `ha.status` = code de réponse, `ha.sent` = messages envoyés,
    `ha.files` = images, par adresse."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.asked.append((self.path, body, self.headers["Authorization"]))
            if self.path.startswith("/services/") and self.server.status == 200:
                self.server.sent.append(body["message"])
            data = json.dumps(self.server.rows).encode()
            self.send_response(self.server.status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.server.asked.append((self.path, None, self.headers["Authorization"]))
            data = self.server.files.get(self.path)
            self.send_response(404 if data is None else 200)
            self.send_header("Content-Length", str(len(data or b"")))
            self.end_headers()
            self.wfile.write(data or b"")

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.rows, server.status, server.asked, server.sent, server.files = [], 200, [], [], {}
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("SUPERVISOR_TOKEN", "jeton")
    yield server
    server.shutdown()


def first_printer(client):
    return client.get("/api/printers").json()[0]["id"]


def watch(client, device=PRINTER, printer=None, sensors=None):
    r = client.put(f"/api/printers/{printer or first_printer(client)}/watch", json={"device": device, "sensors": sensors})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def follow(client, ha):
    """Suit l'imprimante ; `follow(rows)` = Home Assistant montre `rows`, puis le module regarde. Demande avant de retirer."""
    watch(client)
    settings(client, print_mode="proposer")

    def look(rows):
        ha.rows = rows
        return watch_prints(client.data_dir)
    return look


def spool(client, location="STOCK", color="Noir", filament=None, **extra):
    f = make_filament(client, color_name=color, **(filament or {}))
    r = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01", "location": location, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def get(client, path):
    r = client.get(path)
    assert r.status_code == 200, r.text
    return r.json()


def prints(client):
    return get(client, "/api/prints")["pending"]


def recent(client):
    return get(client, "/api/prints")["recent"]


def history(client):
    return get(client, "/api/prints/history")


def remaining(client, s):
    return get(client, f"/api/spools/{s['id']}")["remaining_g"]


def settings(client, **values):
    assert client.put("/api/settings", json=values).status_code == 200


def apply(client, print_id, *lines):
    return client.post(f"/api/prints/{print_id}/apply", json={"lines": [{"spool_id": s["id"], "grams": g} for s, g in lines]})


def finished(follow, total=49.8, trays=None, **more):
    follow(sensors("running", 60, total, trays, **more))
    assert follow(sensors("finish", 100, total, trays, **more)) == 1


# ---------- Suivi ----------

def test_off_by_default_asks_nothing(client, ha):
    ha.rows = sensors("running", 10, 20, TWO)
    assert watch_prints(client.data_dir) == 0
    assert ha.asked == [] and get(client, "/api/prints/live") == []


def test_finished_print_proposes_grams_per_spool_and_removes_nothing(client, follow):
    black, white = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    p, = prints(client)
    assert (p["name"], p["completed"], p["total_g"], p["printer"]) == ("Support casque", True, 50, "Mon imprimante")
    assert [(l["spool_id"], l["grams"], l["place"]) for l in p["lines"]] == [
        (black["id"], 42, "AMS 1 · 2"), (white["id"], 8, "AMS 1 · 4")]
    assert p["lines"][0]["label"] == black["label"] and p["lines"][0]["remaining_g"] == 1000
    assert remaining(client, black) == 1000 and p["reason"] is None


def test_proposed_only_once(client, follow):
    finished(follow, trays=TWO)
    assert follow(sensors("finish", 100, 49.8, TWO)) == 0
    assert follow(sensors("idle", 0, 0)) == 0
    assert len(prints(client)) == 1


def test_failed_print_is_estimated_from_its_progress(client, follow):
    spool(client, "AMS1-2")
    follow(sensors("running", 25, 40, {A2: 40}))
    assert follow(sensors("failed", 0, 40, {A2: 40})) == 1
    p, = prints(client)
    assert (p["completed"], p["lines"][0]["grams"], p["total_g"]) == (False, 10, 10)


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


def test_no_spool_noted_leaves_one_to_choose(client, follow):
    finished(follow, total=50)
    assert [(l["spool_id"], l["grams"], l["place"]) for l in prints(client)[0]["lines"]] == [(None, 50, None)]


def test_empty_or_unknown_place_leaves_the_spool_to_choose(client, follow):
    finished(follow, total=30, trays={"AMS 1 Tray 3": 10, "AMS 9 Tray 1": 20})
    assert [(l["place"], l["spool_id"], l["grams"]) for l in prints(client)[0]["lines"]] == [
        ("AMS 1 · 3", None, 10), ("AMS 9 · 1", None, 20)]


def test_unreadable_answer_or_state_file_never_breaks(client, follow, ha):
    (client.data_dir / "print_watch.json").write_text('{"1": {"device": 3}, "x": 4}')
    ha.rows = {"pas": "une liste"}
    assert watch_prints(client.data_dir) == 0
    (client.data_dir / "print_watch.json").write_text("{pas du json")
    ha.rows = [{"entity": 3}, "x", None]
    assert watch_prints(client.data_dir) == 0
    assert follow(sensors("running", "unknown", "nan", {A2: -5})) == 0
    assert follow(sensors("finish", 100, 10, {A2: 10})) == 1


# ---------- Autres marques, sans AMS ----------

def test_klipper_length_becomes_grams(client, ha, follow):
    p = client.get("/api/printers").json()[0]
    client.put(f"/api/printers/{p['id']}", json={"name": "Voron", "ams4": 0, "external": 1})
    a = spool(client, "EXT", filament={"material": "ABS"})
    follow(klipper("printing", 40, "piece.gcode", 4))
    assert follow(klipper("complete", "", "piece.gcode", 10)) == 1
    p, = prints(client)
    assert [(l["place"], l["spool_id"], l["grams"]) for l in p["lines"]] == [("Voron", a["id"], 25)]  # 10 m, 1,04 g/cm³
    assert p["total_g"] == 25


def test_density_of_the_datasheet_wins(client, follow):
    a = spool(client, "EXT")
    client.put(f"/api/filaments/{a['filament_id']}/spec", json={"density_g_cm3": 2.0})
    follow(klipper("printing", 40, "piece.gcode", 4))
    follow(klipper("complete", "", "piece.gcode", 10))
    assert prints(client)[0]["lines"][0]["grams"] == 48


def test_printer_without_weight_asks_for_it(client, follow):
    a = spool(client, "EXT")
    settings(client, print_mode="auto")
    follow(prusalink("printing", 50))
    assert follow(prusalink("finished", 100)) == 1
    p, = prints(client)
    assert (p["total_g"], p["lines"][0]["spool_id"], p["lines"][0]["grams"], p["reason"]) == (None, a["id"], None, "poids")


# ---------- Plusieurs imprimantes ----------

def test_each_printer_uses_its_own_places(client, follow):
    second = client.post("/api/printers", json={"name": "A1", "ams4": 1}).json()["id"]
    watch(client, OTHER, second)
    mine, theirs = spool(client, "AMS1-2"), spool(client, "AMS3-2", "Blanc")
    both = lambda status, pct: sensors(status, pct, 10, {A2: 10}, "Un") + sensors(status, pct, 20, {A2: 20}, "Deux", OTHER, "A1")
    follow(both("running", 50))
    assert follow(both("finish", 100)) == 2
    assert {(p["name"], p["printer"], p["lines"][0]["spool_id"]) for p in prints(client)} == {
        ("Un", "Mon imprimante", mine["id"]), ("Deux", "A1", theirs["id"])}


def test_changing_device_forgets_the_print_in_progress(client, follow):
    follow(sensors("running", 50, 49.8, TWO))
    watch(client, OTHER)
    assert follow(sensors("finish", 100, 49.8, TWO, device=OTHER)) == 0
    watch(client, PRINTER)
    assert follow(sensors("finish", 100, 49.8, TWO)) == 0


def test_removed_printer_keeps_its_history(client, follow):
    second = client.post("/api/printers", json={"name": "A1", "ams4": 1}).json()["id"]
    watch(client, OTHER, second)
    of = {"device": OTHER, "printer": "A1"}
    finished(follow, trays=TWO, **of)
    assert client.delete(f"/api/printers/{second}").status_code == 200
    assert prints(client)[0]["printer"] == "A1"


def test_device_is_checked_and_used_once(client):
    p = first_printer(client)
    put = lambda i, **body: client.put(f"/api/printers/{i}/watch", json=body)
    assert put(p, device="../x").status_code == 400
    assert put(p, device=PRINTER, sensors={"state": "light.x"}).status_code == 400
    assert watch(client, sensors={"state": "sensor.etat"})["watch"] == {"device": PRINTER, "sensors": {"state": "sensor.etat"}}
    second = client.post("/api/printers", json={"name": "A1"}).json()["id"]
    r = put(second, device=PRINTER)
    assert r.status_code == 409 and "Mon imprimante" in r.json()["detail"]
    assert put(p, device=None).json()["watch"] is None
    assert put(second, device=PRINTER).status_code == 200


def test_printers_found(client, ha, monkeypatch):
    ha.rows = sensors("idle") + klipper("standby", "", "", "", device=OTHER)
    found = get(client, "/api/printers/found")
    assert found["available"] and [(p["id"], p["name"]) for p in found["printers"]] == [(PRINTER, "P1S"), (OTHER, "Voron")]
    path, body, auth = ha.asked[0]
    assert path == "/template" and body["variables"] == {"wanted": []} and auth == "Bearer jeton"
    ha.status = 500
    assert get(client, "/api/printers/found") == {"available": False, "printers": []}
    monkeypatch.delenv("SUPERVISOR_TOKEN")
    assert get(client, "/api/printers/found") == {"available": False, "printers": []}


# ---------- Valider, ignorer ----------

def test_apply_removes_the_corrected_grams_once(client, follow):
    black, white = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    assert apply(client, pid, (black, 45), (white, 0)).status_code == 200
    assert (remaining(client, black), remaining(client, white)) == (955, 1000)
    assert get(client, f"/api/spools/{white['id']}/events") == []
    assert prints(client) == []
    r = apply(client, pid, (black, 45))
    assert r.status_code == 409 and r.json()["detail"] == "Impression déjà traitée"
    assert remaining(client, black) == 955


def test_apply_is_all_or_nothing(client, follow):
    black, sold = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    client.post(f"/api/spools/{sold['id']}/exit", json={"type": "donnee"})
    assert apply(client, prints(client)[0]["id"], (black, 42), (sold, 8)).status_code == 409
    assert remaining(client, black) == 1000 and len(prints(client)) == 1


def test_apply_more_than_left_goes_down_to_zero(client, follow):
    a = spool(client, "AMS1-2", initial_net_g=30)
    finished(follow, trays=TWO)
    apply(client, prints(client)[0]["id"], (a, 42))
    assert remaining(client, a) == 0  # terminée ou à vérifier : voir test_unsure_empty
    assert recent(client) == []  # validé à la main : rien à signaler sur l'accueil
    assert history(client)["prints"][0]["lines"][0]["removed_g"] == 30


def test_apply_refuses_nothing_to_remove_and_adds_up_the_same_spool(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    assert client.post(f"/api/prints/{pid}/apply", json={"lines": []}).status_code == 400
    assert apply(client, pid, (a, 0)).status_code == 400
    assert apply(client, pid, (a, -5)).status_code == 400
    assert apply(client, pid, (a, 10), (a, 10)).status_code == 200
    assert remaining(client, a) == 980


def test_ignore_then_bring_back(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    assert client.post(f"/api/prints/{pid}/ignore").status_code == 200
    assert client.post(f"/api/prints/{pid}/ignore").status_code == 409
    assert prints(client) == [] and remaining(client, a) == 1000
    assert history(client)["prints"][0]["status"] == "ignoree"
    assert client.post(f"/api/prints/{pid}/undo").status_code == 200
    assert prints(client)[0]["id"] == pid


def test_spool_swapped_or_deleted_after_the_print(client, follow):
    used, gone = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    spool(client, "AMS1-2", "Rouge")  # l'ancienne repasse au stock
    client.delete(f"/api/spools/{gone['id']}")
    lines = prints(client)[0]["lines"]
    assert lines[0]["spool_id"] == used["id"]
    assert (lines[1]["spool_id"], lines[1]["grams"]) == (None, 8)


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
    apply(client, first, (a, 42))
    line = prints(client)[0]["lines"][0]
    assert (line["remaining_g"], line["changed"]) == (958, False)
    assert client.post(f"/api/prints/{first}/undo").status_code == 200
    line = prints(client)[0]["lines"][0]
    assert (line["remaining_g"], line["changed"]) == (1000, False)


def test_apply_counts_even_after_a_reading_dated_later(client, follow):
    a = spool(client, "AMS1-2")
    client.post(f"/api/spools/{a['id']}/remaining", json={"mode": "net", "value": 900, "at": "2099-01-01"})
    finished(follow, trays=TWO)
    apply(client, prints(client)[0]["id"], (a, 42))
    assert remaining(client, a) == 858


def test_beyond_twenty_the_oldest_are_ignored_not_lost(client, follow):
    for _ in range(21):
        finished(follow, trays=TWO)
    assert len(prints(client)) == 20
    assert [p["status"] for p in history(client)["prints"]].count("ignoree") == 1


# ---------- Annuler ----------

def test_undo_gives_the_grams_back(client, follow):
    black, white = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    apply(client, pid, (black, 45), (white, 8))
    assert client.post(f"/api/prints/{pid}/undo").status_code == 200
    assert (remaining(client, black), remaining(client, white)) == (1000, 1000)
    p, = prints(client)
    assert [l["grams"] for l in p["lines"]] == [42, 8]  # la proposition d'origine
    assert client.post(f"/api/prints/{pid}/undo").status_code == 409


def test_undo_forgets_the_spool_added_by_hand(client, follow):
    """Proposée sur A, validée sur B, annulée : la proposition d'origine revient, pas les deux."""
    a, b = spool(client, "AMS1-2"), spool(client, "STOCK", "Blanc")
    finished(follow, total=40, trays={A2: 40})
    pid = prints(client)[0]["id"]
    apply(client, pid, (b, 40))
    assert client.post(f"/api/prints/{pid}/undo").status_code == 200
    assert [(l["spool_id"], l["grams"]) for l in prints(client)[0]["lines"]] == [(a["id"], 40)]
    assert remaining(client, b) == 1000


@pytest.mark.skipif(ALONE, reason="l'annulation garde ce qui a été noté depuis")
@pytest.mark.parametrize("after", ["weighed", "sold", "reading_deleted", "reading_corrected"])
def test_undo_refused_once_the_spool_moved_on(client, follow, after):
    a, b = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    apply(client, pid, (a, 42), (b, 8))
    if after == "weighed":
        client.post(f"/api/spools/{a['id']}/remaining", json={"mode": "net", "value": 900})
    elif after == "sold":
        client.post(f"/api/spools/{a['id']}/exit", json={"type": "donnee"})
    elif after == "reading_corrected":
        event = get(client, f"/api/spools/{a['id']}/events")[-1]
        assert client.put(f"/api/events/{event['id']}", json={"at": event["at"], "remaining_g": 700}).status_code == 200
    else:
        event = get(client, f"/api/spools/{a['id']}/events")[-1]["id"]
        assert client.delete(f"/api/events/{event}").status_code == 200
    r = client.post(f"/api/prints/{pid}/undo")
    assert r.status_code == 409 and a["label"] in r.json()["detail"]
    assert remaining(client, b) == 992  # tout ou rien
    assert history(client)["prints"][0]["can_undo"] is False


@alone
@pytest.mark.parametrize("after,left", [("weighed", 900), ("reading_corrected", 700), ("reading_deleted", 1000)])
def test_undo_leaves_a_weight_noted_since(client, follow, after, left):
    a, b = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    apply(client, pid, (a, 42), (b, 8))
    if after == "weighed":
        client.post(f"/api/spools/{a['id']}/remaining", json={"mode": "net", "value": 900})
    else:
        event = get(client, f"/api/spools/{a['id']}/events")[-1]
        if after == "reading_corrected":
            client.put(f"/api/events/{event['id']}", json={"at": event["at"], "remaining_g": 700})
        else:
            client.delete(f"/api/events/{event['id']}")
    assert history(client)["prints"][0]["can_undo"]
    r = client.post(f"/api/prints/{pid}/undo")
    assert r.status_code == 200 and r.json()["kept"] == ([a["label"]] if after != "reading_deleted" else [])
    assert (remaining(client, a), remaining(client, b)) == (left, 1000)
    assert prints(client)[0]["lines"][0]["changed"] is (after != "reading_deleted")


@alone
def test_undo_works_after_other_prints(client, follow):
    s = spool(client, "AMS1-2")
    finished(follow, trays={A2: 40}, total=40, name="A")
    finished(follow, trays={A2: 30}, total=30, name="B")
    second, first = [p["id"] for p in prints(client)]
    apply(client, first, (s, 40))
    apply(client, second, (s, 30))
    assert client.post(f"/api/prints/{first}/undo").status_code == 200
    assert remaining(client, s) == 970
    line, = prints(client)[0]["lines"]
    assert (line["spool_id"], line["grams"], line["changed"]) == (s["id"], 40, False)
    apply(client, first, (s, 40))
    assert client.post(f"/api/prints/{second}/undo").status_code == 200 and remaining(client, s) == 960


def test_undo_refused_once_the_spool_left_the_stock(client, follow):
    a, b = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, trays=TWO)
    pid = prints(client)[0]["id"]
    apply(client, pid, (a, 42), (b, 8))
    client.post(f"/api/spools/{a['id']}/exit", json={"type": "donnee"})
    r = client.post(f"/api/prints/{pid}/undo")
    assert r.status_code == 409 and a["label"] in r.json()["detail"]
    assert remaining(client, b) == 992  # tout ou rien
    assert history(client)["prints"][0]["can_undo"] is False


# ---------- Corriger les grammes ----------

def regram(client, print_id, *grams):
    p = next(p for p in history(client)["prints"] if p["id"] == print_id)
    return client.post(f"/api/prints/{print_id}/grams", json={"lines": [{"id": l["id"], "grams": g} for l, g in zip(p["lines"], grams)]})


@alone
def test_grams_corrected_even_after_other_prints(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    finished(follow, trays={A2: 40}, total=40, name="A")
    finished(follow, trays={A2: 30}, total=30, name="B")
    second, first = [p["id"] for p in recent(client)]
    assert regram(client, first, 55).json() == {"kept": []}
    assert remaining(client, s) == 915
    assert regram(client, first, 10).status_code == 200 and remaining(client, s) == 960
    assert [p["removed_g"] for p in history(client)["prints"]] == [30, 10]
    assert client.post(f"/api/prints/{first}/undo").status_code == 200 and remaining(client, s) == 970


@alone
def test_grams_corrected_down_to_zero_and_back(client, follow):
    s, white = spool(client, "AMS1-2", initial_net_g=50), spool(client, "AMS1-4", "Blanc")
    settings(client, print_mode="auto")
    finished(follow, trays=TWO)
    pid = recent(client)[0]["id"]
    assert regram(client, pid, 60, 8).status_code == 200
    out = get(client, f"/api/spools/{s['id']}")
    assert (out["remaining_g"], out["status"]) == (0, "entamee")  # à vérifier, pas terminée
    assert regram(client, pid, 20, 0).status_code == 200
    assert (remaining(client, s), remaining(client, white)) == (30, 1000)
    assert regram(client, pid, 20, 5).status_code == 200 and remaining(client, white) == 995
    assert regram(client, pid, 0, 0).status_code == 400
    assert (remaining(client, s), remaining(client, white)) == (30, 995)


@alone
def test_grams_corrected_leave_a_weight_noted_since(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    finished(follow, trays={A2: 40}, total=40)
    pid = recent(client)[0]["id"]
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 900})
    assert regram(client, pid, 60).json() == {"kept": [s["label"]]}
    assert remaining(client, s) == 900 and history(client)["prints"][0]["removed_g"] == 60


@alone
def test_grams_of_a_print_not_removed_or_of_another(client, follow):
    s = spool(client, "AMS1-2")
    finished(follow, trays={A2: 40}, total=40)
    p, = prints(client)
    line = {"id": p["lines"][0]["id"], "grams": 5}
    assert client.post(f"/api/prints/{p['id']}/grams", json={"lines": [line]}).status_code == 409
    apply(client, p["id"], (s, 40))
    assert client.post(f"/api/prints/{p['id']}/grams", json={"lines": [{"id": 999, "grams": 5}]}).status_code == 404
    client.post(f"/api/spools/{s['id']}/exit", json={"type": "donnee"})
    assert client.post(f"/api/prints/{p['id']}/grams", json={"lines": [line]}).status_code == 409


# ---------- Retirer tout seul ----------

def test_automatic_removal_when_everything_is_sure(client, follow):
    a, b = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    settings(client, print_mode="auto")
    finished(follow, trays=TWO)
    assert prints(client) == [] and (remaining(client, a), remaining(client, b)) == (958, 992)
    p, = recent(client)
    assert p["auto"] and p["can_undo"]
    client.post(f"/api/prints/{p['id']}/undo")
    assert remaining(client, a) == 1000 and len(prints(client)) == 1 and recent(client) == []


def _stopped(client, follow):
    follow(sensors("running", 50, 40, {A2: 40}))
    follow(sensors("failed", 50, 40, {A2: 40}))


def _no_spool(client, follow):
    finished(follow, trays={A2: 30, "AMS 1 Tray 1": 10}, total=40)


def _place_unknown(client, follow):
    finished(follow, trays={A2: 30}, total=60)


def _would_empty(client, follow):
    finished(follow, trays={A2: 1000}, total=1000)


def _stopped_at_unknown_progress(client, follow):
    follow(sensors("running", None, 40, {A2: 40}))
    follow(sensors("failed", None, 40, {A2: 40}))


def _same_start_again(client, follow):
    """Home Assistant qui redémarre peut rejouer la fin d'une impression déjà comptée."""
    start = "2026-12-22T10:00:00+00:00"
    finished(follow, trays={A2: 40}, total=40, start=start)
    follow(sensors("running", 90, 40, {A2: 40}, start=start))
    follow(sensors("finish", 100, 40, {A2: 40}, start=start))


def _swapped(client, follow):
    follow(sensors("running", 50, 40, {A2: 40}))
    spool(client, "AMS1-2", "Rouge")
    follow(sensors("finish", 100, 40, {A2: 40}))


def _weighed(client, follow):
    follow(sensors("running", 50, 40, {A2: 40}))
    s = next(s for s in get(client, "/api/spools") if s["location"] == "AMS1-2")
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 960})
    follow(sensors("finish", 100, 40, {A2: 40}))


def _not_seen(client, follow):
    follow(sensors("running", 50, 40, {A2: 40}, start="2026-12-22T10:00:00+00:00"))
    follow(sensors("running", 5, 40, {A2: 40}, start="2026-12-22T15:00:00+00:00"))


def _mismatch(client, follow):
    parts = [("P1S_1_AMS_1", {"slot": 2, "active": True, "empty": False, "type": "PETG", "color": "#000000FF", "colors": 1})]
    follow(sensors("running", 50, 40, {A2: 40}, parts=parts))
    follow(sensors("running", 60, 40, {A2: 40}, parts=parts))
    follow(sensors("finish", 100, 40, {A2: 40}, parts=parts))


def _known_spool_moved_in(client, follow):
    other = spool(client, "AMS1-4", "Blanc")
    follow(sensors("running", 50, 40, {A2: 40}))
    client.put(f"/api/spools/{other['id']}/location", json={"location": "AMS1-2"})
    follow(sensors("finish", 100, 40, {A2: 40}))


def _ran_out_then_refilled(client, follow):
    tray = lambda empty: [("P1S_1_AMS_1", {"slot": 2, "active": True, "empty": empty})]
    follow(sensors("running", 50, 40, {A2: 40}, parts=tray(False)))
    follow(sensors("pause", 50, 40, {A2: 40}, parts=tray(True)))
    follow(sensors("pause", 50, 40, {A2: 40}, parts=tray(True)))
    follow(sensors("running", 60, 40, {A2: 40}, parts=tray(False)))
    follow(sensors("running", 70, 40, {A2: 40}, parts=tray(False)))
    follow(sensors("finish", 100, 40, {A2: 40}, parts=tray(False)))


def _which_place(client, follow):
    finished(follow, total=40)


@pytest.mark.parametrize("scene,reason", [
    (_known_spool_moved_in, "changee"), (_ran_out_then_refilled, "ecart"), (_which_place, "place"),
    (_no_spool, "bobine"), (_place_unknown, "partage"), (_swapped, "changee"),
    (_weighed, "pesee"), (_not_seen, "fin_non_vue"), (_mismatch, "ecart"),
    *([(_stopped_at_unknown_progress, "poids")] if ALONE else [(_stopped, "arretee"), (_would_empty, "vide")])])
def test_automatic_removal_asks_when_in_doubt(client, follow, scene, reason):
    spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    scene(client, follow)
    p, = prints(client)
    assert p["reason"] == reason and recent(client) == []


@alone
def test_a_print_already_counted_is_not_removed_twice(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    _same_start_again(client, follow)
    assert remaining(client, s) == 960 and [p["reason"] for p in prints(client)] == ["double"]


def _creality(status, percent):
    return creality(status, percent, percent * 100, "box_1_slot_2")


def _elegoo(status, percent):
    return elegoo(status, percent, [100])


@alone
@pytest.mark.parametrize("code,rows,stopped,done", [("AMS1-2", _creality, "error", "completed"), ("AMS1-1", _elegoo, "stopped", "complete")])
def test_a_print_resumed_after_an_error_is_not_removed_twice(client, follow, code, rows, stopped, done):
    s = spool(client, code)
    settings(client, print_mode="auto")
    for status, percent in (("printing", 10), ("printing", 60), (stopped, 60), ("printing", 65), (done, 100)):
        follow(rows(status, percent))
    first, = recent(client)
    assert remaining(client, s) == 1000 - first["removed_g"] and [p["reason"] for p in prints(client)] == ["double"]
    # la même pièce relancée depuis le début est une autre impression
    for status, percent in (("printing", 1), ("printing", 60), (done, 100)):
        follow(rows(status, percent))
    assert len(recent(client)) == 2 and len(prints(client)) == 1


@alone
def test_an_end_seen_again_a_second_later_is_not_removed_twice(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    finished(follow, trays={A2: 40}, total=40, start="2026-12-22T10:00:00+00:00")
    for status, percent in (("running", 99), ("finish", 100)):
        follow(sensors(status, percent, 40, {A2: 40}, start="2026-12-22T10:00:01+00:00"))
    assert remaining(client, s) == 960 and [p["reason"] for p in prints(client)] == ["double"]


@alone
def test_a_first_layer_failure_then_a_new_try_are_two_prints(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    for status, percent, start in (("running", 5, "10:00"), ("failed", 5, "10:00"), ("running", 1, "10:04"), ("finish", 100, "10:04")):
        follow(sensors(status, percent, 40, {A2: 40}, start=f"2026-12-22T{start}:00+00:00"))
    assert remaining(client, s) == 958 and prints(client) == []


@alone
def test_correcting_leaves_its_share_to_a_print_that_found_the_spool_empty(client, follow):
    s = spool(client, "AMS1-2", initial_net_g=50)
    finished(follow, trays={A2: 40}, total=40, name="A")
    finished(follow, trays={A2: 50}, total=50, name="B")
    b, a = prints(client)
    apply(client, b["id"], (s, 50))
    apply(client, a["id"], (s, 40))
    assert regram(client, b["id"], 20).status_code == 200
    assert remaining(client, s) == 0
    assert {p["name"]: p["removed_g"] for p in history(client)["prints"]} == {"A": 30, "B": 20}


@alone
def test_correcting_one_of_two_lines_of_the_same_spool(client, follow):
    s = spool(client, "AMS1-2", initial_net_g=50)
    finished(follow, trays={A2: 50}, total=50)
    pid = prints(client)[0]["id"]
    apply(client, pid, (s, 50), (s, 20))
    assert regram(client, pid, 30, 20).status_code == 200
    assert remaining(client, s) == 0 and history(client)["prints"][0]["removed_g"] == 50


@alone
def test_correcting_a_spool_seen_running_out_keeps_it_finished(client, follow):
    s = spool(client, "AMS1-2", initial_net_g=30)
    settings(client, print_mode="auto")
    tray = lambda empty: [("P1S_1_AMS_1", {"slot": 2, "active": True, "empty": empty})]
    follow(sensors("running", 50, 100, {A2: 100}, parts=tray(False)))
    follow(sensors("pause", 50, 100, {A2: 100}, parts=tray(True)))
    follow(sensors("pause", 50, 100, {A2: 100}, parts=tray(True)))
    follow(sensors("finish", 100, 100, {A2: 100}, parts=tray(True)))
    p = (recent(client) + prints(client))[0]
    if p["status"] == "attente":
        apply(client, p["id"], (s, 100))
    state = lambda: (get(client, f"/api/spools/{s['id']}")["status"], remaining(client, s))
    assert state() == ("terminee", 0)
    assert regram(client, p["id"], 25).json()["kept"] == [s["label"]]
    assert state() == ("terminee", 0) and history(client)["prints"][0]["removed_g"] == 25
    assert client.post(f"/api/prints/{p['id']}/undo").status_code == 200
    assert remaining(client, s) == 30


@alone
def test_removes_by_itself_unless_told_otherwise(client, ha):
    s = spool(client, "AMS1-2")
    watch(client)
    for status, progress in (("running", 60), ("finish", 100)):
        ha.rows = sensors(status, progress, 40, {A2: 40})
        watch_prints(client.data_dir)
    assert get(client, "/api/settings")["print_mode"] == "auto"
    assert prints(client) == [] and remaining(client, s) == 960


@alone
def test_stopped_print_removes_what_was_printed(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    _stopped(client, follow)
    p, = recent(client)
    assert (p["completed"], p["result"], p["removed_g"], remaining(client, s)) == (False, "ratee", 20, 980)


@alone
def test_more_than_what_is_left_leaves_the_spool_to_check(client, follow):
    s = spool(client, "AMS1-2", initial_net_g=30)
    settings(client, print_mode="auto")
    finished(follow, trays={A2: 40}, total=40)
    assert prints(client) == [] and recent(client)[0]["removed_g"] == 30
    out = get(client, f"/api/spools/{s['id']}")
    assert (out["remaining_g"], out["status"], out["location"]) == (0, "entamee", "AMS1-2")
    finished(follow, trays={A2: 5}, total=5, name="Suivante")  # déjà à 0 g : rien de plus, rien à demander
    assert prints(client) == [] and len(recent(client)) == 2


@alone
def test_prints_waiting_before_the_change_stay_as_they_are(client, follow):
    s = spool(client, "AMS1-2")
    finished(follow, trays={A2: 40}, total=40, name="Avant")
    follow(sensors("running", 50, 30, {A2: 30}, name="Pendant"))
    settings(client, print_mode="auto")  # la mise à jour
    follow(sensors("finish", 100, 30, {A2: 30}, name="Pendant"))
    assert [p["name"] for p in prints(client)] == ["Avant"] and [p["name"] for p in recent(client)] == ["Pendant"]
    assert remaining(client, s) == 970 and not prints(client)[0]["lines"][0]["changed"]
    apply(client, prints(client)[0]["id"], (s, 40))
    assert remaining(client, s) == 930


@alone
@pytest.mark.parametrize("change", ["valider", "annuler", "bobine"])
def test_another_print_settled_meanwhile_is_no_doubt(client, follow, change):
    s, other = spool(client, "AMS1-2"), spool(client, color="Blanc")
    finished(follow, trays={A2: 40}, total=40, name="Avant")
    pid = prints(client)[0]["id"]
    if change != "valider":
        apply(client, pid, (s, 40))
    settings(client, print_mode="auto")
    follow(sensors("running", 50, 30, {A2: 30}, name="Pendant"))
    if change == "valider":
        apply(client, pid, (s, 40))
    elif change == "annuler":
        client.post(f"/api/prints/{pid}/undo")
    else:
        line = history(client)["prints"][0]["lines"][0]["id"]
        assert client.post(f"/api/prints/{pid}/lines/{line}/spool", json={"spool_id": other["id"]}).status_code == 200
    follow(sensors("finish", 100, 30, {A2: 30}, name="Pendant"))
    assert [p["name"] for p in recent(client)] == ["Pendant"]
    assert remaining(client, s) == (930 if change == "valider" else 970)


def test_noted_by_hand_while_followed_is_not_removed_twice(client, follow):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    follow(sensors("running", 50, 40, {A2: 40}))
    client.post("/api/prints", json={"name": "Support casque", "lines": [{"spool_id": s["id"], "grams": 40}]})
    follow(sensors("finish", 100, 40, {A2: 40}))
    assert remaining(client, s) == 960 and prints(client)[0]["reason"] == "pesee"


@alone
@pytest.mark.parametrize("scene,answer", [("finish", "defauts"), ("finish", "reussie"), ("failed", None)])
def test_answering_puts_the_print_away_and_removes_nothing_more(client, follow, scene, answer):
    s = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    follow(sensors("running", 50, 40, {A2: 40}))
    follow(sensors(scene, 50, 40, {A2: 40}))
    p, = recent(client)
    before = remaining(client, s)
    r = client.post(f"/api/prints/{p['id']}/result", json={"result": answer}) if answer else client.post(f"/api/prints/{p['id']}/seen")
    assert r.status_code == 200 and recent(client) == [] and remaining(client, s) == before
    assert history(client)["prints"][0]["result"] == (answer or "ratee")
    client.post(f"/api/prints/{p['id']}/undo")
    assert len(prints(client)) == 1


@pytest.mark.parametrize("scene,reason", [(_swapped, "changee"), (_mismatch, "ecart"), (_not_seen, "fin_non_vue"), (_stopped, None),
                                          (_weighed, None), (_which_place, None)])
def test_a_proposal_also_says_what_is_doubtful(client, follow, scene, reason):
    spool(client, "AMS1-2")
    scene(client, follow)
    assert prints(client)[0]["reason"] == reason


def test_doubt_on_a_place_not_used_by_the_print_is_not_its_problem(client, follow):
    spool(client, "AMS1-2")
    spool(client, "AMS1-4", "Blanc")
    settings(client, print_mode="auto")
    parts = [("P1S_1_AMS_1", {"slot": 4, "active": False, "empty": True})]
    for progress in (50, 60):
        follow(sensors("running", progress, 40, {A2: 40}, parts=parts))
    assert len(get(client, "/api/prints/live")[0]["doubts"]) == 1
    follow(sensors("finish", 100, 40, {A2: 40}, parts=parts))
    assert prints(client) == [] and len(recent(client)) == 1


def test_doubt_said_normal_no_longer_blocks(client, follow):
    spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    parts = [("P1S_1_AMS_1", {"slot": 2, "active": True, "empty": False, "type": "PETG", "color": "#000000FF", "colors": 1})]
    follow(sensors("running", 50, 40, {A2: 40}, parts=parts))
    follow(sensors("running", 60, 40, {A2: 40}, parts=parts))
    key = get(client, "/api/prints/live")[0]["doubts"][0]["key"]
    client.post("/api/prints/doubts/ok", json={"key": key})
    follow(sensors("finish", 100, 40, {A2: 40}, parts=parts))
    assert prints(client) == [] and len(recent(client)) == 1


def test_missed_print_and_the_next_one_already_done(client, follow):
    a = spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    follow(sensors("running", 80, 30, {A2: 30}, name="A"))
    assert follow(sensors("finish", 100, 12, {A2: 12}, name="B")) == 2
    assert [(p["name"], p["reason"]) for p in prints(client)] == [("B", "non_suivie"), ("A", "fin_non_vue")]
    assert remaining(client, a) == 1000


@pytest.mark.parametrize("end,progress", [("finish", 100), ("failed", 60)])
def test_figures_of_the_last_print_shown_when_the_next_starts(client, follow, end, progress):
    """Au départ, l'imprimante montre encore un instant le nom et l'avancement d'avant : pas une impression de plus."""
    spool(client, "AMS1-2")
    follow(sensors("running", 60, 30, {A2: 30}, name="A"))
    assert follow(sensors(end, progress, 30, {A2: 30}, name="A")) == 1
    assert follow(sensors("running", progress, 30, {A2: 30}, name="A")) == 0
    assert follow(sensors("running", progress, 30, {A2: 30}, name="A")) == 0
    assert follow(sensors("running", 0, 12, {A2: 12}, name="B")) == 0
    assert follow(sensors("running", 40, 12, {A2: 12}, name="B")) == 0
    assert follow(sensors("finish", 100, 12, {A2: 12}, name="B")) == 1
    assert [p["name"] for p in prints(client)] == ["B", "A"]


def test_state_is_saved_before_any_message(client, follow, monkeypatch):
    """Arrêté pendant l'envoi d'un message : l'impression n'est pas proposée deux fois."""
    spool(client, "AMS1-2")
    settings(client, print_notify="tout", notify_target="notify.mobile_app_x")
    follow(sensors("running", 60, 30, {A2: 30}))

    def killed(*a):
        raise KeyboardInterrupt
    with monkeypatch.context() as m:
        m.setattr(notify, "send", killed)
        with pytest.raises(KeyboardInterrupt):
            follow(sensors("finish", 100, 30, {A2: 30}))
    follow(sensors("finish", 100, 30, {A2: 30}))
    assert len(prints(client)) == 1


def test_external_spool_is_not_said_short_when_an_ams_may_share(client, follow, ha):
    """X2D : tant que le support externe sert, ha-bambulab lui donne le poids entier. Et chaque bobine a son propre message."""
    settings(client, print_notify="manque", notify_target="notify.mobile_app_x")
    spool(client, "EXT", initial_net_g=200)
    b = spool(client, "AMS1-2", "Blanc", initial_net_g=100)
    follow(sensors("running", 5, 300, {"External Spool": 300}))
    assert get(client, "/api/prints/live")[0]["short"] == [] and ha.sent == []
    follow(sensors("running", 10, 300, {A2: 250}))
    assert [s["spool_id"] for s in get(client, "/api/prints/live")[0]["short"]] == [b["id"]] and len(ha.sent) == 1


def test_second_short_spool_is_told_too(client, follow, ha):
    settings(client, print_notify="manque", notify_target="notify.mobile_app_x")
    spool(client, "AMS1-2", initial_net_g=10)
    spool(client, "AMS1-4", "Blanc", initial_net_g=5)
    follow(sensors("running", 5, 40, {A2: 40}))
    follow(sensors("running", 6, 50, {A2: 40, A4: 10}))
    follow(sensors("running", 7, 50, {A2: 40, A4: 10}))
    assert len(ha.sent) == 2 and "Blanc" in ha.sent[1] and "Noir" not in ha.sent[1]



# ---------- En ce moment, bobine insuffisante ----------

def test_live(client, follow):
    a = spool(client, "AMS1-2", initial_net_g=30)
    follow(sensors("running", 60, 49.8, TWO, parts=[("P1S_1_AMS_1", {"slot": 2, "active": True, "type": "PLA"})]))
    l, = get(client, "/api/prints/live")
    assert (l["printer"], l["name"], l["status"], l["progress"], l["active"]) == (
        "Mon imprimante", "Support casque", "printing", 60, "AMS1-2")
    assert l["short"] == [{"place": "AMS 1 · 2", "spool_id": a["id"], "label": a["label"], "grams": 42, "remaining_g": 30}]
    follow(sensors("idle", 0, 0))
    l, = get(client, "/api/prints/live")
    assert l["status"] == "idle" and l["short"] == []


def test_grams_still_to_check_are_no_longer_available(client, follow):
    spool(client, "AMS1-2", initial_net_g=60)
    follow(sensors("running", 50, 40, {A2: 40}))
    follow(sensors("finish", 100, 40, {A2: 40}))
    follow(sensors("running", 5, 30, {A2: 30}))
    assert [(s["grams"], s["remaining_g"]) for s in get(client, "/api/prints/live")[0]["short"]] == [(30, 20)]


def test_live_is_silent_when_the_module_lost_the_printer(client, follow):
    follow(sensors("running", 60, 49.8, TWO))
    path = client.data_dir / "print_watch.json"
    data = json.loads(path.read_text())
    for entry in data.values():
        entry["at"] -= 3600
    path.write_text(json.dumps(data))
    assert get(client, "/api/prints/live") == []


def test_shortage_is_announced_once(client, follow, ha):
    spool(client, "AMS1-2", initial_net_g=30)
    settings(client, notify_target="persistent")
    ha.status = 200
    follow(sensors("running", 10, 49.8, TWO))
    follow(sensors("running", 20, 49.8, TWO))
    assert len(ha.sent) == 1 and "il faut 42 g" in ha.sent[0] and "il en reste 30 g" in ha.sent[0]
    follow(sensors("finish", 100, 49.8, TWO))
    assert len(ha.sent) == 1


def test_messages_follow_the_choice(client, follow, ha):
    spool(client, "AMS1-2", initial_net_g=30)
    settings(client, notify_target="persistent", print_notify="off")
    finished(follow, trays=TWO)
    assert ha.sent == []
    settings(client, print_notify="tout", notify_lang="en")
    finished(follow, trays=TWO)
    assert len(ha.sent) == 2 and "Support casque" in ha.sent[1] and "to check" in ha.sent[1]


def ended(client, follow, ha, **more):
    settings(client, notify_target="persistent", print_notify="tout", print_mode="auto")
    finished(follow, **more)
    return ha.sent[-1]


@alone
def test_end_message_says_the_grams_are_already_gone(client, follow, ha):
    a, b = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    assert f"42 g de {a['label']} et 8 g de {b['label']} déjà retirés du stock. Comment est la pièce ?" in ended(client, follow, ha, trays=TWO)


@alone
def test_end_message_of_a_stopped_print_is_an_estimate(client, follow, ha):
    a = spool(client, "AMS1-2")
    settings(client, notify_target="persistent", print_notify="tout", print_mode="auto")
    _stopped(client, follow)
    assert f"environ 20 g de {a['label']} déjà retirés du stock." in ha.sent[-1] and "Comment est" not in ha.sent[-1]


@alone
def test_end_message_of_a_spool_already_at_zero(client, follow, ha):
    a = spool(client, "AMS1-2", initial_net_g=10)
    ended(client, follow, ha, trays={A2: 40}, total=40, name="A")
    assert "rien à retirer, déjà à 0 g" in ended(client, follow, ha, trays={A2: 40}, total=40, name="B")
    assert remaining(client, a) == 0


@alone
def test_end_message_when_nothing_is_removed_yet(client, follow, ha):
    assert "rien n'est encore retiré" in ended(client, follow, ha, trays=TWO)  # aucune bobine notée


# ---------- Place qui ne correspond pas ----------

def _parts(**more):
    return [("P1S_1_AMS_1", {"slot": 2, "active": False, "empty": False, "type": "PLA", "color": "#111111FF", "colors": 1, **more})]


def doubts(client):
    return [(d["kind"], d["place"]) for d in get(client, "/api/prints/live")[0]["doubts"]]


@pytest.mark.parametrize("more,kind", [
    ({"type": "PETG"}, "matiere"), ({"color": "#FFFFFFFF"}, "couleur"), ({"empty": True}, "vide"),
    ({"type": "PLA-CF"}, None), ({"color": "#FFFFFF80"}, None), ({"color": "#FFFFFFFF", "colors": 2}, None),
    ({"type": "Machin"}, None), ({"unknown": True, "color": "#FFFFFFFF"}, None), ({"color": "#333344FF"}, None)])
def test_place_that_does_not_match(client, follow, more, kind):
    spool(client, "AMS1-2", filament={"color_hex": "#101010"})
    follow(sensors("idle", parts=_parts(**more)))
    assert doubts(client) == []  # une seule lecture : peut-être en train de changer
    follow(sensors("idle", parts=_parts(**more)))
    assert doubts(client) == ([(kind, "AMS 1 · 2")] if kind else [])


@pytest.mark.parametrize("noted,seen,kind", [
    ("#0000FF", "#5B9BDCFF", None),  # deux bleus choisis à la main : la couleur de l'imprimante est approximative
    ("#000080", "#87CEEBFF", "couleur"),  # bleu nuit, bleu ciel
    ("#FF6A13", "#6F5034FF", "couleur"), ("#FF6A13", "#D3B08CFF", "couleur"), ("#5E43B7", "#56B7E6FF", "couleur"),  # brun, beige, violet
    ("#800000", "#FF0000FF", "couleur"), ("#D32F2F", "#FBC02DFF", "couleur"), ("#0000FF", "#8E24AAFF", "couleur"), ("#0000FF", "#C8C8C8FF", "couleur")])
def test_two_shades_of_one_color_are_not_a_doubt(client, follow, noted, seen, kind):
    if not hasattr(print_checks, "same_shade"):
        pytest.skip("module qui signale aussi deux nuances d'une couleur")
    s = spool(client, "AMS1-2", filament={"color_hex": noted})
    for _ in range(2):
        follow(sensors("idle", parts=_parts(color=seen)))
    assert doubts(client) == ([(kind, "AMS 1 · 2")] if kind else [])
    if kind:
        d = get(client, "/api/prints/live")[0]["doubts"][0]
        assert (d["noted_color"], d["seen_color"], d["filament_id"], d["chip"]) == (noted, seen[:7], s["filament_id"], False)


def test_a_better_matching_spool_keeps_the_doubt(client, follow):
    if not hasattr(print_checks, "same_shade"):
        pytest.skip("module qui signale aussi deux nuances d'une couleur")
    spool(client, "AMS1-2", filament={"color_hex": "#0000FF"})
    spool(client, "STOCK", "Bleu clair", {"color_hex": "#5B9BDC"})  # c'est peut-être elle qui est dans la place
    for _ in range(2):
        follow(sensors("idle", parts=_parts(color="#5B9BDCFF")))
    assert doubts(client) == [("couleur", "AMS 1 · 2")]


def test_correcting_the_color_changes_only_the_color(client, follow):
    if not hasattr(print_checks, "same_shade"):
        pytest.skip("module sans « Corriger » la couleur")
    s = spool(client, "AMS1-2", filament={"color_hex": "#101010", "note": "gardée", "barcodes": ["123456789"]})
    look = lambda: [follow(sensors("idle", parts=_parts(color="#FFFFFFFF"))) for _ in range(2)]
    look()
    url = f"/api/filaments/{s['filament_id']}"
    before = get(client, url)
    assert client.put(f"{url}/color", json={"color_hex": "blanc"}).status_code == 400
    assert client.put("/api/filaments/9999/color", json={"color_hex": "#FFFFFF"}).status_code == 404
    assert client.put(f"{url}/color", json={"color_hex": "#FFFFFF"}).status_code == 200
    assert get(client, url) == {**before, "color_hex": "#FFFFFF"}
    look()
    assert doubts(client) == []


def test_its_normal_stays_quiet_until_the_place_changes(client, follow):
    spool(client, "AMS1-2", filament={"color_hex": "#101010"})
    look = lambda **more: [follow(sensors("idle", parts=_parts(**more))) for _ in range(2)]
    look(color="#FFFFFFFF")
    key = get(client, "/api/prints/live")[0]["doubts"][0]["key"]
    assert client.post("/api/prints/doubts/ok", json={"key": key}).status_code == 200
    look(color="#FFFFFFFF")
    assert doubts(client) == []
    look(color="#FFFF00FF")
    assert doubts(client) == [("couleur", "AMS 1 · 2")]


# ---------- Impression notée à la main ----------

def test_print_noted_by_hand(client):
    a, b = spool(client), spool(client, color="Blanc")
    r = client.post("/api/prints", json={"name": " Vase ", "lines": [{"spool_id": a["id"], "grams": 30}, {"spool_id": b["id"], "grams": 0}]})
    assert r.status_code == 200, r.text
    assert remaining(client, a) == 970
    p, = history(client)["prints"]
    assert (p["name"], p["manual"], p["total_g"], [l["removed_g"] for l in p["lines"]], p["can_undo"]) == ("Vase", True, 30, [30], True)
    client.post(f"/api/prints/{p['id']}/undo")
    assert remaining(client, a) == 1000 and prints(client)[0]["manual"]
    assert client.post("/api/prints", json={"lines": []}).status_code == 400
    assert client.post("/api/prints", json={"lines": [{"spool_id": a["id"], "grams": 5}], "printer_id": 99}).status_code == 404


def test_history_costs_and_months(client):
    a, b = spool(client, price_cents=2000), spool(client, color="Blanc")
    for s in (a, b):
        client.post("/api/prints", json={"name": "Vase", "lines": [{"spool_id": s["id"], "grams": 50}]})
    h = history(client)
    assert [p["cost_cents"] for p in h["prints"]] == [None, 100]
    month, = h["months"]
    assert (month["count"], month["grams"], month["cost_cents"], month["unknown_cost"]) == (2, 100, 100, True)
    client.delete(f"/api/spools/{a['id']}")
    line = history(client)["prints"][1]["lines"][0]
    assert (line["spool_id"], line["label"], line["removed_g"]) == (None, a["label"], 50)


def test_history_comes_by_pages(client):
    a = spool(client)
    for i in range(3):
        client.post("/api/prints", json={"name": str(i), "lines": [{"spool_id": a["id"], "grams": 1}]})
    page = get(client, "/api/prints/history?limit=2")
    assert [p["name"] for p in page["prints"]] == ["2", "1"] and page["more"]
    page = get(client, f"/api/prints/history?limit=2&before={page['prints'][-1]['id']}")
    assert [p["name"] for p in page["prints"]] == ["0"] and not page["more"]


# ---------- Base, sauvegarde ----------

def test_migration_from_the_normal_module(client):
    s = spool(client, "AMS1-2")
    raw = sqlite3.connect(client.data_dir / "filaments.db")
    raw.executescript("DROP TABLE IF EXISTS print_notes; DROP TABLE IF EXISTS unanswered_prints; DROP TABLE IF EXISTS seen_prints; DROP TABLE IF EXISTS print_line_settings; DROP TABLE IF EXISTS print_conditions; DROP TABLE IF EXISTS failed_prints; DROP TABLE IF EXISTS print_results; DROP TABLE IF EXISTS unsure_empty; DROP TABLE IF EXISTS ran_out_lines; "
                      "DROP TABLE IF EXISTS spool_chips; DROP TABLE print_lines; DROP TABLE prints; DROP TABLE printer_places; DROP TABLE printers;"
                      "UPDATE settings SET value = '2' WHERE key = 'external_slots'; PRAGMA user_version = 11;")
    raw.close()
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 12
    assert conn.execute("SELECT location FROM spools WHERE id = ?", (s["id"],)).fetchone()[0] == "AMS1-2"
    conn.close()
    p, = client.get("/api/printers").json()
    assert (p["ams4"], p["external"], prints(client)) == (2, 2, [])


def test_backup_keeps_prints_and_older_backup_keeps_the_watch(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, trays=TWO)
    archive = client.get("/api/backup").content
    client.post(f"/api/prints/{prints(client)[0]['id']}/ignore")
    send = lambda data: client.post("/api/backup", files={"file": ("s.zip", data, "application/zip")})
    assert send(archive).status_code == 200
    assert prints(client)[0]["lines"][0]["spool_id"] == a["id"]
    settings(client, print_mode="auto")
    payload = json.loads(zipfile.ZipFile(io.BytesIO(archive)).read("backup.json"))
    for t in ("prints", "print_lines", "print_conditions", "print_line_settings", "printers", "printer_places"):
        payload["tables"].pop(t, None)
    payload["tables"]["settings"] = [r for r in payload["tables"]["settings"] if r["key"] != "print_mode"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    r = send(buf.getvalue())
    assert r.status_code == 200, r.text
    assert prints(client) == [] and client.get("/api/printers").json()[0]["watch"]["device"] == PRINTER
    assert client.get("/api/settings").json()["print_mode"] == "auto"


def test_restoring_forgets_the_print_in_progress(client, follow):
    archive = client.get("/api/backup").content
    follow(sensors("running", 50, 49.8, TWO))
    client.post("/api/backup", files={"file": ("s.zip", archive, "application/zip")})
    assert follow(sensors("finish", 100, 49.8, TWO)) == 0


def test_weight_of_a_length(client):
    a = spool(client, filament={"material": "ABS"})
    assert get(client, f"/api/prints/weight?spool_id={a['id']}&mm=10000") == {"grams": 25}
    assert client.get("/api/prints/weight?spool_id=99&mm=10").status_code == 404


# ---------- Ce que l'imprimante voit dans chaque place ----------

def tray(slot, **more):
    return ("P1S_1_AMS_1", {"slot": slot, "active": False, "empty": False, "type": "PLA", "color": "#1C1C1CFF", "colors": 1, **more})


def test_live_shows_what_is_in_each_place_even_at_rest(client, follow):
    follow(sensors("idle", parts=[tray(1, remain=62, remain_enabled=True, tag_uid="2E1E33A300000100"),
                                  tray(2, empty=True, type="Empty", color="#00000000"), tray(3, type="", unknown=True),
                                  ("P1S_1_ExternalSpool", {"empty": True, "type": "Empty"})]))
    l, = get(client, "/api/prints/live")
    assert l["trays"] == {
        "AMS1-1": {"empty": False, "type": "PLA", "color": "#1C1C1C", "percent": 62, "grams": None},
        "AMS1-2": {"empty": True, "type": None, "color": None, "percent": None, "grams": None},
        "AMS1-3": {"empty": False, "type": None, "color": None, "percent": None, "grams": None}}  # l'externe non réglé : rien à dire
    assert l["doubts"] == []


def test_ams_not_declared_is_told(client, follow):
    follow(sensors("idle", parts=[("P1S_1_AMS_128", {"slot": 1, "empty": False, "type": "PLA"}), ("P1S_1_AMS_3", {"slot": 1, "empty": False}),
                                  ("P1S_1_AMS_3", {"slot": 2, "empty": False}), ("P1S_1_AMS_4", {"slot": 2, "empty": True})]))
    assert doubts(client) == [("absente", "AMS 3"), ("absente", "AMS HT 1")]
    key = get(client, "/api/prints/live")[0]["doubts"][0]["key"]
    client.post("/api/prints/doubts/ok", json={"key": key})  # laissé de côté exprès : ne plus en parler
    assert doubts(client) == [("absente", "AMS HT 1")]


def test_accepting_an_ams_on_one_printer_keeps_it_for_the_other(client):
    from app.db import connect
    from app.services import print_trays
    reading = {"loaded": {"AMS 3 Tray 1": {"empty": False, "type": "PLA"}}}
    conn = connect(client.app.state.data_dir)
    try:
        first, second = (print_trays.undeclared(conn, i, reading)[0]["key"] for i in (1, 2))
        assert first != second
    finally:
        conn.close()


@pytest.mark.parametrize("state", ["offline", "unavailable", "unknown"])
def test_nothing_is_shown_of_a_printer_that_is_off(client, follow, state):
    follow(sensors(state, parts=[tray(1, remain=62, remain_enabled=True, tag_uid="2E1E33A300000100"), ("P1S_1_AMS_3", {"slot": 1, "empty": False})]))
    for l in get(client, "/api/prints/live"):
        assert l["trays"] == {} and l["doubts"] == []
    assert matches(client) == []


def test_translucent_spools_match_after_the_right_colors(client, follow):
    new = lambda color, hex_, **more: spool(client, "STOCK", color, {"color_hex": hex_, "material": "PLA", **more})["id"]
    clear, black = new("Fumé", "#FFFFFF", translucent=True), new("Noir", "#1C1C1C")
    follow(sensors("idle", parts=[tray(1)]))
    assert matches(client) == [black, clear]  # leur couleur notée ne dit pas grand-chose : proposées, mais en dernier


def test_place_without_a_recorded_spool_is_no_longer_a_warning(client, follow):
    for _ in range(2):
        follow(sensors("idle", parts=[tray(1)]))
    assert get(client, "/api/prints/live")[0]["doubts"] == []


def matches(client, location="AMS1-1"):
    return get(client, f"/api/prints/matches?location={location}")


def test_matching_spools_closest_color_first(client, follow):
    client.post("/api/materials", json={"name": "PLA-CF"})
    new = lambda color, hex_, material="PLA", location="STOCK": spool(client, location, color, {"color_hex": hex_, "material": material})["id"]
    grey, black, plus = new("Gris foncé", "#404040"), new("Noir", "#1C1C1C"), new("Noir", "#1C1C1C", "PLA-CF")
    new("Blanc", "#FFFFFF"), new("Noir", "#1C1C1C", "PETG"), new("Noir", "#1C1C1C", location="AMS1-4")
    follow(sensors("idle", parts=[tray(1), tray(2, colors=3), tray(3, empty=True)]))
    client.post(f"/api/spools/{plus}/remaining", json={"mode": "net", "value": 500})
    assert matches(client) == [plus, black, grey]  # à couleur égale, l'entamée d'abord
    assert len(matches(client, "AMS1-2")) == 4  # plusieurs couleurs : la matière seulement
    assert matches(client, "AMS1-3") == [] and matches(client, "AMS1-4") == [] and matches(client, "STOCK") == []


# ---------- Ce que l'impression en cours utilise ----------

def uses(client):
    return [(u["place"], u["label"] and u["label"].split()[-1], u["grams"]) for u in get(client, "/api/prints/live")[0]["uses"]]


def test_live_tells_which_spools_are_used_and_the_planned_grams(client, follow):
    spool(client, "AMS1-2")
    follow(sensors("running", 12, 49.8, TWO))
    assert uses(client) == [("AMS 1 · 2", "Noir", 42), ("AMS 1 · 4", None, 8)]
    follow(sensors("finish", 100, 49.8, TWO))
    assert uses(client) == []


def test_live_names_the_spool_in_use_when_the_weight_is_unknown(client, follow):
    spool(client, "AMS1-2")
    follow(sensors("running", 12, 0, parts=[tray(2, active=True)]))
    assert uses(client) == [("AMS 1 · 2", "Noir", None)]


def test_live_with_a_length_only_names_the_only_spool(client, follow):
    client.put(f"/api/printers/{first_printer(client)}", json={"name": "Voron", "ams4": 0, "external": 1})
    spool(client, "EXT")
    follow(klipper("printing", 40, "piece.gcode", 4))
    assert uses(client) == [("Voron", "Noir", None)]


# ---------- Image du modèle, caméra, humidité ----------

with_media = pytest.mark.skipif(not hasattr(ha_printers, "MEDIA"), reason="image et humidité absentes de ce module")
COVER, CAMERA = "/image_proxy/image.p1s_image_du_modele", "/camera_proxy/camera.p1s_camera"


def drawing(size=(512, 512), color=(200, 30, 30, 255), mode="RGBA"):
    out = io.BytesIO()
    Image.new(mode, size, color[:len(mode)]).save(out, "PNG")
    return out.getvalue()


def opened(r):
    assert r.status_code == 200, r.text
    return Image.open(io.BytesIO(r.content))


@with_media
def test_live_gives_the_humidity_of_declared_ams(client, follow):
    follow(sensors("idle") + [ams_humidity("X2D_1_AMS_1", 18), ams_humidity("X2D_1_AMS_4", 40)])
    assert get(client, "/api/prints/live")[0]["humidity"] == {"AMS1-1": 18}  # l'AMS 4 n'est pas déclaré


def color_of(client, url):
    return opened(client.get("/" + url)).convert("RGB").getpixel((5, 5))


def cover(ha, color, at="10"):
    """Home Assistant montre cette image, arrivée à cette heure."""
    ha.files[COVER] = drawing(color=(*color, 255))
    return media(cover=f"2026-12-24T{at}:00:00+00:00")


RED, BLUE = (200, 30, 30), (30, 30, 200)


@with_media
def test_picture_of_the_print_is_small_and_keeps_its_transparency(client, ha, follow):
    ha.files[COVER] = drawing(color=(0, 0, 0, 0))
    follow(sensors("running", 5) + media())
    r = client.get("/" + get(client, "/api/prints/live")[0]["picture"])
    img = opened(r)
    assert max(img.size) <= 256 and img.convert("RGBA").getpixel((5, 5))[3] == 0
    assert "max-age" in r.headers["cache-control"] and ("Bearer jeton" in {a[2] for a in ha.asked if a[0] == COVER})


@with_media
def test_picture_is_asked_once_and_again_when_it_changes(client, ha, follow):
    follow(sensors("running", 5) + cover(ha, RED))
    first = get(client, "/api/prints/live")[0]["picture"]
    follow(sensors("running", 6) + media())
    assert [a[0] for a in ha.asked].count(COVER) == 1 and get(client, "/api/prints/live")[0]["picture"] == first
    follow(sensors("running", 7) + cover(ha, BLUE, "11"))
    second = get(client, "/api/prints/live")[0]["picture"]
    assert second != first and color_of(client, second) == BLUE


@with_media
def test_each_print_to_check_shows_its_own_piece(client, ha, follow):
    follow(sensors("running", 60, 40, name="Casque") + cover(ha, RED))
    follow(sensors("finish", 100, 40, name="Casque") + media())
    follow(sensors("running", 5, 40, name="Vase") + cover(ha, BLUE, "12"))
    p, = prints(client)
    assert color_of(client, p["picture"]) == RED
    assert color_of(client, get(client, "/api/prints/live")[0]["picture"]) == BLUE
    follow(sensors("finish", 100, 40, name="Vase") + media(cover="2026-12-24T12:00:00+00:00"))
    assert [(x["name"], color_of(client, x["picture"])) for x in prints(client)] == [("Vase", BLUE), ("Casque", RED)]


@with_media
def test_next_print_does_not_take_the_picture_of_the_one_before(client, ha, follow):
    """Impression suivante lancée sans que la fin soit vue, et Home Assistant montre encore l'ancienne image."""
    follow(sensors("running", 80, 40, name="Casque") + cover(ha, RED))
    follow(sensors("running", 2, 90, name="Vase") + media())
    assert get(client, "/api/prints/live")[0]["picture"] is None
    assert color_of(client, prints(client)[0]["picture"]) == RED
    follow(sensors("finish", 100, 90, name="Vase") + media())
    assert [x["picture"] is None for x in prints(client)] == [True, False]


@with_media
def test_new_name_not_yet_sure_does_not_change_the_picture(client, ha, follow):
    follow(sensors("running", 80, 40, name="Casque") + cover(ha, RED))
    follow(sensors("running", "unknown", 90, name="Vase") + cover(ha, BLUE, "12"))
    follow(sensors("running", 2, 90, name="Vase") + media(cover="2026-12-24T12:00:00+00:00"))
    assert color_of(client, prints(client)[0]["picture"]) == RED
    assert color_of(client, get(client, "/api/prints/live")[0]["picture"]) == BLUE


@with_media
def test_print_without_picture_or_from_another_backup(client, ha, follow):
    finished(follow)
    p, = prints(client)
    assert p["picture"] is None and client.get(f"/api/prints/{p['id']}/picture").status_code == 404
    assert client.get("/api/prints/999/picture").status_code == 404
    follow(sensors("running", 60, 40, name="Casque") + cover(ha, RED))
    follow(sensors("finish", 100, 40, name="Casque") + media())
    p = prints(client)[0]
    conn = connect(client.data_dir)  # sauvegarde restaurée : le même numéro désigne une autre impression
    conn.execute("UPDATE prints SET ended_at = '2026-01-01T10:00:00' WHERE id = ?", (p["id"],))
    conn.commit()
    conn.close()
    assert prints(client)[0]["picture"] is None


def pieces(client):
    return sorted(int(f.name.split("-")[0]) for f in (client.data_dir / "prints").glob("[0-9]*.png"))


def printed(client, ha, follow, *spools):
    """Une impression suivie avec son image, puis retirée de ces bobines."""
    printed.count += 1
    name = f"Pièce {printed.count}"
    follow(sensors("running", 60, 40, name=name) + cover(ha, RED, f"{printed.count % 24:02}"))
    follow(sensors("finish", 100, 40, name=name) + media(cover="unavailable"))
    p = prints(client)[0]
    if spools:
        assert apply(client, p["id"], *((s, 5) for s in spools)).status_code == 200
    return p["id"]


printed.count = 0


def finish(client, s):
    assert client.post(f"/api/spools/{s['id']}/finish").status_code == 200


@with_media
def test_pictures_are_kept_until_the_spools_are_finished(client, ha, follow, monkeypatch):
    from app.services import print_pictures
    monkeypatch.setattr(print_pictures, "KEPT", 2)
    done, sold, used, other = (spool(client, color=c) for c in ("Noir", "Vert", "Rouge", "Bleu"))
    printed(client, ha, follow, done)
    printed(client, ha, follow, sold)
    shared, still_used = printed(client, ha, follow, done, used), printed(client, ha, follow, used)
    waiting = printed(client, ha, follow)
    recent = printed(client, ha, follow, other)
    for s in (done, other):
        finish(client, s)
    assert client.post(f"/api/spools/{sold['id']}/exit", json={"type": "vendue", "sale_price_cents": 500}).status_code == 200
    last = printed(client, ha, follow)
    # `recent` reste, même bobine finie : elle peut l'être par erreur
    assert pieces(client) == [shared, still_used, waiting, recent, last]


@with_media
def test_number_of_pictures_is_limited(client, ha, follow, monkeypatch):
    from app.services import print_pictures
    monkeypatch.setattr(print_pictures, "KEPT", 1)
    monkeypatch.setattr(print_pictures, "MOST", 2)
    s = spool(client)
    waiting = printed(client, ha, follow)
    ids = [printed(client, ha, follow, s) for _ in range(4)]  # le nettoyage de la quatrième la voit encore à valider
    assert pieces(client) == [waiting, *ids[1:]]


@with_media
def test_history_and_spool_show_the_piece(client, ha, follow):
    s = spool(client)
    first = printed(client, ha, follow, s)
    client.post("/api/prints", json={"name": "À la main", "lines": [{"spool_id": s["id"], "grams": 3}]})
    for shown in (history(client)["prints"], get(client, f"/api/prints/by-spool/{s['id']}")["prints"]):
        assert [(p["name"], p["picture"] is None) for p in shown] == [("À la main", True), (f"Pièce {printed.count}", False)]
        assert shown[1]["id"] == first and color_of(client, shown[1]["picture"]) == RED


@with_media
def test_print_cancelled_at_once_leaves_no_picture_to_the_next(client, ha, follow):
    follow(sensors("running", 0, 40, name="Casque") + cover(ha, RED))
    follow(sensors("failed", 0, 40, name="Casque") + media())
    follow(sensors("running", 5, 40, name="Vase") + media(cover="unavailable"))
    assert get(client, "/api/prints/live")[0]["picture"] is None
    follow(sensors("finish", 100, 40, name="Vase") + media(cover="unavailable"))
    assert [x["picture"] for x in prints(client)] == [None]


@with_media
def test_trouble_with_pictures_never_records_a_print_twice(client, ha, follow, monkeypatch):
    from app.services import print_pictures
    follow(sensors("running", 60, 40) + cover(ha, RED))
    (client.data_dir / "prints" / "1 copie.png").write_bytes(b"")  # fichier posé à la main : laissé là
    monkeypatch.setattr(print_pictures, "print_file", lambda *a: 1 / 0)
    for _ in range(2):
        watch_prints(client.data_dir)
        follow(sensors("finish", 100, 40) + media())
    monkeypatch.undo()
    conn = connect(client.data_dir)
    assert conn.execute("SELECT COUNT(*) FROM prints").fetchone()[0] == 1
    conn.close()
    assert (client.data_dir / "prints" / "1 copie.png").exists()


@with_media
def test_camera_is_never_kept_by_the_browser(client, ha, follow):
    follow(sensors("running", 5) + media())
    ha.files[CAMERA] = drawing((1920, 1080), (90, 90, 90), "RGB")
    r = client.get("/" + get(client, "/api/prints/live")[0]["camera"])
    assert opened(r).size == (1280, 720) and r.headers["cache-control"] == "no-store"


@with_media
def test_camera_placeholder_of_the_integration_is_not_a_picture(client, ha, follow):
    """Caméra injoignable : ha-bambulab rend un carré noir avec un point d'exclamation rouge."""
    follow(sensors("running", 5) + media())
    img = Image.new("RGB", (320, 240))
    img.paste((255, 0, 0), (155, 90, 165, 150))
    out = io.BytesIO()
    img.save(out, "JPEG")
    ha.files[CAMERA] = out.getvalue()
    assert client.get("/" + get(client, "/api/prints/live")[0]["camera"]).status_code == 404


@with_media
@pytest.mark.parametrize("answer", [None, b"pas une image"])
def test_picture_that_does_not_come(client, ha, follow, answer):
    if answer:
        ha.files.update({COVER: answer, CAMERA: answer})
    follow(sensors("running", 5) + media())
    l, = get(client, "/api/prints/live")
    assert l["picture"] is None and client.get("/" + l["camera"]).status_code == 404
    follow(sensors("running", 6) + cover(ha, RED))  # demandée de nouveau
    assert color_of(client, get(client, "/api/prints/live")[0]["picture"]) == RED


@with_media
def test_no_picture_without_a_print(client, ha, follow):
    ha.files.update({COVER: drawing(), CAMERA: drawing()})
    follow(sensors("idle") + media())
    l, = get(client, "/api/prints/live")
    assert (l["picture"], l["camera"]) == (None, None)
    printer = first_printer(client)
    assert [client.get(f"/api/prints/live/{printer}/{k}").status_code for k in ("picture", "camera")] == [404, 404]
    follow(sensors("running", 5))  # imprimante sans image ni caméra
    l, = get(client, "/api/prints/live")
    assert (l["picture"], l["camera"], l["humidity"]) == (None, None, {})


@with_media
def test_state_kept_by_an_older_version(client, ha, follow):
    follow(sensors("running", 5))
    path = client.data_dir / "print_watch.json"
    states = json.loads(path.read_text())
    for s in states.values():
        for k in ("humidity", "picture", "camera"):
            del s["now"][k]
        s.pop("cover", None)
    path.write_text(json.dumps(states))
    l, = get(client, "/api/prints/live")
    assert (l["picture"], l["camera"], l["humidity"]) == (None, None, {})
    follow(sensors("running", 6) + cover(ha, RED))  # et le suivi reprend avec cet état
    assert color_of(client, get(client, "/api/prints/live")[0]["picture"]) == RED
