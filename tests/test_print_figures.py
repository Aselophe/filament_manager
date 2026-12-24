"""Réglages et mesures de l'impression en cours : températures, couches, vitesse, heure de fin, valeur K."""
import importlib.util
import json
from datetime import datetime, timezone

import pytest
from ha_sensors import klipper, progress_details, row, sensors, temperatures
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


OTHERS = {  # [couche actuelle, nombre de couches, temps restant, temps écoulé, utilisation totale], idem
    "ar": ["الطبقة الحالية", "إجمالي عدد الطبقات", "الوقت المتبقي", "الوقت المنقضي من الطباعة", "إجمالي الاستخدام"],
    "ca": ["Capa actual", "Quantitat total de capes", "Temps restant", "Imprimeix el temps transcorregut", "Temps de finalització"],
    "cs": ["Aktuální vrstva", "Celkový počet vrstev", "Zbývající čas", "Vytisknout uplynulý čas", "Celkové využití"],
    "da": ["Aktuelt lag", "Samlet antal lag", "Resterende tid", "Udskriv forløbet tid", "Samlet brugstid"],
    "de": ["Aktuelle Schicht", "Gesamtzahl der Schichten", "Verbleibende Zeit", "Verstrichene Druckzeit", "Gesamtnutzung"],
    "el": ["Τρέχον στρώμα", "Συνολικός αριθμός στρωμάτων", "Υπολειπόμενος χρόνος", "Εκτύπωση του χρόνου που έχει παρέλθει", "Συνολική χρήση"],
    "en": ["Current layer", "Total layer count", "Remaining time", "Print elapsed time", "Total usage"],
    "es": ["Capa actual", "Cantidad total de capas", "Tiempo restante", "Imprimir tiempo transcurrido", "Uso total"],
    "fr": ["Couche actuelle", "Nombre total de couches", "Temps restant", "Imprimer le temps écoulé", "Utilisation totale"],
    "it": ["Strato Corrente", "Livelli Totali", "Tempo Rimanente", "Stampa il tempo trascorso", "Utilizzo Totale"],
    "ko": ["현재 레이어", "총 레이어 수", "남은 시간", "경과 시간 인쇄", "총 사용 시간"],
    "nl": ["Huidige laag", "Hoeveelheid lagen", "Resterende tijd", "Verstreken tijd afdrukken", "Totaalgebruik"],
    "pl": ["Aktualna warstwa", "Łączna liczba warstw", "Pozostały czas", "Wydrukuj czas, który upłynął", "Całkowity czas pracy"],
    "pt-br": ["Camada atual", "Número total de camadas", "Tempo restante", "Imprimir o tempo decorrido", "Uso total"],
    "pt": ["Camada atual", "Total de camadas", "Tempo restante", "Imprimir o tempo decorrido", "Utilização total"],
    "ru": ["Текущий слой", "Всего слоёв", "Оставшееся время", "Распечатать прошедшее время", "Общая наработка"],
    "sk": ["Aktuálna vrstva", "Celkový počet vrstiev", "Ostávajúci čas", "Vytlačte uplynulý čas", "Celková spotreba"],
    "th": ["ชั้นปัจจุบัน", "จำนวนเลเยอร์ทั้งหมด", "เวลาที่เหลืออยู่", "พิมพ์เวลาที่ผ่านไป", "การใช้งานทั้งหมด"],
    "tr": ["Geçerli katman", "Toplam katman sayısı", "Kalan süre", "Geçen baskı süresi", "Toplam kullanım süresi"],
    "zh-Hans": ["当前层", "总层数", "剩余时间", "打印经过的时间", "总使用量"],
    "zh-Hant": ["目前層數", "總層數", "剩餘時間", "列印經過的時間", "總使用時數"],
}


def without_icons(rows):
    """Une vraie X2D : Home Assistant garde les icônes de ces capteurs pour lui, sans les mettre dans leurs attributs."""
    return [{**r, "icon": None} for r in rows]


def durations(left="0.2166", names=OTHERS["fr"], printer="X2D chambre", unit="h"):
    """Trois durées de ha-bambulab, de même classe et de même unité, et celle du laser en secondes."""
    of = {"unit": unit, "printer": printer, "class": "duration"}
    return [row(f"duree_{i}", value, title=f"{printer} {names[i]}", **of) for i, value in ((2, left), (3, 0.43), (4, 721.72))] + [
        row("laser", 40, title=f"{printer} Enregistrement laser restant", **{**of, "unit": "s"})]


def minutes_left(client):
    end = figures(client)["end"]
    return end and round((datetime.fromisoformat(end) - datetime.now(timezone.utc)).total_seconds() / 60)


def test_the_end_is_never_taken_for_the_start(client, follow):
    """Début perdu en route : l'impression en cours n'est pas une nouvelle, et sa fin, même repoussée, n'est pas son début."""
    def look(end, start="unknown"):
        rows = [{**r, "state": start} if r["entity"].endswith("heure_de_debut") else r for r in progress_details(end=end)]
        return follow(without_icons(running(rows)))
    look("2099-01-01T00:00:00+00:00")
    assert get(client, "/api/prints/live")[0]["start"] is None
    assert look("2099-01-01T03:00:00+00:00") == 0
    look("2099-01-01T03:00:00+00:00", "2026-12-24T10:00:00+00:00")
    assert look("2099-01-01T03:00:00+00:00") == 0
    assert get(client, "/api/prints/live")[0]["start"] == "2026-12-24T10:00:00+00:00"
    assert get(client, "/api/prints")["pending"] == []


def test_layer_and_times_without_icons(client, follow):
    follow(without_icons(running(progress_details())))
    assert (figures(client)["layer"], figures(client)["end"]) == ([120, 240], "2099-01-01T00:00:00+00:00")
    assert get(client, "/api/prints/live")[0]["start"] == "2026-12-24T10:00:00+00:00"


@pytest.mark.parametrize("end", ["2026-12-24T10:00:10+00:00", "unknown"])
def test_end_worked_out_from_the_time_left(client, follow, end):
    """Heure de fin fausse (égale au début, ha-bambulab d'avant la 3.0) ou inconnue."""
    follow(without_icons(running(progress_details(end=end), durations())))
    assert minutes_left(client) == 13
    follow(without_icons(running(progress_details(end=end), durations(left="95", unit="min"))))
    assert minutes_left(client) == 95
    for nothing in ("0", "unavailable", "inf", "1e300"):
        follow(without_icons(running(progress_details(end=end), durations(left=nothing))))
        assert minutes_left(client) is None


@pytest.mark.parametrize("names", OTHERS.values(), ids=OTHERS)
def test_layer_and_time_left_in_every_language(client, follow, names):
    of = {"printer": "X2D chambre"}
    follow(running(durations(names=names), [row("a", 86, title=f"X2D chambre {names[0]}", **of), row("b", 353, title=f"X2D chambre {names[1]}", **of), row("c", 7, **of)]))
    assert (figures(client)["layer"], minutes_left(client)) == ([86, 353], 13)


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
