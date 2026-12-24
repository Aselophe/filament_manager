"""Durée de conservation des impressions : l'historique et ses chiffres d'un côté, les images de l'autre (voir print_pictures).

Une impression effacée n'emporte que sa ligne et son résultat : le relevé de restant de la bobine reste, donc le restant, le
consommé et les dépenses ne changent pas. Celles à valider ne sont jamais effacées."""
from pathlib import Path

from ..db import connect
from . import print_pictures
from .auto_backup import data_lock

HISTORY_KEY = "print_history_keep"
HISTORY = {"tout": None, "24": 24, "12": 12, "6": 6, "3": 3, "1": 1}  # mois gardés
OLD = "status <> 'attente' AND substr(ended_at, 1, 10) < ?"


def _history(conn) -> str:
    """Durée choisie ; « tout » si elle ne l'a jamais été, ou si elle est inconnue de cette version."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (HISTORY_KEY,)).fetchone()
    return row["value"] if row and row["value"] in HISTORY else "tout"


def _old_count(conn, choice: str) -> int:
    months = HISTORY[choice]
    return conn.execute(f"SELECT COUNT(*) FROM prints WHERE {OLD}", (print_pictures.first_day(months),)).fetchone()[0] if months else 0


def _erase_old(conn) -> int:
    months = HISTORY[_history(conn)]
    return conn.execute(f"DELETE FROM prints WHERE {OLD}", (print_pictures.first_day(months),)).rowcount if months else 0


def storage(conn, data_dir: Path) -> dict:
    """Ce qui est gardé, les deux choix, et ce que chaque choix possible effacerait maintenant."""
    prints = conn.execute("SELECT COUNT(*), MIN(ended_at) FROM prints").fetchone()
    found, _ = print_pictures.pictures(conn, data_dir)
    spools = print_pictures.spools_in_order(conn)

    def erased(choice: str) -> dict:
        keep = {p.file for p in print_pictures.kept(found, *spools, choice)}
        gone = [p.size for p in found if p.file not in keep]
        return {"count": len(gone), "bytes": sum(gone)}

    clearable = [p.size for p in found if not p.pending]
    return {"prints": {"count": prints[0], "since": prints[1]},
            "images": {"count": len(found), "bytes": sum(p.size for p in found), "clearable": len(clearable), "clearable_bytes": sum(clearable)},
            "history": _history(conn), "history_erases": {c: _old_count(conn, c) for c in HISTORY},
            "pictures": print_pictures.rule(conn), "pictures_erases": {c: erased(c) for c in print_pictures.RULES}}


def choose(data_dir: Path, history: str | None, pictures: str | None) -> dict:
    """Enregistre les choix donnés et les applique tout de suite. Si des impressions partent, une copie de sécurité est écrite
    d'abord : elle contient aussi l'ancien choix, et la restaurer ne relance donc pas l'effacement."""
    from ..routers.backup import keep_safety_copy  # import tardif : le routeur importe ce paquet

    with data_lock:
        conn = connect(data_dir)
        try:
            if history is not None and _old_count(conn, history):
                keep_safety_copy(conn, data_dir)
            conn.execute("BEGIN IMMEDIATE")
            for key, value in ((HISTORY_KEY, history), (print_pictures.RULE_KEY, pictures)):
                if value is not None:
                    conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)"
                                 " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
            erased = _erase_old(conn)
            conn.commit()
            print_pictures.clean(conn, data_dir)
            return {**storage(conn, data_dir), "erased": erased}
        finally:
            conn.close()


def apply(data_dir: Path) -> None:
    """Applique les choix enregistrés, au fil du temps."""
    with data_lock:
        conn = connect(data_dir)
        try:
            _erase_old(conn)
            conn.commit()
            print_pictures.clean(conn, data_dir)
        finally:
            conn.close()
