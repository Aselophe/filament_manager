"""Bobine à 0 g selon le calcul : « Terminée » seulement si la personne le confirme, ou si l'AMS l'a vue se vider."""
import io
import json
import zipfile

import pytest

from conftest import ADDON_DIR

if "unsure_empty" not in (ADDON_DIR / "app" / "schema.sql").read_text(encoding="utf-8"):
    pytest.skip("module qui termine une bobine dès 0 g", allow_module_level=True)

from app.db import SCHEMA_VERSION, connect  # noqa: E402
from ha_sensors import sensors  # noqa: E402
from test_prints import A2, apply, follow, get, ha, prints, settings, spool  # noqa: E402,F401 (follow, ha : fixtures)


def state(client, s):
    out = get(client, f"/api/spools/{s['id']}")
    return out["status"], out["remaining_g"], out["location"]


def note(client, s, value, mode="net"):
    r = client.post(f"/api/spools/{s['id']}/remaining", json={"mode": mode, "value": value})
    assert r.status_code == 200, r.text


def finish(client, s):
    assert client.post(f"/api/spools/{s['id']}/finish").status_code == 200


UNSURE = ("entamee", 0, "AMS1-2")
FINISHED = ("terminee", 0, "STOCK")


# ---------- À la main ----------

@pytest.mark.parametrize("mode", ["net", "percent"])
def test_zero_typed_by_hand_stays_in_place(client, mode):
    s = spool(client, "AMS1-2")
    note(client, s, 0, mode)
    assert state(client, s) == UNSURE
    assert s["id"] in [x["id"] for x in get(client, "/api/spools?location=AMS1-2")]


def test_the_person_confirms(client):
    s = spool(client, "AMS1-2")
    note(client, s, 0)
    finish(client, s)
    assert state(client, s) == FINISHED


def test_confirming_counts_even_after_a_later_dated_reading(client):
    s = spool(client, "AMS1-2")
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 0, "at": "2099-01-01T12:00:00"})
    finish(client, s)
    assert state(client, s) == FINISHED


def test_finished_date_is_the_confirmation(client):
    s = spool(client)
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 0, "at": "2026-12-05"})
    client.post(f"/api/spools/{s['id']}/finish", json={"at": "2026-12-09"})
    assert get(client, f"/api/spools/{s['id']}")["finished_at"] == "2026-12-09T12:00:00"


def test_there_is_some_left_after_all(client):
    s = spool(client, "AMS1-2")
    note(client, s, 0)
    note(client, s, 200)
    assert state(client, s) == ("entamee", 200, "AMS1-2")


def test_it_can_be_moved_while_unsure(client):
    s = spool(client, "AMS1-2")
    note(client, s, 0)
    assert client.put(f"/api/spools/{s['id']}/location", json={"location": "AMS1-3"}).status_code == 200
    assert state(client, s) == ("entamee", 0, "AMS1-3")


def test_correcting_a_reading(client):
    s = spool(client, "AMS1-2")
    note(client, s, 300)
    event = get(client, f"/api/spools/{s['id']}/events")[0]
    put = lambda g, at=event["at"]: client.put(f"/api/events/{event['id']}", json={"at": at, "remaining_g": g})
    assert put(0).status_code == 200
    assert state(client, s) == UNSURE
    assert put(50).status_code == 200
    assert state(client, s) == ("entamee", 50, "AMS1-2")


def test_changing_the_date_of_a_confirmed_end_keeps_it_finished(client):
    s = spool(client, "AMS1-2")
    finish(client, s)
    event = get(client, f"/api/spools/{s['id']}/events")[0]
    assert client.put(f"/api/events/{event['id']}", json={"at": "2026-12-20", "remaining_g": 0}).status_code == 200
    assert state(client, s) == FINISHED


def test_deleting_the_confirmation_makes_it_unsure_again(client):
    s = spool(client, "AMS1-2")
    note(client, s, 0)
    finish(client, s)
    last = get(client, f"/api/spools/{s['id']}/events")[-1]
    assert client.delete(f"/api/events/{last['id']}").status_code == 200
    assert state(client, s)[:2] == ("entamee", 0)


# ---------- Impressions ----------

