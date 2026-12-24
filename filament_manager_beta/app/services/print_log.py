"""Impressions enregistrées : proposer les grammes de chaque bobine, les retirer, annuler, ignorer ; historique et coût."""
import math
import sqlite3
from datetime import date, datetime, timedelta

from ..errors import Conflict, Invalid
from ..routers._common import now_at, require_row, spool_state
from ..routers.catalog import filament_label
from ..routers.lines import get_filament_spec
from ..routers.spools import add_event, last_event_at, require_spool, spool_out_by_id
from . import print_trace
from .ledger import in_period
from .print_checks import family
from .print_places import place_code, place_name, printer_places
from .print_results import _figures, WHAT, Result, known_costs, line_cost, mark, results

MAX_PENDING = 20  # propositions gardées : au-delà, les plus anciennes passent à « ignorée »
RECENT_H = 24
DONE_ALREADY = "Impression déjà traitée"
DENSITY = {"PLA": 1.24, "PET": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21, "PA": 1.12, "PC": 1.20, "PVA": 1.23, "HIPS": 1.04,
           "PP": 0.90}  # g/cm³, si la fiche fabricant ne la donne pas


def _round(grams: float) -> int:
    return int(grams + 0.5)


def _left(conn, spool_id: int) -> int:
    return spool_state(conn, require_spool(conn, spool_id)).remaining_g


def length_grams(conn, spool_id: int | None, mm: float) -> float:
    """Poids d'une longueur de filament, d'après la densité et le diamètre de la bobine (PLA de 1,75 mm si inconnue)."""
    density, diameter = DENSITY["PLA"], 1.75
    if spool_id is not None:
        f = conn.execute("SELECT f.id, f.diameter_mm, m.name AS material FROM spools s JOIN filaments f ON f.id = s.filament_id"
                         " JOIN materials m ON m.id = f.material_id WHERE s.id = ?", (spool_id,)).fetchone()
        density = get_filament_spec(f["id"], conn)["effective"].get("density_g_cm3") or DENSITY.get(family(f["material"]), density)
        diameter = f["diameter_mm"] or diameter
    return math.pi / 4 * diameter ** 2 * mm * density / 1000


def loaded_spools(conn, printer_id: int) -> dict[str, int]:
    """{ emplacement : bobine } de l'imprimante."""
    places = printer_places(conn, printer_id)
    return {r["location"]: r["id"] for r in conn.execute("SELECT id, location FROM spools") if r["location"] in places}


# ---------- Proposer ----------

def _lines(conn, printer_id: int, job: dict) -> tuple[list[dict], float]:
    """Lignes de la proposition et poids total ; les bobines sont celles en place maintenant, à la fin de l'impression."""
    names, loaded = printer_places(conn, printer_id), loaded_spools(conn, printer_id)
    if job["parts"]:
        lines = []
        for place, grams in job["parts"].items():
            code = place_code(conn, printer_id, place)
            lines.append({"code": code, "place": names.get(code) or place_name(place), "spool_id": loaded.get(code), "grams": grams})
    else:  # place inconnue : les bobines notées sur l'imprimante, ou une à choisir
        lines = [{"code": c, "place": names[c], "spool_id": loaded[c], "grams": None} for c in names if c in loaded] \
            or [{"code": None, "place": None, "spool_id": None, "grams": None}]
    total = job["total"] or sum(l["grams"] or 0 for l in lines)
    if not total and job["length"]:
        total = length_grams(conn, lines[0]["spool_id"], job["length"])
    if len(lines) == 1 and lines[0]["grams"] is None:
        lines[0]["grams"] = total or None
    # une place qui n'a servi qu'à purger moins d'un demi-gramme ne compte pas
    return [{**l, "grams": l["grams"] and _round(l["grams"])} for l in lines if l["grams"] is None or _round(l["grams"])], total


def start_places(conn, printer_id: int) -> dict[str, list[int]]:
    """{ emplacement : [bobine, restant] } au début de l'impression."""
    return {code: [spool_id, _left(conn, spool_id)] for code, spool_id in loaded_spools(conn, printer_id).items()}


