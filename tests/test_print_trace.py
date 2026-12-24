"""Réglages gardés avec chaque impression : ils restent ceux du moment, même si les réglages du filament changent ensuite."""
import importlib.util

import pytest

if importlib.util.find_spec("app.services.print_trace") is None:
    pytest.skip("bêta", allow_module_level=True)

from app.db import SCHEMA_VERSION, connect  # noqa: E402
from app.services import prints as watcher  # noqa: E402
from ha_sensors import klipper, nozzles, progress_details, sensors, temperatures  # noqa: E402
from test_failed_prints import note, restore  # noqa: E402
from test_prints import apply, follow, get, ha, history, spool  # noqa: E402,F401  (fixtures)

X2D = "X2D chambre"


def at(status="running", progress=40, left=(220, 220), right=(38, 0), bed=(60, 60), chamber=(38, 0), active="left", start=None, **details):
    """Une lecture de la X2D ; `left`, `right`, `bed`, `chamber` = (mesurée, réglée)."""
    of = {"active": active, "buse": 0.4, "buse_gauche": 0.4, "buse_droite": 0.6}
    rows = progress_details(**details)
    if start:
        rows = [{**r, "state": start} if r["entity"].endswith("heure_de_debut") else r for r in rows]
    return sensors(status, progress, 45, {"AMS 1 Tray 2": 45}, printer=X2D) + rows + nozzles(**of) \
        + temperatures(buse=left if active == "left" else right, buse_gauche=left, buse_droite=right, lit=bed, chambre=chamber)


COOLING = dict(status="finish", progress=100, left=(120, 0), bed=(45, 0), chamber=(30, 0))


def nozzle(client, diameter=0.4):
    n = client.post("/api/nozzles", json={"brand": "Bambu", "type_id": 1, "diameter_mm": diameter}).json()
    assert client.post(f"/api/nozzles/{n['id']}/mount").status_code == 200
    return n["id"]


def tune(client, s, n, **values):
    assert client.put(f"/api/filaments/{s['filament_id']}/settings/{n}", json=values).status_code == 200


def last(client):
    return history(client)["prints"][0]


def finish(client, *spools):
    p = get(client, "/api/prints")["pending"][0]
    assert apply(client, p["id"], *spools).status_code == 200


def test_set_temperatures_are_kept_not_those_of_the_end(client, follow):
    s = spool(client, "AMS1-2")
    for reading in (at(left=(150, 225), bed=(50, 65), chamber=(25, 0)), at(), at(chamber=(39, 0)), at(chamber=(40, 0)), at("pause", left=(90, 90)),
                    at(**COOLING)):
        follow(reading)
    finish(client, (s, 45))
    assert {k: v for k, v in last(client)["conditions"].items() if k != "minutes"} == {"nozzles": [{"side": "left", "temp": 220, "mm": 0.4}], "bed": 60, "chamber": 38, "chamber_set": False,
                 "speed": "standard", "speed_pct": None, "layers": 240}


def test_heating_before_the_first_layer_does_not_count(client, follow):
    """Mise à niveau du plateau : la buse est réglée plus froide, parfois plus longtemps que ne dure une petite pièce."""
    s = spool(client, "AMS1-2")
    for total in (0, 0, 240, 240):
        follow(at(progress=0, left=(140, 140), layer=(0, total)))
    follow(at(layer=(1, 240)))
    follow(at(**COOLING))
    finish(client, (s, 45))
    assert last(client)["conditions"]["nozzles"][0]["temp"] == 220


def test_two_nozzles_each_with_the_temperature_it_prints_at(client, follow):
    """L'autre buse attend, plus froide : cela ne compte pas."""
    s = spool(client, "AMS1-2")
    for reading in (at(right=(170, 170)), at(active="right", left=(150, 150), right=(250, 250)), at(right=(170, 170)), at(right=(170, 170)), at(**COOLING)):
        follow(reading)
    finish(client, (s, 45))
    assert last(client)["conditions"]["nozzles"] == [{"side": "left", "temp": 220, "mm": 0.4}, {"side": "right", "temp": 250, "mm": 0.6}]


def test_heated_chamber(client, follow):
    s = spool(client, "AMS1-2")
    follow(at(chamber=(30, 45)))
    follow(at(**COOLING))
    finish(client, (s, 45))
    assert (last(client)["conditions"]["chamber"], last(client)["conditions"]["chamber_set"]) == (45, True)


