"""Réglages et mesures de l'impression en cours, donnés par ha-bambulab : températures, couches, vitesse, heure de fin.

Ses capteurs sont traduits : températures, couches et temps restant sont reconnus à leur nom, dans les langues de ses
traductions, car Home Assistant ne donne pas toujours leur icône ; le reste, à sa classe ou à ses états possibles. La valeur K
n'est donnée que par les A1, A2 et P1 (voir _bambu_details) : ailleurs, c'est celle des réglages notés dans l'application."""
import re
from datetime import datetime, timedelta, timezone

SPEEDS = ("silent", "standard", "sport", "ludicrous")
TARGET = (r"target|cible|ziel|objecti|objetivo|c[ií][lľ]ov|cieľov|m[åa]l(?:e)?temp|doel|docelow|alvo|definida|целев|hedef|목표|目标|目標"
          r"|เป้าหมาย|المستهدفة|στόχο")
_PARTS = [(name, re.compile(words, re.IGNORECASE)) for name, words in (
    ("bed", r"\bbed|\blit\b|\bllit\b|podložk|druckbett|βάσης|\bcama\b|piatto|베드|stołu|\bmesa\b|\bbase\b|стола|เตียง|\btabla\b|[热熱]床|سرير|\bplateau"),
    ("chamber", r"chamber|chambre|caisson|carcas|cambra|c[áâ]mara|\bcamera\b|komor|kabine|kammer|druckraum|θαλάμου|챔버|kamer|obudow"
                r"|compartim|камеры|ห้อง|hazne|打印仓|室|機箱|حجرة"),
    ("left", r"\bleft|gauche|esquerr?|\blevé|ľav|efterladt|\blink|αριστερ|izquierd|sinistr|남은|왼|lewej|\blewy|\bлев|ซ้าย|\bsol\b|左|اليسرى"),
    ("right", r"\bright|droite|dreta|\bprav|højre|\brecht|δεξι|derech|destr|오른|prawej|\bwłaściwy|direit|\bправ|ขวา|\bsağ|右|اليمنى"),
    ("nozzle", r"nozzle|buse|broquet|boquilla|trysk|dýz|dyse|düse|ακροφυσ|ugello|노즐|dysz|\bbico|сопла|หัวฉีด|nozul|[喷噴]嘴|فوهة"))]
_TARGET = re.compile(TARGET, re.IGNORECASE)
_LAYER = re.compile(r"layer|couche|\bcap[ae]|vrst|\blag\b|schicht|στρώμα|στρωμάτ|\bstrato|livelli|레이어|\blaag|\blagen|warstw|camada|\bсло[йёе]"
                    r"|ชั้น|เลเยอร์|katman|[层層]|طبق", re.IGNORECASE)
_LEFT = re.compile(r"restant|remaining|verbleib|resterend|rimanent|zb[yý]vaj|ost[aá]vaj|υπολειπ|남은|pozosta|остав|เหลือ|\bkalan|剩[余餘]|متبق", re.IGNORECASE)
HOURS = {"h": 1, "min": 1 / 60}


def kind(name: str) -> tuple[str, bool] | None:
    """(« nozzle », « left », « right », « bed » ou « chamber », réglée et non mesurée) d'après le nom du capteur."""
    part = next((part for part, words in _PARTS if words.search(name)), None)
    return part and (part, _TARGET.search(name) is not None)


def _name(row: dict) -> str:
    """Nom du capteur sans celui de l'imprimante, qui peut contenir « chambre »."""
    title, printer = row.get("title") or "", row.get("printer") or ""
    return title.removeprefix(printer) if title else row["entity"].replace("_", " ")


def _number(value) -> int | None:
    """Arrondi ; None si ce n'est pas un nombre, ou 0 : pas de mesure, ou rien de réglé."""
    try:
        return round(float(value)) or None
    except (TypeError, ValueError, OverflowError):
        return None


def _diameter(value) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return round(n, 2) if 0 < n < 5 else None


def _layer(rows: list[dict]) -> list[int] | None:
    """[couche en cours, nombre de couches] : deux nombres sans unité, reconnus à leur nom ou à l'icône de buse."""
    found = [int(r["state"]) for r in rows if not r.get("unit") and str(r["state"]).isdecimal()
             and (_LAYER.search(_name(r)) or r.get("icon") == "mdi:printer-3d-nozzle")]
    return sorted(found) if len(found) == 2 else None


def _end(rows: list[dict]) -> str | None:
    """Fin prévue : des deux heures de ha-bambulab, début et fin, celle qui est à venir ; sinon d'après le temps restant."""
    now = datetime.now(timezone.utc)
    for r in rows:
        if r.get("class") != "timestamp":
            continue
        try:
            if datetime.fromisoformat(r["state"]) > now:
                return r["state"]
        except (TypeError, ValueError):  # « unknown », ou heure sans fuseau
            continue
    for r in rows:
        # en secondes : le laser, pas l'impression
        if r.get("class") == "duration" and r.get("unit") in HOURS and _LEFT.search(_name(r)):
            try:
                left = timedelta(hours=float(r["state"]) * HOURS[r["unit"]])
                return (now + left).isoformat(timespec="seconds") if left > timedelta(0) else None
            except (TypeError, ValueError, OverflowError):  # « unavailable »
                return None
    return None


def read(rows: list[dict]) -> dict:
    """{ temps: { partie: [mesurée, réglée] }, mm: { buse: diamètre }, side, layer, speed, speed_pct, end } ; side : buse qui imprime, « left » ou « right » ; ce que Home Assistant ne donne pas est absent ou None."""
    temps: dict[str, list] = {}
    for r in rows:
        if r.get("class") == "temperature" and r.get("unit") == "°C" and (found := kind(_name(r))):
            temps.setdefault(found[0], [None, None])[found[1]] = _number(r["state"])
    mode = next((r for r in rows if set(SPEEDS) <= set(r["options"]) and r["state"] in SPEEDS), None)
    speed, percent = (mode["state"], _number((mode.get("more") or {}).get("modifier"))) if mode else (None, None)
    side = next((r["state"] for r in rows if set(r["options"]) == {"left", "right"} and r["state"] in r["options"]), None)
    mm = {}
    for r in rows:
        if r.get("class") == "distance" and r.get("unit") == "mm" and (found := kind(_name(r))) and found[0] in ("nozzle", "left", "right"):
            mm[found[0]] = _diameter(r["state"])
    return {"side": side, "mm": mm, "temps": {k: v for k, v in temps.items() if v[0] is not None}, "layer": _layer(rows), "speed": speed, "speed_pct": percent, "end": _end(rows)}