def _reason(conn, printer_id: int, job: dict, lines: list[dict], total: int, start: dict | None, doubtful: set[str], auto: bool) -> str | None:
    """Ce qui est incertain ; None si tout est sûr. `start` : voir start_places, None si le début n'a pas été vu ;
    `doubtful` : emplacements où l'imprimante a vu autre chose que Filothèque."""
    if job["missed"]:
        return "fin_non_vue"
    if start is None:
        return "non_suivie"
    if any(l["code"] and (start.get(l["code"]) or [None])[0] != l["spool_id"] for l in lines):
        return "changee"
    if doubtful & {l["code"] for l in lines}:
        return "ecart"
    if not auto:  # la suite se voit déjà dans la proposition
        return None
    if not job["completed"]:
        return "arretee"
    if any(l["grams"] is None for l in lines):
        return "poids"
    if any(l["spool_id"] is None for l in lines):
        return "bobine"
    if not job["parts"] and len(printer_places(conn, printer_id)) > 1:
        return "place"
    if total - sum(l["grams"] for l in lines) > len(lines):
        return "partage"
    left = {l["code"]: _left(conn, l["spool_id"]) for l in lines}
    if any(start[code][1] != g for code, g in left.items()):
        return "pesee"
    if any(l["grams"] >= left[l["code"]] for l in lines):
        return "vide"
    return None


def record(conn, printer: sqlite3.Row, job: dict, start: dict[str, list[int]] | None, doubtful: set[str], auto: bool,
           ran_out: tuple[int, ...] = (), held: dict | None = None, on_time: bool = False) -> int | None:
    """Enregistre une impression finie (voir print_job), et la retire du stock si `auto` et que tout est sûr.
    `ran_out` : bobines que l'AMS a vues se vider pendant cette impression ; `held` : voir print_trace.sample ;
    `on_time` : sa fin vient d'avoir lieu."""
    lines, total = _lines(conn, printer["id"], job)
    if not lines:
        return None
    reason = _reason(conn, printer["id"], job, lines, _round(total), start, doubtful, auto)
    print_id = conn.execute(
        "INSERT INTO prints(name, printer_id, printer, started_at, ended_at, completed, total_g, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (job["name"], printer["id"], printer["name"], job["start"], now_at(), int(job["completed"]), _round(total) or None, reason)).lastrowid
    used = print_trace.conditions(held or {}, job["start"] if on_time and not job["missed"] else None)
    print_trace.save_conditions(conn, print_id, used)
    given = {place_code(conn, printer["id"], place): print_trace.given_k(held or {}, place) for place in job["parts"]}
    for l in lines:
        line_id = add_line(conn, print_id, l["spool_id"], l["grams"], l["place"], k=given.get(l["code"]))
        if l["spool_id"] in ran_out:
            conn.execute("INSERT INTO ran_out_lines(line_id, spool_id) VALUES (?, ?)", (line_id, l["spool_id"]))
    if auto and reason is None:
        remove(conn, print_id, [(l["spool_id"], l["grams"]) for l in lines], auto=True)
    conn.execute("UPDATE prints SET status = 'ignoree' WHERE status = 'attente' AND id NOT IN"
                 " (SELECT id FROM prints WHERE status = 'attente' ORDER BY id DESC LIMIT ?)", (MAX_PENDING,))
    return print_id


def add_line(conn, print_id: int, spool_id: int | None, grams: int | None, place: str | None = None,
             added: bool = False, k: float | None = None) -> int:
    """`added` : bobine ajoutée en validant, absente de la proposition ; annuler l'oublie. `k` : donnée par l'imprimante."""
    spool = spool_out_by_id(conn, spool_id) if spool_id is not None else None
    line_id = conn.execute("INSERT INTO print_lines(print_id, place, spool_id, grams, left_g, label, color_hex, added)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (print_id, place, spool_id, grams, spool and spool["remaining_g"], spool and spool["label"],
                         spool and spool["color_hex"], int(added))).lastrowid
    print_trace.save_settings(conn, line_id, spool_id, k)
    return line_id