def tray(slot=2, empty=False, active=True):
    return ("P1S_1_AMS_1", {"slot": slot, "active": active, "empty": empty, "type": "Empty" if empty else "PLA",
                            "color": "#00000000" if empty else "#1C1C1CFF", "colors": 1, "tag_uid": "0" * 16})


@pytest.fixture
def run(client, follow):  # noqa: F811
    """Une impression de 40 g sur AMS1-2 : `steps` = (état de l'imprimante, place) à chaque lecture, puis la fin."""
    def go(*steps, end=tray(empty=True, active=False)):
        for i, (status, part) in enumerate(steps):
            follow(sensors(status, 10 + i, 40, {A2: 40}, parts=[part]))
        assert follow(sensors("finish", 100, 40, {A2: 40}, parts=[end])) == 1
        return prints(client)[0]
    return go


FULL, OUT = ("running", tray()), ("running", tray(empty=True, active=False))


def black(client, left):
    s = spool(client, "AMS1-2", "Noir", {"color_hex": "#1C1C1C"})
    note(client, s, left)
    return s


def test_a_validated_print_down_to_zero_is_unsure(client, run):
    s = black(client, 30)
    p = run(FULL, FULL, end=tray(active=False))
    assert apply(client, p["id"], (s, 40)).status_code == 200
    assert state(client, s) == UNSURE


def test_the_ams_saw_it_run_out(client, run):
    s = black(client, 30)
    p = run(FULL, FULL, OUT, ("pause", tray(empty=True, active=False)))
    assert p["lines"][0]["ran_out"] is True
    assert state(client, s) == ("entamee", 30, "AMS1-2")  # rien avant la validation
    apply(client, p["id"], (s, 40))
    assert state(client, s) == FINISHED


def test_already_at_zero_then_the_ams_sees_it_run_out(client, run):
    s = black(client, 0)
    p = run(FULL, FULL, OUT, OUT)
    apply(client, p["id"], (s, 40))
    assert state(client, s) == FINISHED
    assert client.post(f"/api/prints/{p['id']}/undo").status_code == 200
    assert state(client, s)[:2] == ("entamee", 0)


def test_ran_out_but_the_count_says_there_is_some_left(client, run):
    s = black(client, 500)
    p = run(FULL, FULL, OUT, OUT)
    assert p["lines"][0]["ran_out"] is True
    apply(client, p["id"], (s, 40))
    assert state(client, s) == ("entamee", 460, "AMS1-2")


@pytest.mark.parametrize("steps", [
    [FULL, FULL],  # vide seulement après la fin : retirée
    [FULL, FULL, OUT],  # une seule lecture
    [FULL, FULL, OUT, FULL],  # raté de l'AMS
    [FULL, FULL, OUT, OUT, FULL],  # de nouveau là : démêlée, puis remise
    [FULL, ("pause", tray()), ("pause", tray(empty=True, active=False)), OUT],  # retirée pendant une pause
    [("running", tray(active=False)), ("running", tray(active=False)), OUT, OUT],  # ne servait pas à ce moment
])
def test_an_empty_place_alone_proves_nothing(client, run, steps):
    s = black(client, 30)
    p = run(*steps)
    assert p["lines"][0]["ran_out"] is False
    apply(client, p["id"], (s, 40))
    assert state(client, s) == UNSURE


def test_another_spool_noted_meanwhile_is_not_the_one_that_ran_out(client, follow):  # noqa: F811
    black(client, 30)
    for status, part in (FULL, FULL, OUT, OUT):
        follow(sensors(status, 10, 40, {A2: 40}, parts=[part]))
    new = spool(client, "AMS1-2", "Noir")
    follow(sensors("finish", 100, 40, {A2: 40}, parts=[tray(active=False)]))
    line = prints(client)[0]["lines"][0]
    assert (line["spool_id"], line["ran_out"]) == (new["id"], False)


def test_the_next_print_starts_without_it(client, run):
    s = black(client, 30)
    p = run(FULL, FULL, OUT, OUT)
    apply(client, p["id"], (s, 0), (s, 10))
    note(client, s, 20)
    client.put(f"/api/spools/{s['id']}/location", json={"location": "AMS1-2"})
    p = run(FULL, FULL, end=tray(active=False))
    assert p["lines"][0]["ran_out"] is False