def test_highest_speed_is_kept(client, follow):
    """Demande du 24 décembre : « la vitesse la plus élevée »."""
    s = spool(client, "AMS1-2")
    for speed, percent in (("silent", 50), ("standard", 100), ("sport", 124), ("standard", 100), ("unknown", None), ("standard", 100)):
        follow(at(speed=speed, percent=percent))
    follow(at(**COOLING, speed="ludicrous", percent=166))  # finie : ne compte plus
    finish(client, (s, 45))
    c = last(client)["conditions"]
    assert (c["speed"], c["speed_pct"]) == ("sport", 124)


def test_duration(client, follow, monkeypatch):
    from datetime import datetime, timedelta, timezone
    s = spool(client, "AMS1-2")
    start = (datetime.now(timezone.utc) - timedelta(minutes=160)).isoformat()
    follow(at(start=start))
    follow(at(**COOLING, start=start))
    finish(client, (s, 45))
    assert last(client)["conditions"]["minutes"] in (160, 161)
    assert last(client)["minutes"] in (160, 161)
    # finie pendant que l'imprimante était hors ligne
    follow(at(start=start))
    follow(at("offline", start=start))
    follow(at(**COOLING, start=start))
    finish(client, (s, 45))
    assert (last(client)["conditions"]["minutes"], last(client)["minutes"]) == (None, None)
    # fin vue trop tard : on ne sait pas quand elle a eu lieu
    follow(at(start=start))
    monkeypatch.setattr(watcher, "GAP_S", -1)
    follow(at(**COOLING, start=start))
    finish(client, (s, 45))
    assert last(client)["conditions"]["minutes"] is None


def test_start_and_duration_of_older_prints(client):
    """Suivies avant la 0.7.22 : le début et la fin étaient déjà notés."""
    from datetime import datetime
    s = spool(client)
    i = note(client, (s, 10))
    assert (last(client)["start"], last(client)["minutes"]) == (None, None)  # notée à la main
    began = datetime(2026, 12, 20, 14, 10).astimezone()
    conn = connect(client.data_dir)
    def shown(start, end, reason=None):
        conn.execute("UPDATE prints SET started_at = ?, ended_at = ?, reason = ? WHERE id = ?", (start, end, reason, i))
        conn.commit()
        p, = get(client, f"/api/prints/by-spool/{s['id']}")["prints"]
        assert (p["start"], p["minutes"]) == (last(client)["start"], last(client)["minutes"])
        return p["start"], p["minutes"]
    from datetime import timezone
    assert shown(began.astimezone(timezone.utc).isoformat(), "2026-12-20T16:50:00") == ("2026-12-20T14:10:00", 160)
    assert shown(began.isoformat(), "2026-12-20T16:50:00", "fin_non_vue") == ("2026-12-20T14:10:00", None)
    assert shown(began.isoformat(), "2026-12-20T14:00:00") == (None, None)  # c'était l'heure de fin
    assert shown("abc", "2026-12-20T14:00:00") == shown("0001-01-01T00:00:00+14:00", "2026-12-20T14:00:00") == (None, None)
    conn.close()


def test_duration_when_the_clocks_change(client, monkeypatch):
    import time
    monkeypatch.setenv("TZ", "Europe/Zurich")
    time.tzset()
    try:
        i = note(client, (spool(client), 10))
        conn = connect(client.data_dir)
        conn.execute("UPDATE prints SET started_at = '2026-10-24T20:00:00+00:00', ended_at = '2026-10-25T06:00:00' WHERE id = ?", (i,))
        conn.commit()
        conn.close()
        assert (last(client)["start"], last(client)["minutes"]) == ("2026-10-24T22:00:00", 540)
    finally:
        monkeypatch.undo()
        time.tzset()


def test_end_missed_with_another_brand(client, follow):
    """Seul le début est connu : sa fin, vue des heures après, ne donne pas la durée."""
    s = spool(client, "AMS1-2")
    clock = [{"entity": "sensor.voron_print_start", "state": "2026-12-24T01:00:00+00:00", "class": "timestamp", "icon": "mdi:clock-start"}]
    def look(status, length):
        rows = klipper(status, 50, "piece.gcode", length)
        follow(rows + [{**rows[0], "options": [], **c} for c in clock])
    look("printing", 3)
    look("unavailable", 3)
    look("complete", 8)
    finish(client, (s, 5))
    p = last(client)
    assert (p["conditions"], p["start"] is None, p["minutes"]) == (None, False, None)