# ---------- Retirer, annuler, ignorer ----------

def _require(conn, print_id: int, *statuses: str) -> sqlite3.Row:
    p = require_row(conn, "prints", print_id, WHAT)
    if p["status"] not in statuses:
        raise Conflict(DONE_ALREADY)
    return p


def remove(conn, print_id: int, lines: list[tuple[int, int]], auto: bool = False) -> None:
    """Retire du stock les grammes de chaque bobine : [(bobine, grammes)]. Tout ou rien (transaction de l'appelant)."""
    quick = _quick(_require(conn, print_id, "attente"))
    if not any(grams for _, grams in lines):
        raise Invalid("Indiquez au moins un poids à retirer")
    free = {}  # lignes proposées, chacune utilisée une fois ; bobine choisie à la main : celle qui n'en avait pas
    for l in conn.execute("SELECT id, spool_id FROM print_lines WHERE print_id = ? ORDER BY id", (print_id,)):
        free.setdefault(l["spool_id"], []).append(l["id"])
    for spool_id, grams in lines:
        spool = require_spool(conn, spool_id)
        out = spool_out_by_id(conn, spool_id)
        removed, event_id = min(out["remaining_g"], grams), None
        after = out["remaining_g"] - removed
        ids = free.get(spool_id) or free.get(None) or []
        line_id = ids.pop(0) if ids else add_line(conn, print_id, spool_id, None, added=True)
        proposed = conn.execute("SELECT spool_id FROM print_lines WHERE id = ?", (line_id,)).fetchone()[0]
        if proposed != spool_id:
            print_trace.spool_replaced(conn, line_id, proposed, spool_id, again=True)
        finished = after == 0 and out["status"] != "terminee" and _ran_out(conn, line_id, spool_id)
        if removed or finished:
            # jamais avant le dernier relevé : daté plus tard, il cacherait ce retrait
            add_event(conn, spool, max(now_at(), last_event_at(conn, spool_id) or ""), after, finished)
            event_id = conn.execute("SELECT MAX(id) FROM remaining_events WHERE spool_id = ?", (spool_id,)).fetchone()[0]
            if not quick:
                _expect(conn, spool_id, -removed)
        conn.execute("UPDATE print_lines SET spool_id = ?, removed_g = ?, event_id = ?, after_g = ?, label = ?, color_hex = ? WHERE id = ?",
                     (spool_id, removed, event_id, after, out["label"], out["color_hex"], line_id))
        if after == 0:  # il en manquait peut-être : poids demandé, retenu si une bobine est changée ensuite (voir print_correct)
            conn.execute("UPDATE print_lines SET grams = ? WHERE id = ?", (grams, line_id))
    conn.execute("UPDATE prints SET status = 'retiree', auto = ? WHERE id = ?", (int(auto), print_id))


def _ran_out(conn, line_id: int, spool_id: int | None) -> bool:
    """L'AMS a vu cette bobine se vider ; faux si une autre a été choisie à sa place."""
    return conn.execute("SELECT 1 FROM ran_out_lines WHERE line_id = ? AND spool_id = ?", (line_id, spool_id)).fetchone() is not None


def _quick(p: sqlite3.Row) -> bool:
    """« −50 g » : rien ne dit quelle impression c'est. Une impression à valider sur la même bobine est peut-être la même :
    elle doit continuer à signaler que le restant a changé, sinon ses grammes partiraient deux fois."""
    return bool(p["manual"]) and p["name"] is None and p["printer"] is None


def _expect(conn, spool_id: int, change: int) -> None:
    """Les impressions en attente sur cette bobine s'attendent à ce changement de restant."""
    conn.execute("UPDATE print_lines SET left_g = left_g + ? WHERE spool_id = ?", (change, spool_id))


