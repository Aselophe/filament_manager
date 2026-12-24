"""Bobines Bambu Lab reconnues par leur puce : retenir, noter toute seule à sa place, signaler un désaccord."""
import io
import json
import sqlite3
import zipfile

import pytest

from conftest import ADDON_DIR

if not (ADDON_DIR / "app" / "services" / "print_chips.py").is_file():
    pytest.skip("module sans reconnaissance des puces", allow_module_level=True)

from app.db import SCHEMA_VERSION, connect  # noqa: E402
from app.services import ha_printers  # noqa: E402
from ha_sensors import OTHER, sensors  # noqa: E402
from test_prints import follow, get, ha, prints, spool, watch  # noqa: E402,F401 (follow, ha : fixtures)

A, B, C = "A" * 32, "B" * 32, "C" * 32


def tray(slot, chip=None, **more):
    return ("P1S_1_AMS_1", {"slot": slot, "active": False, "empty": False, "type": "PLA", "color": "#1C1C1CFF", "colors": 1,
                            "tag_uid": "2E1E33A300000100" if chip else "0" * 16, "tray_uuid": chip or "0" * 32, **more})


def gone(slot):
    return ("P1S_1_AMS_1", {"slot": slot, "empty": True, "type": "Empty", "color": "#00000000", "tag_uid": "", "tray_uuid": ""})


def black(client, location="STOCK", **filament):
    return spool(client, location, "Noir", {"color_hex": "#1C1C1C", **filament})["id"]


def place(client, spool_id, location):
    r = client.put(f"/api/spools/{spool_id}/location", json={"location": location})
    assert r.status_code == 200, r.text


def where(client, *ids):
    return [get(client, f"/api/spools/{i}")["location"] for i in ids]


def known(client, spool_id):
    return get(client, f"/api/spools/{spool_id}")["chip"]


def live(client):
    return get(client, "/api/prints/live")[0]


def doubts(client):
    return [(d["kind"], d["place"], d.get("recognised")) for d in live(client)["doubts"]]


@pytest.fixture
def see(follow):  # noqa: F811
    """Une lecture (ou `times`) au repos, avec ces places."""
    def look(*parts, times=1, status="idle"):
        for _ in range(times):
            follow(sensors(status, parts=parts))
    return look


@pytest.fixture
def learned(client, see):
    """Bobine noire dont la puce A est retenue, notée en AMS1-1."""
    s = black(client, "AMS1-1")
    see(tray(1, A), times=2)
    assert known(client, s)
    return s


# ---------- Lire ----------

def test_the_chip_is_read_with_the_tray():
    assert "'tray_uuid'" in ha_printers.TEMPLATE
    chip = lambda more: ha_printers._chip(more)
    assert chip({"tray_uuid": "ab" * 16}) == "AB" * 16
    for nothing in ({}, {"tray_uuid": None}, {"tray_uuid": ""}, {"tray_uuid": "0" * 32}, {"tray_uuid": 0}, {"tray_uuid": "unknown"}):
        assert chip(nothing) is None


# ---------- Retenir ----------

def test_chip_is_learned_after_two_looks(client, see):
    s = black(client, "AMS1-1")
    see(tray(1, A))
    assert not known(client, s)  # on est peut-être en train de changer la bobine
    see(tray(1, A))
    assert known(client, s) and where(client, s) == ["AMS1-1"]


@pytest.mark.parametrize("filament,seen", [
    ({"brand": "Azure Film"}, {}), ({"material": "PETG"}, {}), ({"color_hex": "#FFFFFF"}, {}), ({}, {"type": ""})])
def test_chip_is_not_learned_when_the_spool_may_be_another(client, see, filament, seen):
    s = black(client, "AMS1-1", **filament)
    see(tray(1, A, **seen), times=3)
    assert not known(client, s)


def test_chip_is_learned_once_the_difference_is_said_normal(client, see):
    s = black(client, "AMS1-1", color_hex="#FFFFFF")  # couleur mal saisie dans la référence
    see(tray(1, A), times=2)
    assert doubts(client) == [("couleur", "AMS 1 · 1", None)] and not known(client, s)
    client.post("/api/prints/doubts/ok", json={"key": live(client)["doubts"][0]["key"]})
    see(tray(1, A))
    assert known(client, s)


def test_chip_gives_the_exact_color_even_for_two_shades(client, see):
    """Avec une puce, la couleur lue est celle du fabricant : l'écart entre deux bleus reste dit, et la puce n'est pas associée seule."""
    s = black(client, "AMS1-1", color_hex="#0000FF")
    see(tray(1, A, color="#5B9BDCFF"), times=2)
    assert doubts(client) == [("couleur", "AMS 1 · 1", None)] and not known(client, s)
    if "chip" in live(client)["doubts"][0]:
        assert live(client)["doubts"][0]["chip"] is True


# ---------- Reconnaître ----------

def test_known_spool_is_put_where_the_ams_sees_it(client, see, learned):
    place(client, learned, "STOCK")
    see(gone(1), times=2)
    see(gone(1), tray(3, A))
    assert where(client, learned) == ["AMS1-3"]
    assert live(client)["trays"]["AMS1-3"]["known"] and live(client)["spools"] == {"AMS1-3": learned}


