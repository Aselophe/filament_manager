"""Une suite de lectures de l'imprimante -> les impressions finies : ce qui a été utilisé, et ce qui reste incertain.

Aucun accès à la base ni à Home Assistant : voir ha_printers pour la forme d'une lecture.

Une impression finie : { name, start, completed, missed, total, parts, length, guessed, resumed }
- missed : sa fin n'a pas été vue (une autre a commencé), les chiffres sont ceux prévus ;
- resumed : peut-être la suite d'une impression déjà enregistrée (voir continues) ;
- guessed : arrêtée sans qu'on sache où elle en était, tout le poids prévu est donné ;
- total : grammes, 0 si l'imprimante n'en donne pas ; length : millimètres consommés, ou None ;
- parts : { place : grammes, ou None si le partage est inconnu } ; vide si aucune place n'est connue.
"""
from datetime import datetime

from .ha_printers import ACTIVE, ENDED

DONE_PERCENT = 98  # revenue au repos sans dire « terminée » : finie si l'avancement vu était au moins celui-ci
ANOTHER_AFTER_S = 600  # début plus tardif d'au moins dix minutes : c'est une autre impression
DROP_PERCENT = 30  # sans heure de début : l'avancement est reparti de plus bas
KEPT = ("job", "progress", "total", "length", "start")


def _is_external(place: str) -> bool:
    return place.startswith("External Spool")


def _same_name(a: dict, b: dict) -> bool:
    """Un nom pas encore (ou plus) connu ne distingue pas deux impressions."""
    return a["job"] is None or b["job"] is None or a["job"] == b["job"]


def _started_later(seen: dict, now: dict) -> bool | None:
    """La lecture parle d'une impression commencée après celle qu'on suit ; None si on ne sait pas."""
    try:
        gap = datetime.fromisoformat(now["start"]) - datetime.fromisoformat(seen["start"])
    except (TypeError, ValueError):
        return None
    return gap.total_seconds() > ANOTHER_AFTER_S


def _less(now: float | None, seen: float | None) -> bool:
    return now is not None and seen is not None and now < seen


def _another(seen: dict, now: dict) -> bool:
    """La lecture parle d'une autre impression que celle qu'on suit."""
    later = _started_later(seen, now)
    if later:
        return True
    if not _same_name(seen, now):
        # un nom peut changer en route (« plate_1 » puis le vrai titre) : même poids, et rien ne repart de plus bas
        if _less(now["progress"], seen["progress"]) or _less(now["length"], seen["length"]):
            return True
        if now["total"] and seen["total"]:
            return abs(now["total"] - seen["total"]) > max(1, 0.02 * seen["total"])
        return later is None and not (now["total"] or seen["total"])
    # avancement à 0 ou inconnu : peut-être Home Assistant qui redémarre
    return later is None and bool(now["progress"]) and (seen["progress"] or 0) - now["progress"] >= DROP_PERCENT


def _merged(now: dict, seen: dict | None) -> dict:
    """La lecture du moment, complétée par ce qu'elle ne dit plus, avec les places vues depuis le début."""
    seen = seen or {}
    out = {**now, **{k: seen[k] for k in KEPT if k in seen and not now[k]}}
    external = {p for p in now["trays"] if _is_external(p)} | ({now["active"]} if now["active"] and _is_external(now["active"]) else set())
    out["external"] = sorted({*seen.get("external", ()), *external})
    out["ams"] = {p: g for p, g in now["trays"].items() if not _is_external(p)} or seen.get("ams", {})
    out["sources"] = sorted({*seen.get("sources", ()), *([now["active"]] if now["active"] else [])})
    return out


def _parts(job: dict) -> dict[str, float | None]:
    """Grammes prévus par place. Un support externe reçoit ce que les places d'AMS ne comptent pas : tant qu'il sert,
    ha-bambulab lui donne le poids entier."""
    if not job["total"] or not (job["ams"] or job["external"]):
        return dict.fromkeys(job["sources"])
    if not job["ams"] and any(not _is_external(p) for p in job["sources"]):
        return dict.fromkeys([*job["external"], *(p for p in job["sources"] if not _is_external(p))])  # partage jamais donné
    if not job["external"]:
        return dict(job["ams"])
    rest = job["total"] - sum(job["ams"].values())
    if job["ams"] and rest < max(1, 0.02 * job["total"]):
        return dict(job["ams"])
    return {**job["ams"], **dict.fromkeys(job["external"], rest if len(job["external"]) == 1 else None)}


