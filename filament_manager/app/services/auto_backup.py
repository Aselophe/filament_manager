"""Sauvegarde automatique : une archive par jour (même format que « Sauvegarder »), conservée 31 jours,
puis la plus récente de chaque mois (toutes, ou les 12 dernières).

Endroits : le module (`<data>/backups/auto`) et/ou le dossier partagé de Home Assistant (`/share/<slug>`),
selon le paramètre `auto_backup_target` (module, share, both, off). Seuls les fichiers `auto-AAAA-MM-JJ.zip`
sont touchés par le tri. Elles sont exclues des sauvegardes de Home Assistant (config.yaml, backup_exclude),
qui contiennent déjà les données elles-mêmes.
"""
import logging
import re
import threading
from datetime import date
from pathlib import Path

from ..db import connect

log = logging.getLogger(__name__)

# une seule restauration ou sauvegarde automatique à la fois : base et photos sont remplacées en deux temps
data_lock = threading.Lock()

AUTO_NAME = re.compile(r"auto-(\d{4})-(\d{2})-(\d{2})\.zip")
RECENT_DAYS = 31
MONTHLY_LIMIT = {"all": None, "12": 12}
TARGETS = {"module": ("module",), "share": ("share",), "both": ("module", "share"), "off": ()}


def keep_dates(dates: list[date], today: date, monthly: str) -> set[date]:
    """Dates à conserver : toutes celles des 31 derniers jours ; pour les mois sans aucune de celles-ci,
    la plus récente du mois (les `MONTHLY_LIMIT[monthly]` mois les plus récents seulement)."""
    recent = {d for d in dates if (today - d).days < RECENT_DAYS}
    covered = {(d.year, d.month) for d in recent}
    latest: dict[tuple, date] = {}
    for d in dates:
        if d in recent or (d.year, d.month) in covered:
            continue
        key = (d.year, d.month)
        latest[key] = max(latest.get(key, d), d)
    monthly_kept = sorted(latest.values(), reverse=True)
    limit = MONTHLY_LIMIT.get(monthly)
    if limit is not None:
        monthly_kept = monthly_kept[:limit]
    return recent | set(monthly_kept)


def auto_files(folder: Path) -> list[tuple[Path, date]]:
    """Sauvegardes automatiques d'un dossier, de la plus récente à la plus ancienne."""
    out = []
    if folder.is_dir():
        for path in folder.iterdir():
            m = AUTO_NAME.fullmatch(path.name)
            if not m or not path.is_file():
                continue
            try:
                out.append((path, date(int(m.group(1)), int(m.group(2)), int(m.group(3)))))
            except ValueError:
                continue
    return sorted(out, key=lambda x: x[1], reverse=True)


def share_available(share_dir: Path | None) -> bool:
    """Dossier partagé monté (/share) : son parent existe."""
    return share_dir is not None and share_dir.parent.is_dir()


def folders(data_dir: Path, share_dir: Path | None) -> dict[str, Path | None]:
    return {"module": Path(data_dir) / "backups" / "auto", "share": share_dir}


def _write(conn, data_dir: Path, folder: Path, today: date) -> None:
    from ..routers.backup import write_archive  # import tardif : le routeur importe ce module

    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"auto-{today.isoformat()}.zip"
    if target.exists():
        return
    tmp = folder / f".auto-{today.isoformat()}.tmp"
    try:
        write_archive(conn, data_dir, tmp)
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)


def _prune(folder: Path, today: date, monthly: str) -> None:
    files = auto_files(folder)
    kept = keep_dates([d for _, d in files], today, monthly)
    for path, d in files:
        if d not in kept:
            path.unlink(missing_ok=True)


def run_auto_backup(data_dir: Path, share_dir: Path | None, today: date) -> dict[str, str]:
    with data_lock:
        return _run(data_dir, share_dir, today)


def _run(data_dir: Path, share_dir: Path | None, today: date) -> dict[str, str]:
    """Écrit la sauvegarde du jour là où elle manque, puis applique la conservation.
    Résultat par endroit choisi : « ok », « inaccessible » ou « erreur »."""
    data_dir = Path(data_dir)
    conn = connect(data_dir)
    try:
        kv = dict(conn.execute("SELECT key, value FROM settings").fetchall())
        target = kv.get("auto_backup_target", "module")
        monthly = kv.get("auto_backup_monthly", "12")
        result = {}
        for place in TARGETS.get(target, ()):
            folder = folders(data_dir, share_dir)[place]
            if place == "share" and not share_available(share_dir):
                result[place] = "inaccessible"
                log.warning("Sauvegarde automatique : dossier partagé inaccessible (%s)", share_dir)
                continue
            try:
                # tri d'abord : libère la place même si l'écriture échoue ensuite (disque plein)
                _prune(folder, today, monthly)
                _write(conn, data_dir, folder, today)
                result[place] = "ok"
            except Exception:  # un endroit en échec n'empêche pas l'autre
                log.exception("Sauvegarde automatique impossible dans %s", folder)
                result[place] = "erreur"
        return result
    finally:
        conn.close()
