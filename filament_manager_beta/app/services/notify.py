"""Alertes « À racheter » annoncées dans Home Assistant (notification sur le téléphone ou dans l'interface).

Choix `notify_target` (Paramètres > Alertes de stock) :
- « off » : rien ;
- « persistent » : notification dans l'interface de Home Assistant (la cloche) ;
- « notify.<service> » : service de notification, par exemple celui du téléphone (notify.mobile_app_…) ;
- « entity:notify.<nom> » : entité de notification (action notify.send_message).

Une alerte est annoncée une seule fois (de nouveau si on la modifie) ; elle est réarmée quand le stock repasse au-dessus du seuil. Rien n'est noté
si Home Assistant ne répond pas : l'annonce repart à la vérification suivante.
"""
import json
import logging
import os
import re
import urllib.request
from http.client import HTTPException
from pathlib import Path

from ..db import connect
from ..errors import Invalid

log = logging.getLogger(__name__)

TARGET_PATTERN = r"^(off|persistent|(entity:)?notify\.[a-z0-9_]+)$"
NOTIFIED_KEY = "alerts_notified"  # paramètre interne : signatures des alertes déjà annoncées (voir _signature)
TIMEOUT_S = 10
MAX_DOWNLOAD = 15 * 1024 * 1024
UNREACHABLE = (OSError, ValueError, HTTPException)
# services du domaine « notify » qui ne désignent pas un appareil
NOT_DEVICES = ("persistent_notification", "send_message")
# réseau interne : jamais par un proxy
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

TEXTS = {
    "fr": {"title": "Filament à racheter", "none": "il ne reste aucune bobine neuve", "one": "il reste 1 bobine neuve",
           "many": "il reste {n} bobines neuves", "grams": "il reste {n} g", "line": "{what} : {left}",
           "brands": " (toutes marques)",
           "trial_title": "Filothèque", "trial": "Essai réussi : les alertes « À racheter » arriveront ici."},
    "en": {"title": "Filament to buy again", "none": "no new spool left", "one": "1 new spool left",
           "many": "{n} new spools left", "grams": "{n} g left", "line": "{what}: {left}",
           "brands": " (all brands)",
           "trial_title": "Filothèque", "trial": "It works: \"To buy again\" alerts will arrive here."},
}


def available() -> bool:
    """Home Assistant joignable : le Supervisor donne un jeton au module (config.yaml, homeassistant_api)."""
    return bool(os.environ.get("SUPERVISOR_TOKEN"))


def api_url() -> str:
    return os.environ.get("HA_API_URL", "http://supervisor/core/api")


def _open(method: str, path: str, body: dict | None = None, timeout: float = TIMEOUT_S):
    request = urllib.request.Request(
        f"{api_url()}/{path}", method=method, data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {os.environ.get('SUPERVISOR_TOKEN', '')}",
                 "Content-Type": "application/json"})
    return _opener.open(request, timeout=timeout)


def call(method: str, path: str, body: dict | None = None):
    with _open(method, path, body) as r:
        return json.load(r)


def download(path: str, timeout: float = TIMEOUT_S) -> bytes:
    """Fichier donné par Home Assistant (image, caméra)."""
    return fetch(path, timeout)[0]


def fetch(path: str, timeout: float = TIMEOUT_S) -> tuple[bytes, str]:
    """Le même, avec son type."""
    with _open("GET", path, timeout=timeout) as r:
        data, kind = r.read(MAX_DOWNLOAD + 1), r.headers.get("Content-Type") or "application/octet-stream"
    if len(data) > MAX_DOWNLOAD:
        raise ValueError("fichier trop volumineux")
    return data, kind


def list_targets() -> list[dict]:
    """Appareils et services proposés par Home Assistant : [{ value, label }]."""
    services = next((d["services"] for d in call("GET", "services") if d.get("domain") == "notify"), {})
    names = sorted((n for n in services if n not in NOT_DEVICES), key=lambda n: (not n.startswith("mobile_app_"), n))
    out = [{"value": f"notify.{n}", "label": n} for n in names]
    entities = [s for s in call("GET", "states") if s["entity_id"].startswith("notify.")]
    out += [{"value": f"entity:{s['entity_id']}",
             "label": s.get("attributes", {}).get("friendly_name") or s["entity_id"].removeprefix("notify.")}
            for s in entities]
    return out


def send(target: str, title: str, message: str, notification_id: str) -> None:
    """`notification_id` : pour la cloche, une notification remplace la précédente du même nom."""
    body = {"title": title, "message": message}
    if target == "persistent":
        call("POST", "services/persistent_notification/create", {**body, "notification_id": notification_id})
    elif target.startswith("entity:"):
        call("POST", "services/notify/send_message", {**body, "entity_id": target.removeprefix("entity:")})
    else:
        call("POST", f"services/notify/{target.removeprefix('notify.')}", body)


def send_trial(target: str, lang: str) -> None:
    if not available():
        raise Invalid("Home Assistant n'est pas joignable depuis ce module")
    words = TEXTS[lang]
    try:
        send(target, words["trial_title"], words["trial"], "filotheque_essai")
    except (OSError, ValueError):
        raise Invalid("Home Assistant a refusé l'envoi : choisissez un autre appareil") from None


def _signature(a: dict) -> str:
    """Ce que surveille l'alerte. Pas son numéro : SQLite redonne celui d'une alerte supprimée, et une restauration les change."""
    return json.dumps([a[k] for k in ("material_id", "filament_id", "color_name", "unit", "threshold")], ensure_ascii=False)


def _line(a: dict, words: dict) -> str:
    n = a["current"]
    left = words["grams"].format(n=n) if a["unit"] == "g" else \
        words["none"] if n == 0 else words["one"] if n == 1 else words["many"].format(n=n)
    what = a["target_label"].replace(TEXTS["fr"]["brands"], words["brands"])
    return words["line"].format(what=what, left=left)


def notify_alerts(data_dir: Path) -> int:
    """Annonce les alertes nouvellement déclenchées, en un seul message ; renvoie leur nombre."""
    from ..routers.alerts import list_alerts  # import tardif : les routeurs importent ce module

    conn = connect(Path(data_dir))
    try:
        kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
        target = kv.get("notify_target", "off")
        if target == "off" or not re.fullmatch(TARGET_PATTERN, target) or not available():
            return 0
        try:
            known = set(json.loads(kv.get(NOTIFIED_KEY, "[]")))
        except (ValueError, TypeError):
            known = set()
        triggered = {_signature(a): a for a in list_alerts(conn) if a["triggered"]}
        fresh = [a for key, a in triggered.items() if key not in known]
        noted = set(triggered) & known  # celles revenues au-dessus du seuil sont réarmées
        if fresh:
            words = TEXTS.get(kv.get("notify_lang", "fr"), TEXTS["fr"])
            # la cloche remplace son message précédent : il reprend donc toutes les alertes en cours
            told = triggered.values() if target == "persistent" else fresh
            try:
                try:
                    send(target, words["title"], "\n".join(_line(a, words) for a in told), "filotheque_a_racheter")
                except TimeoutError:  # demande partie, réponse trop lente : ne pas renvoyer le même message sans fin
                    log.warning("Alertes de stock : Home Assistant a tardé à répondre")
                noted = set(triggered)
            except (OSError, ValueError) as e:
                log.warning("Alertes de stock : Home Assistant n'a pas pris l'annonce (%s)", e)
                fresh = []
        if noted != known:
            conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)"
                         " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (NOTIFIED_KEY, json.dumps(sorted(noted))))
            conn.commit()
        return len(fresh)
    finally:
        conn.close()
