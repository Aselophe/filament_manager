"""Puces des bobines Bambu Lab : à quelle bobine appartient chaque puce lue par l'AMS (table spool_chips).

Une puce est désignée par son `tray_uuid`, commun à toute la bobine, et non par son `tag_uid` : une bobine porte deux puces,
une de chaque côté, et l'AMS lit l'une ou l'autre selon la place."""


def owner(conn, chip: str | None) -> int | None:
    """Bobine de cette puce, même terminée ou sortie du stock ; None si la puce n'a jamais été retenue."""
    row = conn.execute("SELECT spool_id FROM spool_chips WHERE chip = ?", (chip,)).fetchone()
    return row and row[0]


def has_chip(conn, spool_id: int) -> bool:
    return conn.execute("SELECT 1 FROM spool_chips WHERE spool_id = ?", (spool_id,)).fetchone() is not None


def link(conn, chip: str, spool_id: int) -> None:
    """Cette puce, et elle seule, est celle de cette bobine ; une autre retenue avant était une erreur."""
    conn.execute("DELETE FROM spool_chips WHERE spool_id = ?", (spool_id,))
    conn.execute("INSERT INTO spool_chips(chip, spool_id) VALUES (?, ?)"
                 " ON CONFLICT(chip) DO UPDATE SET spool_id = excluded.spool_id", (chip, spool_id))
