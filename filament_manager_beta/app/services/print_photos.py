"""Photo de fin d'impression : ce que montre la caméra de l'imprimante quand une impression finit ou s'arrête.

Gardée à côté de l'image du modèle, avec les mêmes règles (voir print_pictures). Sans caméra, ou si elle ne répond pas,
l'impression n'a pas de photo, et rien d'autre ne change. Rien n'est envoyé à l'imprimante : la lumière reste comme elle est."""
import io
import time
from pathlib import Path

from PIL import Image

from . import ha_printers, print_pictures

TRY_S = 120  # au-delà, la pièce a peut-être été retirée
SIDE = 960
DARK = 40  # sur 255 : si rien n'est plus clair, la lumière est éteinte et on ne verrait rien


def due(before: dict | None, now: dict, recorded: list[int], gap_s: float) -> dict | None:
    """Photo à prendre : { print, until }. `before` : état d'avant ; `recorded` : impressions qui viennent d'être enregistrées."""
    if before is None or now["status"] not in ha_printers.ENDED or not now.get("camera"):
        return None
    if recorded:  # fin vue tout de suite : la pièce est encore là
        return {"print": recorded[-1], "until": time.time() + TRY_S} if time.time() - before["at"] <= gap_s else None
    photo = before.get("photo")
    return photo if photo and time.time() < photo["until"] else None


def take(conn, data_dir: Path, print_id: int, camera: str) -> bool:
    """Prend la photo ; faux s'il faut réessayer."""
    still = print_pictures.camera_still(camera)
    if still is None:
        return False
    with Image.open(io.BytesIO(still)) as img:
        if img.convert("L").getextrema()[1] < DARK:
            return False
        img.thumbnail((SIDE, SIDE))
        p = conn.execute("SELECT * FROM prints WHERE id = ?", (print_id,)).fetchone()
        if p is None:  # supprimée entre-temps
            return True
        path = print_pictures.photo_file(data_dir, p)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        img.save(tmp, "JPEG", quality=78)
    tmp.replace(path)
    print_pictures.clean(conn, data_dir)
    return True
