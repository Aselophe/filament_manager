"""État d'une bobine dérivé de ses relevés de restant. Pur, stdlib uniquement."""
from dataclasses import dataclass

from .costing import Outflow


@dataclass
class SpoolState:
    remaining_g: int
    status: str  # neuve | entamee | terminee | sortie (+ commandee : voir routers._common.spool_state)
    opened_at: str | None
    finished_at: str | None
    percent: int


def _percent(remaining: int, initial: int) -> int:
    if initial <= 0:
        return 0
    return (2 * remaining * 100 + initial) // (2 * initial)  # demi vers le haut


def compute_state(initial_g: int, events: list[tuple[str, int, bool]],
                  exit_at: str | None = None) -> SpoolState:
    """`events` : (instant, restant, à confirmer). Un restant à 0 g à confirmer ne termine pas la bobine : le poids de départ
    est souvent approximatif."""
    evs = sorted(events, key=lambda e: e[0])  # tri stable : égalité -> ordre d'entrée
    remaining = evs[-1][1] if evs else initial_g
    if exit_at:
        status = "sortie"
    elif remaining == 0 and not (evs and evs[-1][2]):
        status = "terminee"
    elif remaining < initial_g:
        status = "entamee"
    else:
        status = "neuve"
    opened_at = next((at for at, r, _ in evs if r < initial_g), None)
    finished_at = None
    if evs and evs[-1][1] == 0 and not evs[-1][2]:
        i = len(evs) - 1
        while i > 0 and evs[i - 1][1] == 0 and not evs[i - 1][2]:
            i -= 1
        finished_at = evs[i][0]
    return SpoolState(remaining, status, opened_at, finished_at, _percent(remaining, initial_g))


def spool_outflows(spool_id: int, initial_g: int, events: list[tuple[int, str, int]],
                   exit: tuple[str, str] | None) -> list[Outflow]:
    evs = sorted(events, key=lambda e: (e[1], e[0]))
    out: list[Outflow] = []
    prev = initial_g
    for event_id, at, rem in evs:
        out.append(Outflow(at, event_id, spool_id, prev - rem, "conso"))
        prev = rem
    if exit is not None:
        kind, exit_at = exit
        remaining = initial_g
        for _, at, rem in evs:
            if at <= exit_at:
                remaining = rem
        out.append(Outflow(exit_at, 10**9, spool_id, remaining, kind))
    return out


def _remaining_before(initial_g: int, evs: list[tuple[str, int]], t: str | None,
                      unbounded_end: bool) -> int:
    if t is None:
        return evs[-1][1] if (unbounded_end and evs) else initial_g
    remaining = initial_g
    for at, rem in evs:
        if at < t:
            remaining = rem
    return remaining


def consumed_between(initial_g: int, events: list[tuple[str, int]],
                     start: str | None, end: str | None) -> int:
    evs = sorted(events, key=lambda e: e[0])
    return (_remaining_before(initial_g, evs, start, False)
            - _remaining_before(initial_g, evs, end, True))