def _blocked(conn, print_id: int) -> str | None:
    """Ce qui empêche de remettre les grammes, ou None."""
    ours = {r[0] for r in conn.execute("SELECT event_id FROM print_lines WHERE print_id = ?", (print_id,))}
    for l in conn.execute("SELECT * FROM print_lines WHERE print_id = ? AND (removed_g > 0 OR event_id IS NOT NULL)", (print_id,)).fetchall():
        if l["spool_id"] is None:
            return f"« {l['label']} » a été supprimée"
        if require_spool(conn, l["spool_id"])["exit_at"]:
            return f"« {l['label']} » n'est plus en stock"
        last = conn.execute("SELECT id FROM remaining_events WHERE spool_id = ? ORDER BY at DESC, id DESC LIMIT 1",
                            (l["spool_id"],)).fetchone()
        own = conn.execute("SELECT remaining_g FROM remaining_events WHERE id = ?", (l["event_id"],)).fetchone()
        if own is None or own["remaining_g"] != l["after_g"] or last["id"] not in ours:
            return f"le restant de « {l['label']} » a changé depuis"
    return None


def undo(conn, print_id: int) -> None:
    """Remet les grammes retirés, ou reprend une impression ignorée : elle est de nouveau à valider."""
    p = _require(conn, print_id, "retiree", "ignoree")
    if p["status"] == "retiree":
        blocked = _blocked(conn, print_id)
        if blocked:
            raise Conflict(f"Impossible d'annuler : {blocked}")
        for l in conn.execute("SELECT * FROM print_lines WHERE print_id = ? AND event_id IS NOT NULL ORDER BY id DESC", (print_id,)).fetchall():
            conn.execute("DELETE FROM remaining_events WHERE id = ?", (l["event_id"],))
            if not _quick(p):
                _expect(conn, l["spool_id"], l["removed_g"])
        conn.execute("DELETE FROM print_lines WHERE print_id = ? AND added = 1", (print_id,))
        conn.execute("UPDATE print_lines SET grams = COALESCE(grams, removed_g), removed_g = NULL WHERE print_id = ?", (print_id,))
    conn.execute("UPDATE prints SET status = 'attente', auto = 0 WHERE id = ?", (print_id,))


def forget(conn, print_id: int) -> None:
    """Efface une impression notée à la main par erreur et remet ses grammes, comme si elle n'avait jamais été notée."""
    if not require_row(conn, "prints", print_id, WHAT)["manual"]:
        raise Conflict("Seule une impression notée à la main peut être effacée")
    _require(conn, print_id, "retiree")
    undo(conn, print_id)
    conn.execute("DELETE FROM prints WHERE id = ?", (print_id,))


def ignore(conn, print_id: int) -> None:
    _require(conn, print_id, "attente")
    conn.execute("UPDATE prints SET status = 'ignoree' WHERE id = ?", (print_id,))


def note(conn, name: str | None, printer_id: int | None, lines: list[tuple[int, int]], result: Result = "reussie") -> int:
    """Impression notée à la main ou lue dans son fichier : retirée tout de suite."""
    printer = require_row(conn, "printers", printer_id, "Imprimante")["name"] if printer_id else None
    print_id = conn.execute("INSERT INTO prints(name, printer_id, printer, ended_at, completed, total_g, manual) VALUES (?, ?, ?, ?, 1, ?, 1)",
                            (name, printer_id, printer, now_at(), sum(g for _, g in lines) or None)).lastrowid
    lines = [(s, g) for s, g in lines if g]
    for spool_id, grams in lines:
        require_spool(conn, spool_id)
        add_line(conn, print_id, spool_id, grams)
    remove(conn, print_id, lines)
    mark(conn, print_id, result)
    return print_id


# ---------- Lire ----------

