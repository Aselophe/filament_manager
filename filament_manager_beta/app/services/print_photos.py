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


def due(conn, before: dict | None, now: dict, jobs: list[dict], recorded: list[int | None], gap_s: float) -> dict | None:
    """Photo à prendre : { print, ended_at, until }. `before` : état d'avant ; `jobs` : impressions qui viennent de finir, et
    `recorded` leur numéro, ou None si elle n'a rien imprimé."""
    if before is None or now["status"] not in ha_printers.ENDED or not now.get("camera"):
        return None
    if jobs:  # la pièce sur le plateau est la dernière, et seulement si sa fin a été vue tout de suite
        if recorded[-1] is None or jobs[-1]["missed"] or time.time() - before["at"] > gap_s:
            return None
        ended_at = conn.execute("SELECT ended_at FROM prints WHERE id = ?", (recorded[-1],)).fetchone()[0]
        return {"print": recorded[-1], "ended_at": ended_at, "until": time.time() + TRY_S}
    photo = before.get("photo")
    return photo if photo and time.time() < photo["until"] else None


def take(conn, data_dir: Path, photo: dict, camera: str) -> bool:
    """Prend la photo ; faux s'il faut réessayer."""
    still = print_pictures.camera_still(camera)
    if still is None:
        return False
    with Image.open(io.BytesIO(still)) as img:
        if img.convert("L").getextrema()[1] < DARK:
            return False
        img.thumbnail((SIDE, SIDE))
        # la caméra a pu être lente : impression supprimée entre-temps, ou une autre à ce numéro après une restauration
        p = conn.execute("SELECT * FROM prints WHERE id = ? AND ended_at = ?", (photo["print"], photo["ended_at"])).fetchone()
        if p is None:
            return True
        path = print_pictures.photo_file(data_dir, p)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        img.save(tmp, "JPEG", quality=78)
    tmp.replace(path)
    print_pictures.clean(conn, data_dir)
    return True
