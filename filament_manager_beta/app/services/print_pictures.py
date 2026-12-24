"""Images des impressions : celle du modèle, gardée en petit pour chaque impression, et la caméra de l'imprimante.

Home Assistant n'a que l'image de l'impression en cours : elle est copiée dès qu'elle arrive, puis rangée avec l'impression
quand celle-ci finit. Fichiers de DATA_DIR/prints : `en-cours-<imprimante>.png`, puis `<impression>-<date de fin>.png`. La date
évite qu'après une sauvegarde restaurée, une impression montre l'image d'une autre qui avait le même numéro."""
import io
import re
from pathlib import Path
from urllib.parse import quote

from PIL import Image, UnidentifiedImageError

from . import notify

KEPT = 200  # images gardées : au-delà, les plus anciennes sont supprimées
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


def give(data_dir: Path, printer_id: int, p) -> None:
    """L'image en cours devient celle de l'impression enregistrée `p`."""
    try:
        current_file(data_dir, printer_id).replace(print_file(data_dir, p))
        files = [f for f in _dir(data_dir).glob("*.png") if f.name[0].isdigit()]
        for f in sorted(files, key=lambda f: int(f.name.split("-")[0]), reverse=True)[KEPT:]:
            f.unlink(missing_ok=True)
    except OSError:  # une image en moins ne doit pas empêcher d'enregistrer l'impression
        pass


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
