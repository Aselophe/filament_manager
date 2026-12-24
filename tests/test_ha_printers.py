"""Lecture des imprimantes de toutes marques dans Home Assistant : capteurs reconnus, places."""
import pytest


from app.db import connect
from app.services import ha_printers
from app.services.print_places import place_code, place_name
from ha_sensors import (ams_humidity, creality, elegoo, klipper, media, octoprint, paper, prusalink, row, sensors)

D = "a" * 32


@pytest.fixture
def seen(monkeypatch):
    """`seen(rows)` : la lecture quand Home Assistant montre `rows`."""
    def look(rows, chosen=None):
        monkeypatch.setattr(ha_printers, "_ask", lambda devices: rows)
        return ha_printers.read({D: chosen}).get(D)
    return look


def test_bambu_single_nozzle(seen):
    r = seen(sensors("running", 25, 49.8, {"AMS 1 Tray 2": 41.6, "AMS HT 1": 8.2}, parts=[
        ("P1S_01P_AMS_1", {"slot": 2, "active": True, "empty": False, "type": "PLA", "color": "#FF0000FF", "colors": 1}),
        ("P1S_01P_AMS_128", {"slot": 1, "active": False, "empty": True}),
        ("P1S_01P_ExternalSpool", {"active": False, "empty": True})]))
    assert (r["status"], r["job"], r["progress"], r["total"]) == ("printing", "Support casque", 25, 49.8)
    assert r["trays"] == {"AMS 1 Tray 2": 41.6, "AMS HT 1": 8.2}
    assert r["active"] == "AMS 1 Tray 2"
    assert set(r["loaded"]) == {"AMS 1 Tray 2", "AMS HT 1", "External Spool"}
    assert r["loaded"]["AMS 1 Tray 2"]["type"] == "PLA"


def test_x2d_external_spools_are_not_crossed(seen):
    """Deux buses : l'appareil « ExternalSpool2 » est la buse principale, que les poids appellent « External Spool »."""
    parts = lambda main, other: [("X2D_1_ExternalSpool", {"active": other}), ("X2D_1_ExternalSpool2", {"active": main})]
    assert seen(sensors("running", parts=parts(True, False)))["active"] == "External Spool"
    assert seen(sensors("running", parts=parts(False, True)))["active"] == "External Spool 2"


@pytest.mark.parametrize("raw,status", [("running", "printing"), ("pause", "paused"), ("finish", "done"), ("failed", "stopped"),
                                        ("idle", "idle"), ("prepare", "other"), ("offline", "other"), ("unavailable", "other")])
def test_bambu_states(seen, raw, status):
    assert seen(sensors(raw))["status"] == status


def test_klipper(seen):
    r = seen(klipper("printing", 42, "piece.gcode", 3.5))
    assert (r["status"], r["job"], r["progress"], r["length"], r["total"]) == ("printing", "piece.gcode", 42, 3500, 0)
    assert seen(klipper("complete", "", "piece.gcode", 8))["status"] == "done"
    assert seen(klipper("cancelled", "", "piece.gcode", 2))["status"] == "stopped"
    assert seen(klipper("standby", "", "", ""))["length"] is None


def test_elegoo_with_and_without_its_four_spools(seen):
    r = seen(elegoo("printing", 30, grams=[12.5, 0, 4, 0], length=900))
    assert r["trays"] == {"AMS 1 Tray 1": 12.5, "AMS 1 Tray 3": 4} and r["total"] == 16.5
    r = seen(elegoo("printing", 30, length=900))
    assert (r["trays"], r["length"], r["progress"], r["job"]) == ({}, 900, 30, "vase.gcode")


def test_creality(seen):
    r = seen(creality("printing", 50, used_cm=120, active="box_1_slot_3"))
    assert (r["status"], r["progress"], r["length"], r["active"], r["job"]) == ("printing", 50, 1200, "AMS 1 Tray 3", "boite.gcode")
    assert seen(creality("completed", 100, used_cm=240, active="external"))["active"] == "External Spool"


def test_prusalink_and_octoprint_have_no_filament(seen):
    r = seen(prusalink("printing", 12))
    assert (r["status"], r["job"], r["progress"], r["length"], r["total"]) == ("printing", "piece.bgcode", 12, None, 0)
    r = seen(octoprint("operational", 100))
    assert (r["status"], r["job"], r["progress"]) == ("idle", "piece.gcode", 100)


def test_length_in_another_unit(seen):
    rows = klipper("printing", 42, "piece.gcode", 10)
    next(r for r in rows if r["entity"].endswith("filament_used"))["unit"] = "ft"
    assert seen(rows)["length"] == pytest.approx(3048)


def test_sensors_chosen_by_hand(seen):
    rows = [row("etat", "printing", options=["idle", "printing", "finished"]), row("truc", 55, unit="%")]
    assert seen(rows)["progress"] is None
    assert seen(rows, {"progress": "sensor.p1s_truc"})["progress"] == 55
    assert seen(rows, {"state": "sensor.disparu"}) is None


def test_discover_lists_printers_but_not_paper_ones(monkeypatch):
    rows = klipper("standby", "", "", "") + paper("e" * 32) + sensors("idle", device="b" * 32, printer="X2D")
    monkeypatch.setattr(ha_printers, "_ask", lambda devices: rows)
    voron, x2d = ha_printers.discover()
    assert (voron["name"], voron["bambu"], x2d["name"], x2d["bambu"], x2d["choices"]) == ("Voron", False, "X2D", True, [])
    assert voron["sensors"]["filament"].endswith("filament_used") and voron["sensors"]["state"].endswith("current_print_state")
    assert {"entity": voron["sensors"]["filament"], "name": "Filament Used", "roles": ["filament"]} in voron["choices"]


