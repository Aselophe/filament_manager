"""Images des impressions : celle du modèle, gardée en petit pour chaque impression, la photo de fin et la caméra de l'imprimante.

Home Assistant n'a que l'image de l'impression en cours : elle est copiée dès qu'elle arrive, puis rangée avec l'impression
quand celle-ci finit. Fichiers de DATA_DIR/prints : `en-cours-<imprimante>.png`, puis `<impression>-<date de fin>.png`,
et `<impression>-<date de fin>-fin.jpg` pour la photo de fin (voir print_photos). La date
évite qu'après une sauvegarde restaurée, une impression montre l'image d'une autre qui avait le même numéro."""
import io
import re
import time
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import quote

from PIL import Image, UnidentifiedImageError

from ..routers._common import spool_state
from . import notify

KEPT = 30  # dernières impressions dont l'image est gardée même si leurs bobines sont finies
RESTORED = "restauration"  # fichier vide, daté de la dernière sauvegarde restaurée
LOST_KEPT_S = 30 * 86400  # après une restauration : le temps de revenir en arrière et de retrouver ces images
MOST = 300  # impressions dont les images sont gardées, en plus de celles à valider : une cinquantaine de Mo au plus
PICTURE_SIDE = 256
CAMERA_SIDE = 1280
CAMERA_TIMEOUT_S = 20  # Home Assistant ouvre d'abord la vidéo
NOT_AN_IMAGE = (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError)


def _dir(data_dir: Path) -> Path:
    return Path(data_dir) / "prints"


def current_file(data_dir: Path, printer_id: int) -> Path:
    return _dir(data_dir) / f"en-cours-{printer_id}.png"


def _digits(p) -> str:
    return re.sub(r"\D", "", p["ended_at"])


def print_file(data_dir: Path, p) -> Path:
    """`p` : ligne de la table prints."""
    return _dir(data_dir) / f"{p['id']}-{_digits(p)}.png"


def print_url(data_dir: Path, p) -> str | None:
    return f"api/prints/{p['id']}/picture?v={_digits(p)}" if print_file(data_dir, p).is_file() else None


def photo_file(data_dir: Path, p) -> Path:
    """Photo de la caméra à la fin de l'impression."""
    return _dir(data_dir) / f"{p['id']}-{_digits(p)}-fin.jpg"


def photo_url(data_dir: Path, p) -> str | None:
    return f"api/prints/{p['id']}/photo?v={_digits(p)}" if photo_file(data_dir, p).is_file() else None