def test_a_gap_between_looks_proves_nothing(client, follow, monkeypatch):  # noqa: F811
    """Module arrêté deux heures : la bobine a pu être retirée entre-temps."""
    from app.services import prints as watcher
    s = black(client, 30)
    clock = [1_000_000.0]
    monkeypatch.setattr(watcher.time, "time", lambda: clock[0])
    for wait, (status, part) in ((30, FULL), (30, FULL), (7200, OUT), (30, OUT)):
        clock[0] += wait
        follow(sensors(status, 10, 40, {A2: 40}, parts=[part]))
    follow(sensors("finish", 100, 40, {A2: 40}, parts=[tray(empty=True, active=False)]))
    line = prints(client)[0]["lines"][0]
    assert (line["spool_id"], line["ran_out"]) == (s["id"], False)


def test_typing_zero_on_a_finished_spool_keeps_it_finished(client):
    s = spool(client, "AMS1-2")
    finish(client, s)
    note(client, s, 0)
    assert state(client, s) == FINISHED


def test_a_backdated_confirmation_counts(client):
    s = spool(client, "AMS1-2")
    note(client, s, 0)
    assert client.post(f"/api/spools/{s['id']}/finish", json={"at": "2026-01-01"}).status_code == 200
    assert state(client, s) == FINISHED


def test_undo_never_drops_a_correction(client, run):
    s = black(client, 0)
    p = run(FULL, FULL, OUT, OUT)
    apply(client, p["id"], (s, 40))
    event = get(client, f"/api/spools/{s['id']}/events")[-1]
    client.put(f"/api/events/{event['id']}", json={"at": event["at"], "remaining_g": 200})
    assert client.post(f"/api/prints/{p['id']}/undo").status_code == (200 if SCHEMA_VERSION >= 18 else 409)
    assert state(client, s)[1] == 200


def test_the_spool_chosen_instead_did_not_run_out(client, run):
    s = black(client, 30)
    p = run(FULL, FULL, OUT, OUT)
    client.delete(f"/api/spools/{s['id']}")
    other = spool(client, "AMS1-3", "Blanc", initial_net_g=20)
    apply(client, p["id"], (other, 40))
    assert state(client, other) == ("entamee", 0, "AMS1-3")


# ---------- Base et sauvegardes ----------

def test_migration_keeps_finished_spools(tmp_path):
    from test_db import _old_db
    raw = _old_db(tmp_path, 7)
    raw.execute("INSERT INTO brands(id, name) VALUES (90, 'B')")
    raw.execute("INSERT INTO filaments(id, brand_id, model, material_id, color_name, color_hex, nominal_net_g)"
                " VALUES (90, 90, 'M', 1, 'Rouge', '#FF0000', 1000)")
    raw.execute("INSERT INTO spools(id, filament_id, purchase_date, initial_net_g, location, created_at)"
                " VALUES (1, 90, '2026-01-01', 1000, 'STOCK', '2026-01-01T12:00:00')")
    raw.execute("INSERT INTO remaining_events(spool_id, at, remaining_g) VALUES (1, '2026-02-01T12:00:00', 0)")
    raw.commit()
    raw.close()
    conn = connect(tmp_path)
    from app.routers._common import spool_state
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert spool_state(conn, conn.execute("SELECT * FROM spools").fetchone()).status == "terminee"
    conn.close()


def restore(client, change=lambda tables: None):
    with zipfile.ZipFile(io.BytesIO(client.get("/api/backup").content)) as zf:
        payload = json.loads(zf.read("backup.json"))
    change(payload["tables"])
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    r = client.post("/api/backup", files={"file": ("a.zip", out.getvalue())})
    assert r.status_code == 200, r.text


def test_a_backup_keeps_unsure_spools_in_place(client):
    unsure, done = spool(client, "AMS1-2"), spool(client, "AMS1-3", "Blanc")
    note(client, unsure, 0)
    finish(client, done)
    restore(client)
    assert (state(client, unsure), state(client, done)) == (UNSURE, FINISHED)


def test_an_older_backup_finishes_at_zero(client):
    s = spool(client, "AMS1-2")
    note(client, s, 0)

    def older(tables):
        del tables["unsure_empty"], tables["ran_out_lines"]
    restore(client, older)
    assert state(client, s) == FINISHED