def test_two_prints_in_a_row_do_not_mix(client, follow):
    s = spool(client, "AMS1-2")
    follow(at())
    later = [{**r, "state": "Autre pièce"} if r["entity"].endswith("nom_de_la_tache") else r for r in at(progress=2, left=(250, 250), start="2026-12-24T15:00:00+00:00")]
    follow(later)
    finish(client, (s, 45))
    assert last(client)["conditions"]["nozzles"][0]["temp"] == 220
    follow([{**r, "state": "Autre pièce"} if r["entity"].endswith("nom_de_la_tache") else r for r in at(**COOLING, start="2026-12-24T15:00:00+00:00")])
    finish(client, (s, 45))
    assert last(client)["conditions"]["nozzles"][0]["temp"] == 250


def test_noted_settings_stay_those_of_the_print(client, follow):
    s, n = spool(client, "AMS1-2"), nozzle(client)
    tune(client, s, n, k_factor=0.025, flow_ratio=0.98, nozzle_temp_c=215)
    follow(at())
    follow(at(**COOLING))
    finish(client, (s, 45))
    tune(client, s, n, k_factor=0.03)
    line, = last(client)["lines"]
    assert line["settings"] == {"k": None, "noted": {"k_factor": 0.025, "flow_ratio": 0.98, "nozzle_temp_c": 215}}
    p, = get(client, f"/api/prints/by-spool/{s['id']}")["prints"]
    assert (p["settings"], p["conditions"]["bed"]) == (line["settings"], 60)


def test_k_of_the_printer_is_kept(client, follow):
    """Bambu Lab A1, A2 et P1."""
    s = spool(client, "AMS1-2")
    tray = {"slot": 2, "active": True, "empty": False, "type": "PLA", "color": "#1C1C1CFF", "colors": 1}
    for k, status in ((0.02, "running"), (0.04, "finish")):
        follow(sensors(status, 40 if status == "running" else 100, 45, {"AMS 1 Tray 2": 45}, printer=X2D, parts=[("X2D_1_AMS_1", {**tray, "k_value": k})]))
    finish(client, (s, 45))
    assert last(client)["lines"][0]["settings"] == {"k": 0.02, "noted": {}}


def test_another_spool_chosen_when_validating(client, follow):
    s, n = spool(client, "AMS1-2"), nozzle(client)
    other = spool(client, color="Rouge")
    tune(client, s, n, k_factor=0.025)
    tune(client, other, n, k_factor=0.03)
    follow(at())
    follow(at(**COOLING))
    finish(client, (other, 45))
    assert [l["settings"]["noted"] for l in last(client)["lines"] if l["spool_id"] == other["id"]] == [{"k_factor": 0.03}]


def test_spool_changed_later(client):
    n = nozzle(client)
    s, same, other = spool(client), None, spool(client, color="Rouge")
    same = client.post("/api/spools", json={"filament_id": s["filament_id"], "purchase_date": "2026-12-01"}).json()
    tune(client, s, n, k_factor=0.025)
    tune(client, other, n, k_factor=0.03)
    i = note(client, (s, 10))
    def change(to):
        line = last(client)["lines"][0]
        assert client.post(f"/api/prints/{i}/lines/{line['id']}/spool", json={"spool_id": to["id"]}).status_code == 200
        return last(client)["lines"][0]["settings"]
    assert change(same) == {"k": None, "noted": {"k_factor": 0.025}}  # même filament
    assert change(other) is None  # ses réglages d'alors ne sont pas connus


def test_print_noted_by_hand_and_another_brand(client, follow):
    s, n = spool(client, "AMS1-2"), nozzle(client)
    tune(client, s, n, k_factor=0.025, bed_temp_c=60)
    note(client, (s, 10))
    assert (last(client)["conditions"], last(client)["lines"][0]["settings"]["noted"]) == (None, {"k_factor": 0.025, "bed_temp_c": 60})
    follow(klipper("printing", 42, "piece.gcode", 3.5))
    follow(klipper("complete", 100, "piece.gcode", 8))
    finish(client, (s, 5))
    assert last(client)["conditions"] is None