def keep_current(data_dir: Path, printer_id: int, entity: str) -> bool:
    """Copie l'image du modèle que montre Home Assistant ; faux si elle ne vient pas."""
    try:
        with Image.open(io.BytesIO(notify.download(f"image_proxy/{quote(entity)}"))) as img:
            img = img.convert("RGBA")  # fond transparent gardé
        img.thumbnail((PICTURE_SIDE, PICTURE_SIDE))
        path = current_file(data_dir, printer_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        img.save(tmp, "PNG")
        tmp.replace(path)
    except (*notify.UNREACHABLE, *NOT_AN_IMAGE):
        return False
    return True


def give(conn, data_dir: Path, printer_id: int, print_id: int) -> None:
    """L'image en cours devient celle de cette impression ; celles qui ne servent plus sont supprimées."""
    p = conn.execute("SELECT * FROM prints WHERE id = ?", (print_id,)).fetchone()
    current_file(data_dir, printer_id).replace(print_file(data_dir, p))
    clean(conn, data_dir)


# ---------- Lesquelles garder ----------

RULE_KEY = "print_pictures_keep"
# choix de Paramètres > Historique et images : règle et son nombre (bobines finies, mois ou Mo)
RULES = {"auto": ("auto", None), "finie": ("bobines", 0), **{f"bobines-{n}": ("bobines", n) for n in (2, 3, 5, 10)},
         **{f"mois-{n}": ("mois", n) for n in (1, 3, 6, 12)}, **{f"mo-{n}": ("mo", n) for n in (10, 20, 50, 100)}}


def rule(conn) -> str:
    """Règle choisie ; « auto » si elle n'a jamais été choisie, ou si elle est inconnue de cette version."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (RULE_KEY,)).fetchone()
    return row["value"] if row and row["value"] in RULES else "auto"


def _today() -> date:
    return date.today()


def first_day(months: int) -> str:
    """Premier jour gardé quand on garde `months` mois : le même jour du mois, ou le dernier de ce mois."""
    today = _today()
    y, m = divmod(today.year * 12 + today.month - 1 - months, 12)
    return date(y, m + 1, min(today.day, monthrange(y, m + 1)[1])).isoformat()


@dataclass
class Picture:
    file: Path
    size: int
    rank: int  # 0 : la dernière impression
    pending: bool
    day: str
    spools: set[int | None]


def size(f: Path) -> int:
    try:
        return f.stat().st_size
    except FileNotFoundError:  # supprimée entre-temps
        return 0


def _files(data_dir: Path) -> set[Path]:
    folder = _dir(data_dir)
    return {f for f in folder.iterdir() if re.fullmatch(r"\d+-\d+(\.png|-fin\.jpg)", f.name)} if folder.is_dir() else set()


def pictures(conn, data_dir: Path) -> tuple[list[Picture], set[Path]]:
    """Images des impressions, la plus récente d'abord, et fichiers qui ne sont plus à aucune."""
    files = _files(data_dir)  # avant les impressions : une image rangée pendant ce temps a déjà la sienne
    spools: dict[int, set[int | None]] = {}
    for l in conn.execute("SELECT print_id, spool_id FROM print_lines"):
        spools.setdefault(l["print_id"], set()).add(l["spool_id"])
    found = [Picture(f, size(f), n, p["status"] == "attente", p["ended_at"][:10], spools.get(p["id"], set()))
             for n, p in enumerate(conn.execute("SELECT * FROM prints ORDER BY id DESC").fetchall())
             for f in (print_file(data_dir, p), photo_file(data_dir, p)) if f in files]
    return found, files - {p.file for p in found}


def spools_in_order(conn) -> tuple[set[int], list[int]]:
    """Bobines des impressions : celles qui servent encore, et celles finies ou sorties du stock, la dernière d'abord."""
    in_use, done = set(), []
    for s in conn.execute("SELECT * FROM spools WHERE id IN (SELECT spool_id FROM print_lines)").fetchall():
        state = spool_state(conn, s)
        if state.status in ("terminee", "sortie"):
            done.append((s["exit_at"] or state.finished_at or "", s["id"]))
        else:
            in_use.add(s["id"])
    return in_use, [i for _, i in sorted(done, reverse=True)]


def kept(found: list[Picture], in_use: set[int], done: list[int], choice: str) -> list[Picture]:
    """Celles que garde ce choix ; toujours celles à valider.
    auto : une bobine pas encore finie, ou une des toutes dernières impressions, car une bobine peut être marquée finie par
    erreur ; au-delà de MOST, les plus anciennes partent aussi."""
    kind, n = RULES[choice]
    others = [p for p in found if not p.pending]
    if kind == "auto":
        good = [p for p in others if p.rank < KEPT or p.spools & in_use]
        ranks = set(sorted({p.rank for p in good})[:MOST])
        good = [p for p in good if p.rank in ranks]
    elif kind == "bobines":
        spools = in_use | set(done[:n])
        # sans bobine connue (non notée ou supprimée), aucune n'est finie : gardée comme une des toutes dernières
        good = [p for p in others if p.spools & spools or p.rank < KEPT and not p.spools - {None}]
    elif kind == "mois":
        good = [p for p in others if p.day >= first_day(n)]
    else:  # les dernières, tant qu'elles tiennent
        good, room = [], n * 1024 * 1024 - sum(p.size for p in found if p.pending)
        for p in others:
            room -= p.size
            if room < 0:
                break
            good.append(p)
    return [p for p in found if p.pending] + good


def restored(data_dir: Path) -> None:
    """Une sauvegarde vient d'être restaurée : les images des impressions qu'elle n'a pas sont gardées quelque temps."""
    if _dir(data_dir).is_dir():
        (_dir(data_dir) / RESTORED).touch()


def _just_restored(data_dir: Path) -> bool:
    mark = _dir(data_dir) / RESTORED
    return mark.is_file() and time.time() - mark.stat().st_mtime < LOST_KEPT_S


def clean(conn, data_dir: Path) -> None:
    """Supprime les images que la règle choisie ne garde pas."""
    found, lost = pictures(conn, data_dir)
    if _just_restored(data_dir):
        lost = set()
    keep = {p.file for p in kept(found, *spools_in_order(conn), rule(conn))}
    for f in lost | {p.file for p in found} - keep:
        f.unlink(missing_ok=True)


def clear(conn, data_dir: Path) -> None:
    """Supprime toutes les images, sauf celles des impressions à valider et en cours."""
    found, lost = pictures(conn, data_dir)
    for f in lost | {p.file for p in found if not p.pending}:
        f.unlink(missing_ok=True)


def _placeholder(img: Image.Image) -> bool:
    """Caméra injoignable : ha-bambulab dessine un point d'exclamation rouge sur fond noir."""
    (_, red), (_, green), (_, blue) = img.getextrema()
    return red > 200 and green < 60 and blue < 60


def camera_still(entity: str) -> bytes | None:
    """Image de la caméra en ce moment (JPEG) ; None si elle ne répond pas."""
    try:
        with Image.open(io.BytesIO(notify.download(f"camera_proxy/{quote(entity)}", CAMERA_TIMEOUT_S))) as img:
            img = img.convert("RGB")
    except (*notify.UNREACHABLE, *NOT_AN_IMAGE):
        return None
    if _placeholder(img):
        return None
    img.thumbnail((CAMERA_SIDE, CAMERA_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue()
