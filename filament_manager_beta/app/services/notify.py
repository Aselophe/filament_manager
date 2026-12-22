"""Alertes « À racheter » annoncées dans Home Assistant (notification sur le téléphone ou dans l'interface).

Choix `notify_target` (Paramètres > Alertes de stock) :
- « off » : rien ;
- « persistent » : notification dans l'interface de Home Assistant (la cloche) ;
- « notify.<service> » : service de notification, par exemple celui du téléphone (notify.mobile_app_…) ;
- « entity:notify.<nom> » : entité de notification (action notify.send_message).

Une alerte est annoncée une seule fois ; elle est réarmée quand le stock repasse au-dessus du seuil. Rien n'est noté
si Home Assistant ne répond pas : l'annonce repart à la vérification suivante.
"""
import json
import logging
import os
import urllib.request
from pathlib import Path

from ..db import connect
from ..errors import Invalid

log = logging.getLogger(__name__)

TARGET_PATTERN = r"^(off|persistent|(entity:)?notify\.[a-z0-9_]+)$"
NOTIFIED_KEY = "alerts_notified"  # paramètre interne : numéros des alertes déjà annoncées
TIMEOUT_S = 10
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


def _call(method: str, path: str, body: dict | None = None):
    base = os.environ.get("HA_API_URL", "http://supervisor/core/api")
    request = urllib.request.Request(
        f"{base}/{path}", method=method, data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {os.environ.get('SUPERVISOR_TOKEN', '')}",
                 "Content-Type": "application/json"})
    with _opener.open(request, timeout=TIMEOUT_S) as r:
        return json.load(r)


def list_targets() -> list[dict]:
    """Appareils et services proposés par Home Assistant : [{ value, label }]."""
    services = next((d["services"] for d in _call("GET", "services") if d.get("domain") == "notify"), {})
    names = sorted((n for n in services if n not in NOT_DEVICES), key=lambda n: (not n.startswith("mobile_app_"), n))
    out = [{"value": f"notify.{n}", "label": n} for n in names]
    entities = [s for s in _call("GET", "states") if s["entity_id"].startswith("notify.")]
    out += [{"value": f"entity:{s['entity_id']}",
             "label": s.get("attributes", {}).get("friendly_name") or s["entity_id"].removeprefix("notify.")}
            for s in entities]
    return out


def send(target: str, title: str, message: str) -> None:
    body = {"title": title, "message": message}
    if target == "persistent":
        _call("POST", "services/persistent_notification/create", {**body, "notification_id": "filotheque_a_racheter"})
    elif target.startswith("entity:"):
        _call("POST", "services/notify/send_message", {**body, "entity_id": target.removeprefix("entity:")})
    else:
        _call("POST", f"services/notify/{target.removeprefix('notify.')}", body)


def send_trial(target: str, lang: str) -> None:
    if not available():
        raise Invalid("Home Assistant n'est pas joignable depuis ce module")
    words = TEXTS[lang]
    try:
        send(target, words["trial_title"], words["trial"])
    except (OSError, ValueError):
        raise Invalid("Home Assistant a refusé l'envoi : choisissez un autre appareil") from None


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
        if target == "off" or not available():
            return 0
        try:
            known = set(json.loads(kv.get(NOTIFIED_KEY, "[]")))
        except (ValueError, TypeError):
            known = set()
        triggered = [a for a in list_alerts(conn) if a["triggered"]]
        fresh = [a for a in triggered if a["id"] not in known]
        noted = {a["id"] for a in triggered} & known  # celles revenues au-dessus du seuil sont réarmées
        if fresh:
            words = TEXTS.get(kv.get("notify_lang", "fr"), TEXTS["fr"])
            try:
                send(target, words["title"], "\n".join(_line(a, words) for a in fresh))
                noted |= {a["id"] for a in fresh}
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
