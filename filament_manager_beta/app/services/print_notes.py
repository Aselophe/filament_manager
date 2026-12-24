"""Notes de la personne sur une impression : un texte et une évaluation de 1 à 10, facultatifs (table print_notes). À part de
l'avis sur un filament."""
from ..routers._common import require_row
from .print_results import WHAT

MAX_TEXT = 2000
NONE = {"note": None, "score": None}


def all_notes(conn) -> dict[int, dict]:
    """{ impression : { note, score } } de celles qui en ont."""
    return {r["print_id"]: {"note": r["note"], "score": r["score"]} for r in conn.execute("SELECT * FROM print_notes")}


def save(conn, print_id: int, note: str | None, score: int | None) -> None:
    """Remplace les notes ; texte vide et pas d'évaluation : plus de notes."""
    require_row(conn, "prints", print_id, WHAT)
    note = (note or "").strip() or None
    conn.execute("DELETE FROM print_notes WHERE print_id = ?", (print_id,))
    if note or score:
        conn.execute("INSERT INTO print_notes(print_id, note, score) VALUES (?, ?, ?)", (print_id, note, score))
