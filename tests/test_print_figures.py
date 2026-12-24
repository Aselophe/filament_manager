"""Réglages et mesures de l'impression en cours : températures, couches, vitesse, heure de fin, valeur K."""
import importlib.util
import json

import pytest
from ha_sensors import klipper, progress_details, sensors, temperatures
from test_prints import follow, get, ha, spool  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(importlib.util.find_spec("app.services.print_figures") is None, reason="bêta")

X2D = "X2D chambre"  # une pièce de la maison dans le nom ne doit pas tromper


def running(*more, status="running", **of):
    return sensors(status, 40, 45, {"AMS 1 Tray 2": 45}, printer=X2D, **of) + [r for rows in more for r in rows]


def figures(client):
    shown = get(client, "/api/prints/live")[0]["figures"]  # le reste sert à garder une trace : voir test_print_trace
    return shown and {k: shown[k] for k in ("temps", "layer", "speed", "end")}


def test_two_nozzles_bed_and_chamber(client, follow):
    follow(running(temperatures(buse=(219.6, 220), buse_gauche=(219.6, 220), buse_droite=(38.2, 0), lit=(60, 60), chambre=(37.7, 45)),
                   progress_details(speed="sport")))
    assert figures(client) == {
        "temps": {"nozzle": [220, 220], "left": [220, 220], "right": [38, None], "bed": [60, 60], "chamber": [38, 45]},
        "layer": [120, 240], "speed": "sport", "end": "2099-01-01T00:00:00+00:00"}


def test_what_home_assistant_does_not_give_is_left_out(client, follow):
    follow(running(temperatures(buse=(220, "unknown"), lit=("unavailable", 60)), progress_details(speed="unknown", end="unknown")))
    assert figures(client) == {"temps": {"nozzle": [220, None]}, "layer": [120, 240], "speed": None, "end": None}
    follow(running())
    assert figures(client) == {"temps": {}, "layer": None, "speed": None, "end": None}


def test_an_end_already_past_is_not_shown(client, follow):
    """Impression précédente, ou en pause depuis longtemps."""
    follow(running(progress_details(end="2026-01-01T00:00:00+00:00")))
    assert figures(client)["end"] is None


def test_end_is_shown_even_if_the_start_is_not_known(client, follow):
    """ha-bambulab installé pendant l'impression."""
    rows = [r if r["entity"] != "sensor.x2d chambre_heure_de_debut" else {**r, "state": "unknown"} for r in progress_details()]
    assert any(r["state"] == "unknown" for r in rows)
    follow(running(rows))
    assert figures(client)["end"] == "2099-01-01T00:00:00+00:00"


def test_sensors_renamed_with_the_words_of_the_application(client, follow):
    names = {"a": ("Temp buse",), "b": ("Température plateau",), "c": ("Temp caisson",)}
    follow(running(temperatures(names=names, a=(220,), b=(60,), c=(38,))))
    assert figures(client)["temps"] == {"nozzle": [220, None], "bed": [60, None], "chamber": [38, None]}


def test_nothing_at_rest_and_nothing_from_another_brand(client, follow):
    follow(running(temperatures(buse=(30, 0)), progress_details(), status="idle"))
    assert figures(client) is None
    follow(klipper("printing", 42, "piece.gcode", 3.5))
    assert figures(client) is None


def test_start_and_total_weight(client, follow):
    follow(running(progress_details()))
    l, = get(client, "/api/prints/live")
    assert (l["start"], l["total_g"]) == ("2026-12-24T10:00:00+00:00", 45)
    follow(running(status="idle"))
    l, = get(client, "/api/prints/live")
    assert (l["start"], l["total_g"]) == (None, None)


def test_weight_already_used_is_not_a_planned_weight(client, follow):
    """Autre marque avec un capteur de grammes consommés : rien à estimer."""
    rows = klipper("printing", 40, "piece.gcode", 3.5)
    follow([{**r, "unit": "g"} if r["unit"] == "m" else r for r in rows])
    assert get(client, "/api/prints/live")[0]["total_g"] is None


LANGUAGES = {  # [buse, cible, buse gauche, buse droite, lit, cible, chambre, cible], comme dans les traductions de ha-bambulab
    "en": ["Nozzle temperature", "Nozzle target temperature", "Left nozzle temperature", "Right nozzle temperature", "Bed temperature",
           "Bed target temperature", "Chamber temperature", "Chamber target temperature"],
    "de": ["Temperatur der Düse", "Zieltemperatur der Düse", "Linke Düsentemperatur", "Rechte Düsentemperatur",
           "Druckbetttemperatur", "Zieltemperatur vom Druckbett", "Temperatur im Druckraum", "Zieltemperatur der Kammer"],
    "it": ["Temperatura Ugello", "Temperatura Target Ugello", "Temperatura dell'ugello sinistro", "Temperatura dell'ugello destro",
           "Temperatura Piatto", "Temperatura Target Piatto", "Temperatura Camera", "Temperatura target della camera"],
    "ru": ["Температура сопла", "Целевая температура сопла", "Температура левого сопла", "Температура правого сопла",
           "Температура стола", "Целевая температура стола", "Температура камеры", "Целевая температура камеры"],
}


@pytest.mark.parametrize("names", LANGUAGES.values(), ids=LANGUAGES)
def test_names_in_other_languages(client, follow, names):
    n, nt, left, right, b, bt, c, ct = names
    table = {"n": (n, nt), "l": (left,), "r": (right,), "b": (b, bt), "c": (c, ct)}
    follow(running(temperatures(names=table, n=(220, 221), l=(222,), r=(223,), b=(60, 61), c=(40, 41))))
    assert figures(client)["temps"] == {"nozzle": [220, 221], "left": [222, None], "right": [223, None], "bed": [60, 61], "chamber": [40, 41]}


def k_of(client):
    u, = get(client, "/api/prints/live")[0]["uses"]
    return u["k"], u["k_noted"]


def test_k_comes_from_the_settings_noted_for_the_mounted_nozzle(client, follow):
    s = spool(client, "AMS1-2")
    follow(running())
    assert k_of(client) == (None, False)
    nozzle = client.post("/api/nozzles", json={"brand": "Bambu", "type_id": 1, "diameter_mm": 0.4}).json()
    other = client.post("/api/nozzles", json={"brand": "Bambu", "type_id": 1, "diameter_mm": 0.6}).json()
    for n, k in ((nozzle, 0.025), (other, 0.04)):
        assert client.put(f"/api/filaments/{s['filament_id']}/settings/{n['id']}", json={"k_factor": k}).status_code == 200
    assert client.post(f"/api/nozzles/{nozzle['id']}/mount").status_code == 200
    assert k_of(client) == (0.025, True)


def test_k_given_by_the_printer_wins(client, follow):
    """Bambu Lab A1 et P1 seulement."""
    spool(client, "AMS1-2")
    tray = lambda k: ("X2D_1_AMS_1", {"slot": 2, "active": True, "empty": False, "type": "PLA", "color": "#1C1C1CFF", "colors": 1, "k_value": k})
    follow(running(parts=[tray(0.0199999)]))
    assert k_of(client) == (0.02, False)
    follow(running(parts=[tray(0)]))
    assert k_of(client) == (None, False)


def test_reading_kept_by_the_version_before(client, follow):
    follow(running(temperatures(buse=(220, 220))))
    path = client.data_dir / "print_watch.json"
    states = json.loads(path.read_text())
    for state in states.values():
        del state["now"]["figures"]
    path.write_text(json.dumps(states))
    assert figures(client) is None