def _line_out(conn, line: sqlite3.Row, pending: bool, costs: dict[int, int]) -> dict:
    """La ligne et sa bobine. À valider : bobine à choisir si la place était vide ou si elle n'est plus en stock."""
    out = {k: line[k] for k in ("id", "place", "grams", "removed_g", "spool_id", "label", "color_hex")} | {
        "changed": False, "translucent": False, "ran_out": _ran_out(conn, line["id"], line["spool_id"]),
        "settings": print_trace.line_settings(conn, line["id"])}
    spool = spool_out_by_id(conn, line["spool_id"]) if line["spool_id"] is not None else None
    if pending and (spool is None or spool["exit_at"]):
        return {**out, "spool_id": None}
    if spool:
        out.update({k: spool[k] for k in ("label", "color_hex", "translucent", "remaining_g")},
                   changed=pending and line["left_g"] not in (None, spool["remaining_g"]))
    if line["removed_g"] and line["spool_id"] in costs:
        out["cost_cents"] = line_cost(line["removed_g"], line["spool_id"], costs)
    return out


def print_out(conn, p: sqlite3.Row, costs: dict[int, int], marks: dict[int, str]) -> dict:
    pending = p["status"] == "attente"
    lines = [_line_out(conn, l, pending, costs) for l in
             conn.execute("SELECT * FROM print_lines WHERE print_id = ? ORDER BY id", (p["id"],)).fetchall()]
    used = [l for l in lines if l["removed_g"]]
    used_settings = print_trace.print_conditions(conn, p["id"])
    return {**dict(p), **print_trace.times(p, used_settings), **{k: bool(p[k]) for k in ("completed", "auto", "manual")}, "result": marks.get(p["id"], "reussie"), "lines": lines,
            "conditions": print_trace.shown(used_settings),
            "removed_g": sum(l["removed_g"] for l in used),
            "cost_cents": sum(l["cost_cents"] for l in used) if used and all("cost_cents" in l for l in used) else None,
            "can_undo": p["status"] == "ignoree" or p["status"] == "retiree" and _blocked(conn, p["id"]) is None}


def home(conn) -> dict:
    """À valider, et retirées toutes seules depuis moins d'un jour ; de la plus récente à la plus ancienne."""
    costs = known_costs(conn)
    since = (datetime.now() - timedelta(hours=RECENT_H)).strftime("%Y-%m-%dT%H:%M:%S")
    rows = conn.execute("SELECT * FROM prints WHERE status = 'attente' OR (status = 'retiree' AND auto = 1 AND ended_at > ?)"
                        " ORDER BY id DESC", (since,)).fetchall()
    marks = results(conn)
    out = [print_out(conn, p, costs, marks) for p in rows]
    return {"pending": [p for p in out if p["status"] == "attente"], "recent": [p for p in out if p["status"] == "retiree"],
            "several": _several(conn),
            "watching": conn.execute("SELECT COUNT(*) FROM printers WHERE ha IS NOT NULL").fetchone()[0] > 0}


def _several(conn) -> bool:
    """Plusieurs imprimantes : le nom de la sienne est utile à côté de chaque impression."""
    return conn.execute("SELECT COUNT(*) FROM printers").fetchone()[0] > 1


# bobine d'une impression ignorée : proposée ; d'une impression retirée : celles qui ont vraiment servi
USED_LINE = "(p.status = 'ignoree' OR l.removed_g IS NOT NULL)"


def _references(conn) -> list[dict]:
    """Références qui ont servi aux impressions de l'historique."""
    return [{**{k: r[k] for k in ("filament_id", "brand_id", "material_id", "material", "color_name", "color_hex")},
             "translucent": bool(r["translucent"]),
             "label": filament_label(r["brand"], r["model"], r["material"], r["color_name"], r["translucent"])}
            for r in conn.execute(
                "SELECT f.id AS filament_id, f.brand_id, f.material_id, m.name AS material, f.color_name, f.color_hex, f.model, f.translucent, b.name AS brand"
                " FROM filaments f JOIN brands b ON b.id = f.brand_id JOIN materials m ON m.id = f.material_id"
                " WHERE f.id IN (SELECT s.filament_id FROM print_lines l JOIN prints p ON p.id = l.print_id JOIN spools s ON s.id = l.spool_id"
                f" WHERE p.status <> 'attente' AND {USED_LINE}) ORDER BY f.id")]


