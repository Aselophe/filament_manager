"""Aides partagées par les routeurs."""
import sqlite3
from datetime import datetime

from ..errors import Conflict, NotFound
from ..locations import ORDERED
from ..spool_state import SpoolState, compute_state


def require_row(conn: sqlite3.Connection, table: str, row_id: int, what: str) -> sqlite3.Row:
    """Renvoie la ligne `table.id = row_id` ou lève NotFound. `table` est une constante du code."""
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        raise NotFound(f"{what} introuvable")
    return row


def counted(n: int, noun: str) -> str:
    """« 1 bobine », « 3 bobines »."""
    return f"{n} {noun}{'s' if n > 1 else ''}"


def refuse_if_used(conn: sqlite3.Connection, checks: list[tuple[str, str, str]], row_id: int) -> None:
    """Lève Conflict « Impossible : utilisé par N … » si une dépendance existe.

    `checks` : (table, colonne, nom au singulier), p. ex. ("spools", "filament_id", "bobine").
    Les noms de table/colonne sont des constantes du code, jamais des entrées utilisateur.
    """
    for table, column, label in checks:
        n = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} = ?", (row_id,)).fetchone()[0]
        if n:
            raise Conflict(f"Impossible : utilisé par {counted(n, label)}")


def spool_state(conn: sqlite3.Connection, spool: sqlite3.Row) -> SpoolState:
    """État calculé d'une bobine (restant, statut…) à partir de ses relevés, dans l'ordre (at, id)."""
    evs = [(e["at"], e["remaining_g"], bool(e["unsure"])) for e in conn.execute(
        "SELECT e.at, e.remaining_g, u.event_id IS NOT NULL AS unsure FROM remaining_events e"
        " LEFT JOIN unsure_empty u ON u.event_id = e.id WHERE e.spool_id = ? ORDER BY e.at, e.id", (spool["id"],))]
    st = compute_state(spool["initial_net_g"], evs, spool["exit_at"])
    if st.status == "neuve" and spool["location"] == ORDERED:
        st.status = "commandee"  # commandée, pas encore arrivée : hors du stock
    return st


# ---------- Dates ----------
# Les instants (`at`, `exit_at`) sont stockés au format complet YYYY-MM-DDTHH:MM:SS ;
# les dates d'achat / de commande au format YYYY-MM-DD.

_AT_FORMATS = (("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%dT%H:%M", 16), ("%Y-%m-%d", 10))


def now_at() -> str:
    """Maintenant, heure locale, à la seconde."""
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def normalize_at(value: str) -> str:
    """Accepte YYYY-MM-DDTHH:MM:SS, YYYY-MM-DDTHH:MM ou YYYY-MM-DD (→ 12:00:00)."""
    v = value.strip()
    for fmt, length in _AT_FORMATS:
        if len(v) != length:
            continue
        try:
            dt = datetime.strptime(v, fmt)
        except ValueError:
            break
        if fmt == "%Y-%m-%d":
            dt = dt.replace(hour=12)
        return dt.strftime("%Y-%m-%dT%H:%M:%S")
    raise ValueError("date attendue au format AAAA-MM-JJ ou AAAA-MM-JJTHH:MM[:SS]")


def normalize_date(value: str) -> str:
    v = value.strip()
    try:
        if len(v) != 10:
            raise ValueError
        return datetime.strptime(v, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError("date attendue au format AAAA-MM-JJ") from None
