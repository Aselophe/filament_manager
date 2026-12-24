"""Durée de conservation des impressions : l'historique et ses chiffres d'un côté, les images de l'autre (voir print_pictures).

Une impression effacée n'emporte que sa ligne et son résultat : le relevé de restant de la bobine reste, donc le restant, le
consommé et les dépenses ne changent pas. Celles à valider ne sont jamais effacées."""
from pathlib import Path

from ..db import connect
from ..errors import Conflict
from . import print_pictures
from .auto_backup import data_lock

HISTORY_KEY = "print_history_keep"
HISTORY = {"tout": None, "24": 24, "12": 12, "6": 6, "3": 3, "1": 1}  # mois gardés
# trop anciennes, comme tous leurs relevés : une impression validée bien plus tard reste avec le sien, qui sinon passerait pour
# une pesée (voir print_correct)
OLD = ("status <> 'attente' AND substr(ended_at, 1, 10) < :first AND NOT EXISTS (SELECT 1 FROM print_lines l"
       " JOIN remaining_events e ON e.id = l.event_id WHERE l.print_id = prints.id AND substr(e.at, 1, 10) >= :first)")
CHANGED = "Il y a maintenant plus à effacer que ce qui était annoncé : vérifiez, puis recommencez"


def _history(conn) -> str:
    """Durée choisie ; « tout » si elle ne l'a jamais été, ou si elle est inconnue de cette version."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (HISTORY_KEY,)).fetchone()
    return row["value"] if row and row["value"] in HISTORY else "tout"


def _old(conn, choice: str) -> list:
    """Impressions que ce choix efface maintenant."""
    months = HISTORY[choice]
    return conn.execute(f"SELECT * FROM prints WHERE {OLD}", {"first": print_pictures.first_day(months)}).fetchall() if months else []


def _apply(conn, data_dir: Path) -> int:
    """Efface ce que les choix enregistrés ne gardent pas, et valide la transaction ; renvoie le nombre d'impressions parties."""
    old = _old(conn, _history(conn))
    conn.executemany("DELETE FROM prints WHERE id = ?", [(p["id"],) for p in old])
    conn.commit()
    for p in old:
        for f in (print_pictures.print_file(data_dir, p), print_pictures.photo_file(data_dir, p)):
            f.unlink(missing_ok=True)
    print_pictures.clean(conn, data_dir)
    return len(old)


def _erased(found: list, spools: tuple, choice: str) -> dict:
    keep = {p.file for p in print_pictures.kept(found, *spools, choice)}
    gone = [p.size for p in found if p.file not in keep]
    return {"count": len(gone), "bytes": sum(gone)}


def storage(conn, data_dir: Path) -> dict:
    """Ce qui est gardé, les deux choix, et ce que chaque choix possible effacerait maintenant."""
    prints = conn.execute("SELECT COUNT(*), MIN(ended_at) FROM prints").fetchone()
    found, lost = print_pictures.pictures(conn, data_dir)
    spools = print_pictures.spools_in_order(conn)
    clearable = [p.size for p in found if not p.pending] + [print_pictures.size(f) for f in lost]
    waiting = [p.size for p in found if p.pending]
    return {"prints": {"count": prints[0], "since": prints[1]},
            "images": {"count": len(clearable) + len(waiting), "bytes": sum(clearable) + sum(waiting), "clearable": len(clearable), "clearable_bytes": sum(clearable)},
            "history": _history(conn), "history_erases": {c: len(_old(conn, c)) for c in HISTORY},
            "pictures": print_pictures.rule(conn), "pictures_erases": {c: _erased(found, spools, c) for c in print_pictures.RULES}}


def choose(data_dir: Path, history: str | None, pictures: str | None, confirmed: int) -> dict:
    """Enregistre les choix donnés et les applique tout de suite. Si des impressions partent, une copie de sécurité est écrite
    d'abord. `confirmed` : nombre d'impressions et d'images que la personne a accepté d'effacer ; au-delà, rien n'est fait."""
    from ..routers.backup import keep_safety_copy  # import tardif : le routeur importe ce paquet

    with data_lock:
        conn = connect(data_dir)
        try:
            old = _old(conn, history) if history is not None else []
            found, _ = print_pictures.pictures(conn, data_dir)
            gone = _erased(found, print_pictures.spools_in_order(conn), pictures)["count"] if pictures is not None else 0
            if len(old) + gone > confirmed:
                raise Conflict(CHANGED)
            if old:
                keep_safety_copy(conn, data_dir)
            conn.execute("BEGIN IMMEDIATE")
            for key, value in ((HISTORY_KEY, history), (print_pictures.RULE_KEY, pictures)):
                if value is not None:
                    conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)"
                                 " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
            erased = _apply(conn, data_dir)
            return {**storage(conn, data_dir), "erased": erased}
        finally:
            conn.close()


def apply(data_dir: Path) -> None:
    """Applique les choix enregistrés, au fil du temps."""
    with data_lock:
        conn = connect(data_dir)
        try:
            conn.execute("BEGIN IMMEDIATE")
            _apply(conn, data_dir)
        finally:
            conn.close()


def clear_pictures(conn, data_dir: Path, confirmed: int) -> dict:
    """Vide les images, sauf celles des impressions à valider."""
    if storage(conn, data_dir)["images"]["clearable"] > confirmed:
        raise Conflict(CHANGED)
    print_pictures.clear(conn, data_dir)
    return storage(conn, data_dir)