# ---------- Places ----------

def test_places_belong_to_their_printer(client):
    first = client.get("/api/printers").json()[0]["id"]
    a1 = client.post("/api/printers", json={"name": "A1", "ams4": 1, "ams1": 1, "external": 2}).json()["id"]
    conn = connect(client.data_dir)
    code = lambda printer, place: place_code(conn, printer, place)
    assert [code(first, "AMS 2 Tray 3"), code(first, "External Spool"), code(first, "AMS HT 1")] == ["AMS2-3", "EXT", None]
    assert [code(a1, "AMS 1 Tray 3"), code(a1, "AMS 2 Tray 1"), code(a1, "AMS HT 1")] == ["AMS3-3", None, "AMS4-1"]
    assert [code(a1, "External Spool"), code(a1, "External Spool 2"), code(a1, "External Spool 3")] == ["EXT2", "EXT3", None]
    assert code(a1, "AMS 1 Tray 9") is None and code(a1, "AMS Lite Tray 1") is None
    conn.close()
    assert [place_name(p) for p in ("AMS 9 Tray 1", "AMS HT 2", "External Spool 2", "AMS Lite Tray 1")] == [
        "AMS 9 · 1", "AMS HT 2", "Externe 2", "AMS Lite Tray 1"]


def test_template_makes_options_a_list():
    """Certaines intégrations donnent un ensemble (set), que Home Assistant ne sait pas écrire en JSON : tout le relevé échouait."""
    assert "(a.get('options') or []) | map('string') | list" in ha_printers.TEMPLATE


@pytest.mark.parametrize("more,percent,grams", [
    ({"remain": 62, "remain_enabled": True, "tag_uid": "2E1E33A300000100"}, 62, None),
    ({"remain": 0, "remain_enabled": True, "tag_uid": "0000000000000000"}, None, None),  # sans puce : ne veut rien dire
    ({"remain": 100, "remain_enabled": False, "tag_uid": "2E1E33A300000100"}, None, None),  # estimation coupée dans l'imprimante
    ({"remain": -1, "remain_enabled": True, "tag_uid": "2E1E33A300000100"}, None, None),
    ({"remain": 40, "remain_enabled": True, "remaining_weight_g": 340.4}, None, 340),
    ({}, None, None)])
def test_what_is_left_according_to_the_ams(seen, more, percent, grams):
    tray = {"slot": 2, "active": True, "empty": False, "type": "PLA", "color": "#FF0000FF", "colors": 1}
    t = seen(sensors("idle", parts=[("P1S_01P_AMS_1", {**tray, **more})]))["loaded"]["AMS 1 Tray 2"]
    assert (t["percent"], t["grams"]) == (percent, grams)


# ---------- Humidité des AMS, image du modèle, caméra ----------

with_media = pytest.mark.skipif(not hasattr(ha_printers, "MEDIA"), reason="image et humidité absentes de ce module")


@with_media
def test_humidity_of_each_ams(seen):
    tray = {"slot": 2, "active": False, "empty": False, "type": "PLA"}
    rows = sensors("idle", parts=[("X2D_1_AMS_1", tray), ("X2D_1_AMS_128", {**tray, "slot": 1})])
    r = seen(rows + [ams_humidity("X2D_1_AMS_1", 18), ams_humidity("X2D_1_AMS_2", "unavailable"), ams_humidity("X2D_1_AMS_3", 0),
                     ams_humidity("X2D_1_AMS_128", 31)])
    assert r["humidity"] == {"AMS 1 Tray 1": 18, "AMS HT 1": 31}  # 0 : l'AMS ne la mesure pas
    assert r["loaded"]["AMS HT 1"]["type"] == "PLA"  # le capteur d'humidité n'efface pas la bobine


@with_media
def test_ams_with_two_zones_gives_the_most_humid(seen):
    r = seen(sensors("idle") + [ams_humidity("X2D_1_AMS_1", 18), ams_humidity("X2D_1_AMS_1", 27), ams_humidity("X2D_1_AMS_1", 20)])
    assert r["humidity"] == {"AMS 1 Tray 1": 27}


@with_media
def test_picture_of_the_model_and_camera(seen):
    r = seen(sensors("running") + media())
    assert r["picture"] == ["image.p1s_image_du_modele", "2026-12-24T10:00:00+00:00"] and r["camera"] == "camera.p1s_camera"
    assert (r["job"], r["progress"]) == ("Support casque", 0)
    r = seen(sensors("running") + media(cover="unavailable", camera="unavailable"))
    assert (r["picture"], r["camera"]) == (None, None)
    r = seen(sensors("offline") + media() + [ams_humidity("X2D_1_AMS_1", 18)])
    assert (r["picture"], r["camera"], r["humidity"]) == (None, None, {})


@with_media
@pytest.mark.parametrize("name", ["Cover image", "Image de couverture", "Titelbild", "Immagine Modello", "Imagen de portada", "Imagem de capa",
                                  "Podgląd modelu", "Изображение крышки", "封面图片"])
def test_picture_is_found_in_other_languages(seen, name):
    rows = media()
    rows[0]["title"], rows[1]["title"], rows[1]["entity"] = "X2D Pick image", f"X2D {name}", "image.x2d_1"
    assert seen(sensors("running") + rows)["picture"][0] == "image.x2d_1"