def test_the_spool_that_was_there_goes_to_stock(client, see, learned):
    see(gone(1))
    place(client, learned, "STOCK")
    other = black(client, "AMS1-2")
    see(gone(1), tray(2, A))
    assert where(client, learned, other) == ["AMS1-2", "STOCK"]


def test_two_swapped_spools_both_follow(client, see):
    one, two = black(client, "AMS1-1"), black(client, "AMS1-2")
    see(tray(1, A), tray(2, B), times=2)
    see(tray(1, B), tray(2, A))
    assert where(client, one, two) == ["AMS1-2", "AMS1-1"]


def test_a_choice_made_by_hand_is_kept(client, see, learned):
    other = black(client)
    place(client, other, "AMS1-1")  # dans l'application avant de changer la bobine dans l'AMS
    see(tray(1, A), times=3)
    assert where(client, learned, other) == ["STOCK", "AMS1-1"] and not known(client, other)
    see(tray(1, B), times=2)
    assert where(client, other) == ["AMS1-1"] and known(client, other) and doubts(client) == []


def test_printer_turned_off_and_on_moves_nothing(client, see, learned):
    other = black(client)
    place(client, other, "AMS1-1")
    see(tray(1, A))
    see(status="offline")
    see(tray(1, A))
    assert where(client, other) == ["AMS1-1"]


def test_finished_spool_never_comes_back_and_keeps_its_chip(client, see, learned):
    client.post(f"/api/spools/{learned}/finish", json={})
    other = black(client, "AMS1-1")  # « Terminée », puis la nouvelle notée avant l'échange dans l'AMS
    see(tray(1, A), times=3)
    assert where(client, learned, other) == ["STOCK", "AMS1-1"] and not known(client, other)
    see(gone(1), times=2)
    see(gone(1), tray(2, A))
    assert where(client, learned) == ["STOCK"]


def test_sold_spool_stays_out(client, see, learned):
    client.post(f"/api/spools/{learned}/exit", json={"type": "donnee"})
    see(gone(1), times=2)
    see(tray(1, A))
    assert where(client, learned) == ["STOCK"]


def test_ended_print_keeps_the_spool_it_used(client, follow, learned):  # noqa: F811
    other = black(client, "AMS1-3")
    follow(sensors("idle", parts=[tray(1, A), tray(3, B)]))
    follow(sensors("idle", parts=[tray(1, A), tray(3, B)]))
    follow(sensors("running", 60, 40, {"AMS 1 Tray 1": 40}, parts=[tray(1, A), gone(3)]))
    follow(sensors("finish", 100, 40, {"AMS 1 Tray 1": 40}, parts=[tray(1, B), gone(3)]))
    assert prints(client)[0]["lines"][0]["spool_id"] == learned
    assert where(client, learned, other) == ["STOCK", "AMS1-1"]


def test_spool_changed_during_a_print_is_told(client, follow, learned):  # noqa: F811
    other = black(client, "AMS1-3")
    for _ in range(2):
        follow(sensors("idle", parts=[tray(1, A), tray(3, B)]))
    client.put("/api/settings", json={"print_mode": "auto"})
    follow(sensors("running", 30, 40, {"AMS 1 Tray 1": 40}, parts=[tray(1, A)]))
    follow(sensors("running", 60, 40, {"AMS 1 Tray 1": 40}, parts=[tray(1, B)]))
    follow(sensors("finish", 100, 40, {"AMS 1 Tray 1": 40}, parts=[tray(1, B)]))
    p, = prints(client)
    assert (p["reason"], p["lines"][0]["spool_id"]) == ("changee", other)


def test_chip_is_not_learned_for_a_spool_just_recorded(client, see):
    one, two = black(client, "AMS1-1"), black(client)
    see(tray(1, A))
    place(client, two, "AMS1-1")  # notée avant l'échange : la puce lue est encore celle de l'autre
    see(tray(1, A))
    assert not known(client, two) and not known(client, one)
    see(tray(1, B), times=2)
    assert known(client, two) and where(client, one, two) == ["STOCK", "AMS1-1"]


@pytest.mark.parametrize("blank", [gone(1), tray(1, None)])
def test_one_reading_without_the_chip_undoes_nothing(client, see, learned, blank):
    other = black(client)
    place(client, other, "AMS1-1")
    see(tray(1, A), times=2)
    see(blank)
    see(tray(1, A))
    assert where(client, learned, other) == ["STOCK", "AMS1-1"]