def _result(job: dict, part: float = 1, **more) -> dict:
    return {"name": job["job"], "start": job["start"], "total": job["total"] * part, "length": job["length"] or None,
            "parts": {p: None if g is None else g * part for p, g in _parts(job).items()}, "missed": False, "guessed": False, "resumed": False, **more}


def _missed(seen: dict) -> dict:
    """Une autre impression a commencé : celle-ci est finie sans avoir été vue. Tout le poids prévu, à vérifier."""
    job = dict(seen)
    if job["length"] and (job["progress"] or 0) >= 20:
        job["length"] *= 100 / min(job["progress"], 100)
    return _result(job, completed=True, missed=True)


def _ended(seen: dict, now: dict) -> dict | None:
    """L'impression qui vient de finir ; None si rien n'a été imprimé."""
    if now["status"] == "idle" and not _same_name(seen, now):  # au repos, déjà sur le fichier suivant
        now = {**now, **dict.fromkeys(KEPT), "trays": {}, "active": None}
    # ce qui a été vu pendant l'impression compte plus que la dernière lecture, parfois déjà vidée
    job = {**seen, **{k: now[k] for k in KEPT if not seen[k]}}
    if not (seen["ams"] or seen["external"] or seen["sources"]):
        job |= {k: v for k, v in _merged(now, None).items() if k in ("ams", "external", "sources")}
    job["length"] = max(seen["length"] or 0, now["length"] or 0) or None
    progress = max((p for p in (seen["progress"], now["progress"]) if p is not None), default=None)
    completed = now["status"] == "done" or (now["status"] == "idle" and (progress or 0) >= DONE_PERCENT)
    # avancement inconnu : tout le poids prévu, à corriger
    part = 1 if completed or progress is None else min(progress, 100) / 100
    if part == 0 and not job["length"]:
        return None
    return _result(job, part, completed=completed, guessed=not completed and progress is None and bool(job["total"] or not job["length"]))


def continues(last: dict | None, seen: dict) -> bool:
    """L'impression suivie reprend peut-être la dernière enregistrée : une erreur, puis « Reprendre », ou une fin revue. Même
    nom, et vue dès le début au moins aussi avancée que l'autre à sa fin. `last` et `seen["first"]` : { job, start, progress,
    length }, de la dernière à sa fin et de celle-ci à ses premiers chiffres."""
    if not last or not _same_name(last, seen) or _started_later(last, seen):
        return False
    first = seen["first"]
    return any(last[k] and first[k] is not None and first[k] >= last[k] for k in ("progress", "length"))


def leftover(ended: dict | None, now: dict) -> bool:
    """L'imprimante démarre, mais montre encore le nom et l'avancement de l'impression d'avant (`ended` : dernière lecture finie)."""
    return bool(ended and now["status"] in ACTIVE and now["progress"]
                and (now["job"], now["progress"]) == (ended["job"], ended["progress"]))


def follow(seen: dict | None, now: dict) -> tuple[dict | None, list[dict]]:
    """(impression encore suivie, impressions qui viennent de finir). `seen` : ce que `follow` a rendu la fois d'avant."""
    if now["status"] in ACTIVE:
        if seen and now["progress"] is None and seen["progress"] is not None and not _same_name(seen, now) \
                and not _started_later(seen, now):
            return seen, []  # nouveau nom, avancement pas encore connu : la lecture suivante dira
        if seen and _another(seen, now):
            return _merged(now, None), [_missed(seen)]
        return _merged(now, seen), []
    if seen is None or now["status"] not in ENDED:  # hors ligne, en préparation : on attend de savoir
        return seen, []
    if now["status"] != "idle" and _another(seen, now):
        last = _ended(_merged(now, None), now)
        return None, [_missed(seen)] + ([last] if last else [])
    job = _ended(seen, now)
    return None, [job] if job else []


def needed(job: dict, has_ams: bool = False) -> dict[str | None, float]:
    """Grammes prévus pour toute l'impression en cours : par place, ou { None : total } si la place est inconnue.
    `has_ams` : le poids entier donné au support externe est peut-être partagé avec l'AMS, on ne sait pas encore."""
    job = _merged(job, job)
    if has_ams and job["external"] and not job["ams"]:
        return {}
    parts = {p: g for p, g in _parts(job).items() if g}
    return parts or ({None: job["total"]} if job["total"] else {})