def test_prints_of_before_have_nothing(client):
    s = spool(client)
    note(client, (s, 10))
    raw = connect(client.data_dir)
    raw.executescript("DROP TABLE IF EXISTS print_notes; DROP TABLE IF EXISTS unanswered_prints; DROP TABLE IF EXISTS seen_prints; DROP TABLE print_line_settings; DROP TABLE print_conditions; PRAGMA user_version = 16;")
    raw.close()
    assert (last(client)["conditions"], last(client)["lines"][0]["settings"]) == (None, None)
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 17
    conn.close()


def test_backup(client, follow):
    s, n = spool(client, "AMS1-2"), nozzle(client)
    tune(client, s, n, k_factor=0.025)
    follow(at())
    follow(at(**COOLING))
    finish(client, (s, 45))
    before = last(client)
    restore(client)
    assert (last(client)["conditions"], last(client)["lines"][0]["settings"]) == (before["conditions"], before["lines"][0]["settings"])

    def older(tables):
        del tables["print_conditions"], tables["print_line_settings"]
    restore(client, older)
    assert (last(client)["conditions"], last(client)["lines"][0]["settings"]) == (None, None)


def test_unreadable_value_does_not_hide_the_history(client):
    note(client, (spool(client), 10))
    conn = connect(client.data_dir)
    conn.execute("UPDATE print_line_settings SET data = 'abc'")
    conn.commit()
    conn.close()
    assert last(client)["lines"][0]["settings"] is None


# ---------- Valeur K que l'imprimante ne donne pas ----------

with_k = pytest.mark.skipif(not hasattr(watcher.print_trace, "note_k"), reason="valeur K à noter depuis une impression : absente de ce module")


def k_of(client, s):
    return {x["nozzle_id"]: x["k_factor"] for x in get(client, f"/api/filaments/{s['filament_id']}/settings")}


@with_k
def test_k_noted_while_printing_is_kept_with_the_print(client, follow):
    s, n = spool(client, "AMS1-2"), nozzle(client)
    tune(client, s, n, bed_temp_c=60)
    follow(at())
    assert client.post("/api/prints/k", json={"spool_id": s["id"], "k": 0.022}).status_code == 200
    u, = get(client, "/api/prints/live")[0]["uses"]
    assert (u["k"], u["k_noted"]) == (0.022, True)
    follow(at(**COOLING))
    finish(client, (s, 45))
    assert last(client)["lines"][0]["settings"]["noted"] == {"bed_temp_c": 60, "k_factor": 0.022}


@with_k
def test_k_noted_while_printing_needs_the_mounted_nozzle(client):
    r = client.post("/api/prints/k", json={"spool_id": spool(client)["id"], "k": 0.022})
    assert r.status_code == 409 and "Buses" in r.json()["detail"]


@with_k
@pytest.mark.parametrize("already,after", [(None, 0.022), (0.03, 0.03)])
def test_k_noted_afterwards(client, already, after):
    """Notée avec l'impression, et pour le filament s'il n'en a pas."""
    s = spool(client)
    i = note(client, (s, 10))
    n = nozzle(client)
    if already:
        tune(client, s, n, k_factor=already)
    line = last(client)["lines"][0]
    assert client.post(f"/api/prints/{i}/lines/{line['id']}/k", json={"k": 0.022}).status_code == 200
    assert last(client)["lines"][0]["settings"] == {"k": None, "noted": {"k_factor": 0.022}}
    assert k_of(client, s) == {n: after}


@with_k
def test_k_noted_afterwards_without_nozzle_or_wrong(client):
    i = note(client, (spool(client), 10))
    line = f"/api/prints/{i}/lines/{last(client)['lines'][0]['id']}/k"
    assert client.post(line, json={"k": 0.022}).status_code == 200
    assert last(client)["lines"][0]["settings"]["noted"] == {"k_factor": 0.022}
    assert [client.post(line, json={"k": k}).status_code for k in (0, 3, None)] == [400] * 3
    assert client.post(f"/api/prints/{i + 1}/lines/{last(client)['lines'][0]['id']}/k", json={"k": 0.02}).status_code == 404


@with_k
def test_k_of_another_nozzle_stays_with_the_print(client, follow):
    s, n = spool(client, "AMS1-2"), nozzle(client, 0.6)
    follow(at())  # buse gauche de 0.4 mm
    follow(at(**COOLING))
    finish(client, (s, 45))
    p = last(client)
    assert client.post(f"/api/prints/{p['id']}/lines/{p['lines'][0]['id']}/k", json={"k": 0.022}).status_code == 200
    assert last(client)["lines"][0]["settings"]["noted"] == {"k_factor": 0.022} and k_of(client, s) == {}