def test_print_ended_on_another_printer_keeps_its_spool(client, ha, follow):  # noqa: F811
    r = client.post("/api/printers", json={"name": "P2", "ams4": 1})
    assert r.status_code == 200, r.text
    p2 = r.json()["id"]
    watch(client, OTHER, p2)
    code = next(l["code"] for l in get(client, "/api/locations") if l["kind"] == "ams" and l["printer_id"] == p2)
    s = black(client, code)
    both = lambda first, status, progress, second: follow(sensors("idle", parts=[first])
        + sensors(status, progress, 40, {"AMS 1 Tray 1": 40}, device=OTHER, printer="P2", parts=[second]))
    both(gone(1), "running", 10, tray(1, A))
    both(gone(1), "running", 60, tray(1, A))
    assert known(client, s)
    both(tray(1, A), "finish", 100, gone(1))
    assert prints(client)[0]["lines"][0]["spool_id"] == s and where(client, s) == ["AMS1-1"]


# ---------- Désaccord ----------

def test_another_known_spool_is_told_and_can_be_corrected(client, see, learned):
    other = black(client)
    place(client, other, "AMS1-1")
    see(tray(1, A), times=2)
    label = get(client, f"/api/spools/{learned}")["label"]
    assert doubts(client) == [("puce", "AMS 1 · 1", label)]
    client.post("/api/prints/doubts/ok", json={"key": live(client)["doubts"][0]["key"]})
    assert doubts(client) == [] and known(client, other) and not known(client, learned)
    see(gone(1), times=2)
    place(client, other, "STOCK")
    see(tray(1, A))
    assert where(client, other) == ["AMS1-1"]


def test_a_correction_forgets_the_wrong_chip(client, see, learned):
    see(tray(1, B), times=2)
    client.post("/api/prints/doubts/ok", json={"key": live(client)["doubts"][0]["key"]})  # l'autre puce était une erreur
    see(tray(1, B), tray(2, A))
    assert where(client, learned) == ["AMS1-1"] and doubts(client) == []


def test_a_disagreement_comes_back_after_the_chip_changed_spool(client, see, learned):
    other = black(client)
    for s in (other, learned):
        place(client, s, "AMS1-1")
        see(tray(1, A), times=2)
        client.post("/api/prints/doubts/ok", json={"key": live(client)["doubts"][0]["key"]})
    place(client, other, "AMS1-1")
    see(tray(1, A), times=2)
    assert [d[0] for d in doubts(client)] == ["puce"]


def test_unknown_chip_where_a_known_spool_is_recorded_is_told(client, see, learned):
    see(tray(1, B), times=2)  # une autre bobine Bambu Lab, identique
    assert doubts(client) == [("puce", "AMS 1 · 1", None)]
    see(tray(1, None), times=2)  # sans puce lue : rien de sûr
    assert doubts(client) == []


@pytest.mark.parametrize("key", ['["AMS1-1", "puce", 99, "' + A + '"]', '["AMS1-1", "puce", 1]', '["AMS1-1", "puce", null, null]', '[]', 'x', '{}'])
def test_strange_key_links_nothing(client, key):
    assert client.post("/api/prints/doubts/ok", json={"key": key}).status_code == 200


def test_recognised_spool_is_proposed_first_and_known_ones_left_out(client, see, learned):
    two = black(client, "AMS1-2")
    see(tray(1, A), tray(2, B), times=2)
    place(client, learned, "STOCK"), place(client, two, "STOCK")
    new = black(client)
    see(tray(1, A), tray(2, B), tray(3, C))
    matches = lambda code: get(client, f"/api/prints/matches?location={code}")
    assert matches("AMS1-2") == [two, new]
    assert matches("AMS1-3") == [new]  # puce jamais vue : aucune des bobines déjà connues


# ---------- Base, sauvegarde ----------

def test_migration_keeps_everything(client):
    s = black(client, "AMS1-1")
    raw = sqlite3.connect(client.data_dir / "filaments.db")
    raw.executescript("DROP TABLE IF EXISTS print_notes; DROP TABLE IF EXISTS unanswered_prints; DROP TABLE IF EXISTS seen_prints; DROP TABLE IF EXISTS print_line_settings; DROP TABLE IF EXISTS print_conditions; DROP TABLE IF EXISTS failed_prints; DROP TABLE IF EXISTS print_results; DROP TABLE IF EXISTS unsure_empty; DROP TABLE IF EXISTS ran_out_lines; DROP TABLE spool_chips; PRAGMA user_version = 12;")
    raw.close()
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 13
    conn.close()
    assert where(client, s) == ["AMS1-1"] and not known(client, s)


def test_chips_are_saved_and_an_older_backup_still_opens(client, learned):
    archive = client.get("/api/backup").content
    send = lambda data: client.post("/api/backup", files={"file": ("s.zip", data, "application/zip")})
    assert send(archive).status_code == 200 and known(client, learned)
    payload = json.loads(zipfile.ZipFile(io.BytesIO(archive)).read("backup.json"))
    assert "chip" not in payload["tables"]["spools"][0]  # le module normal refuserait une colonne inconnue
    del payload["tables"]["spool_chips"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    assert send(buf.getvalue()).status_code == 200 and not known(client, learned)


def test_deleting_a_spool_forgets_its_chip(client, see, learned):
    assert client.delete(f"/api/spools/{learned}").status_code == 200
    new = black(client, "AMS1-1")
    see(tray(1, A), times=2)
    assert known(client, new)