def period_start(period: str | None, today: date | None = None) -> str | None:
    """Premier jour de la période en cours (la semaine commence le lundi) ; None : tout l'historique."""
    today = today or date.today()
    first = {"jour": today, "semaine": today - timedelta(days=today.weekday()), "mois": today.replace(day=1),
             "annee": today.replace(month=1, day=1)}.get(period)
    return first and first.isoformat()


def _matching(conn, references: list[dict], start: str | None, material_id: int | None, color: str, filament_id: int | None) -> list[sqlite3.Row]:
    """Lignes de l'historique qui correspondent aux choix, sauf le résultat : une même bobine doit correspondre à la matière,
    à la couleur et à la référence ; seuls ses grammes comptent."""
    fold = lambda name: name.strip().casefold()
    by_spool = material_id is not None or filament_id is not None or bool(fold(color))
    wanted = {r["filament_id"] for r in references if material_id in (None, r["material_id"]) and filament_id in (None, r["filament_id"])
              and fold(color) in ("", fold(r["color_name"]))}
    return [r for r in conn.execute(
        "SELECT p.id, p.status, p.ended_at, l.removed_g, l.spool_id, s.filament_id FROM prints p JOIN print_lines l ON l.print_id = p.id"
        f" LEFT JOIN spools s ON s.id = l.spool_id WHERE p.status <> 'attente' AND {USED_LINE}")
        if in_period(r["ended_at"], start, None) and (not by_spool or r["filament_id"] in wanted)]


def history(conn, before: int | None, limit: int, material_id: int | None = None, color: str = "", filament_id: int | None = None,
            result: str | None = None, period: str | None = None) -> dict:
    """Page de l'historique (sans celles à valider), filtrée ou non, et totaux par mois, jamais filtrés : impressions, dont
    ratées, grammes retirés, coût du filament. `found` : nombre d'impressions trouvées, ignorées comprises. `figures` : chiffres
    de chaque résultat pour les autres choix, quel que soit le résultat choisi : sa part reste celle de l'ensemble."""
    costs, marks, references = known_costs(conn), results(conn), _references(conn)
    lines = _matching(conn, references, period_start(period), material_id, color, filament_id)
    removed = [l for l in lines if l["status"] == "retiree"]
    found = {l["id"] for l in (lines if result is None else removed) if result in (None, marks.get(l["id"], "reussie"))}
    rows = [r for r in conn.execute("SELECT * FROM prints WHERE status <> 'attente' AND (? IS NULL OR id < ?) ORDER BY id DESC",
                                    (before, before)) if r["id"] in found][:limit + 1]
    months: dict[str, dict] = {}
    for r in conn.execute("SELECT p.id, p.ended_at, l.removed_g, l.spool_id FROM prints p JOIN print_lines l ON l.print_id = p.id"
                          " WHERE p.status = 'retiree' AND l.removed_g IS NOT NULL ORDER BY p.ended_at DESC"):
        m = months.setdefault(r["ended_at"][:7], {"prints": set(), "grams": 0, "cost_cents": 0, "unknown_cost": False})
        m["prints"].add(r["id"])
        m["grams"] += r["removed_g"]
        if r["spool_id"] in costs:
            m["cost_cents"] += line_cost(r["removed_g"], r["spool_id"], costs)
        elif r["removed_g"]:
            m["unknown_cost"] = True
    return {"prints": [print_out(conn, p, costs, marks) for p in rows[:limit]], "more": len(rows) > limit, "several": _several(conn),
            "references": references, "found": len(found), "figures": _figures(removed, marks, costs),
            "months": [{"month": k, **{**m, "prints": None}, "count": len(m["prints"]), "failed": sum(marks.get(i) == "ratee" for i in m["prints"])} for k, m in months.items()]}
