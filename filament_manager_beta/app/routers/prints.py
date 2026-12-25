"""Impressions : à valider, en cours, historique (voir services/prints et services/print_log)."""
from typing import Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..db import DB
from ..errors import Conflict, NotFound
from ..services import camera_live, camera_webrtc, print_checks, print_correct, print_estimate, print_log, print_notes, print_pictures, print_results, print_retention, print_trace, prints
from ._common import require_row

router = APIRouter(prefix="/prints", tags=["impressions"])


class LineBody(BaseModel):
    spool_id: int
    grams: int = Field(ge=0, le=100_000)


class ResultBody(BaseModel):
    result: print_results.Result


class OfferBody(BaseModel):
    offer: str = Field(max_length=100_000)


class ApplyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")  # page restée ouverte pendant une mise à jour : une erreur, pas un choix perdu
    lines: list[LineBody] = Field(max_length=100)
    result: print_results.Result | None = None  # absent : ne change pas ce qui est noté

    def pairs(self) -> list[tuple[int, int]]:
        return [(l.spool_id, l.grams) for l in self.lines]


class NoteBody(ApplyBody):
    name: str | None = Field(default=None, max_length=200)
    printer_id: int | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


class SpoolBody(BaseModel):
    spool_id: int
    also: list[int] = Field(default=[], max_length=2)  # bobines dont le restant noté à la main depuis est corrigé aussi


class KBody(BaseModel):
    k: float = Field(gt=0, le=2)


class SpoolKBody(KBody):
    spool_id: int


class LineGrams(BaseModel):
    id: int
    grams: int = Field(ge=0, le=100_000)


class GramsBody(BaseModel):
    lines: list[LineGrams] = Field(max_length=100)


class PrintNotes(BaseModel):
    note: str | None = Field(default=None, max_length=print_notes.MAX_TEXT)
    score: int | None = Field(default=None, ge=1, le=10)


class StorageBody(BaseModel):
    history: Literal[tuple(print_retention.HISTORY)] | None = None  # absent : inchangé
    pictures: Literal[tuple(print_pictures.RULES)] | None = None
    confirmed: int = 0  # ce que la personne a accepté d'effacer


class EstimateBody(BaseModel):
    grams: int = Field(ge=1, le=100_000)  # le chiffre affiché


class DoubtBody(BaseModel):
    key: str = Field(max_length=500)


# l'adresse de l'image change avec elle
KEEP = {"Cache-Control": "private, max-age=604800"}
NO_PICTURE = "Pas d'image"


def _add_pictures(request: Request, found: list[dict]) -> None:
    for p in found:
        p["picture"] = print_pictures.print_url(request.app.state.data_dir, p)
        p["photo"] = print_pictures.photo_url(request.app.state.data_dir, p)


@router.get("")
def home_prints(request: Request, conn: DB):
    out = print_log.home(conn)
    _add_pictures(request, out["pending"] + out["recent"])
    return out


@router.get("/live")
def live_prints(request: Request, conn: DB):
    return prints.live(conn, request.app.state.data_dir)


@router.get("/live/{printer_id}/picture")
def live_picture(printer_id: int, request: Request, conn: DB):
    path = prints.live_picture(conn, request.app.state.data_dir, printer_id)
    if path is None:
        raise NotFound(NO_PICTURE)
    return FileResponse(path, media_type="image/png", headers=KEEP)


@router.get("/live/{printer_id}/camera")
def live_camera(printer_id: int, request: Request, conn: DB):
    entity = prints.camera_entity(conn, request.app.state.data_dir, printer_id)
    still = entity and print_pictures.camera_still(entity)
    if not still:
        raise NotFound(NO_PICTURE)
    return Response(still, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/live/{printer_id}/camera/stream")
def start_stream(printer_id: int, request: Request, conn: DB):
    """Direct de la caméra ; 404 si elle ne donne que des images."""
    entity = prints.camera_entity(conn, request.app.state.data_dir, printer_id)
    if not entity or not camera_live.start(entity):
        raise NotFound(NO_PICTURE)
    return {"url": f"api/prints/live/{printer_id}/camera/stream/master_playlist.m3u8"}


@router.get("/live/{printer_id}/camera/stream/{path:path}")
def stream_file(printer_id: int, path: str, request: Request, conn: DB):
    entity = prints.camera_entity(conn, request.app.state.data_dir, printer_id)
    query = "&".join(f"{k}={v}" for k, v in request.query_params.items() if k in ("_HLS_msn", "_HLS_part") and v.isdecimal())
    found = camera_live.file(entity, path, query) if entity else None
    if found is None:
        raise NotFound(NO_PICTURE)
    return Response(found[0], media_type=found[1], headers={"Cache-Control": "no-store"})


@router.get("/live/{printer_id}/camera/webrtc")
def webrtc_configuration(printer_id: int, request: Request, conn: DB):
    """Réglages du direct WebRTC ; 404 si la caméra n'en donne pas."""
    entity = prints.camera_entity(conn, request.app.state.data_dir, printer_id)
    found = entity and camera_webrtc.configuration(entity)
    if found is None:
        raise NotFound(NO_PICTURE)
    return {"configuration": found}


@router.post("/live/{printer_id}/camera/webrtc")
def start_webrtc(printer_id: int, body: OfferBody, request: Request, conn: DB):
    entity = prints.camera_entity(conn, request.app.state.data_dir, printer_id)
    found = entity and camera_webrtc.start(entity, body.offer)
    if not found:
        raise NotFound(NO_PICTURE)
    return found


@router.get("/live/{printer_id}/camera/webrtc/{session}")
def webrtc_candidates(printer_id: int, session: str, request: Request, conn: DB):
    """Adresses de Home Assistant ; la page le demande aussi pour garder le direct ouvert."""
    entity = prints.camera_entity(conn, request.app.state.data_dir, printer_id)
    found = camera_webrtc.candidates(entity, session) if entity else None
    if found is None:
        raise NotFound(NO_PICTURE)
    return {"candidates": found}


@router.delete("/live/{printer_id}/camera/webrtc/{session}", status_code=204)
def stop_webrtc(printer_id: int, session: str):
    camera_webrtc.close(session)


@router.get("/storage")
def storage(request: Request, conn: DB):
    """Durées de conservation, place prise, et ce que chaque choix effacerait."""
    return print_retention.storage(conn, request.app.state.data_dir)


@router.put("/storage")
def choose_storage(body: StorageBody, request: Request):
    """Enregistre les choix et efface tout de suite ce qu'ils ne gardent pas."""
    return print_retention.choose(request.app.state.data_dir, body.history, body.pictures, body.confirmed)


@router.delete("/storage/pictures")
def clear_pictures(request: Request, conn: DB, confirmed: int = 0):
    """Vide les images, sauf celles des impressions à valider."""
    return print_retention.clear_pictures(conn, request.app.state.data_dir, confirmed)


@router.get("/{print_id}/picture")
def print_picture(print_id: int, request: Request, conn: DB):
    path = print_pictures.print_file(request.app.state.data_dir, require_row(conn, "prints", print_id, print_log.WHAT))
    if not path.is_file():
        raise NotFound(NO_PICTURE)
    return FileResponse(path, media_type="image/png", headers=KEEP)


@router.get("/{print_id}/photo")
def print_photo(print_id: int, request: Request, conn: DB):
    """Photo de la caméra à la fin de l'impression."""
    path = print_pictures.photo_file(request.app.state.data_dir, require_row(conn, "prints", print_id, print_log.WHAT))
    if not path.is_file():
        raise NotFound(NO_PICTURE)
    return FileResponse(path, media_type="image/jpeg", headers=KEEP)


@router.get("/matches")
def matching_spools(request: Request, conn: DB, location: str = Query(max_length=30)):
    """Bobines du stock qui ressemblent à ce que l'imprimante voit à cet emplacement, la plus probable d'abord."""
    return prints.matching_spools(conn, request.app.state.data_dir, location)


@router.get("/history")
def print_history(request: Request, conn: DB, before: int | None = None, limit: int = Query(default=30, ge=1, le=100),
                  material_id: int | None = None, color: str = "", filament_id: int | None = None,
                  result: print_results.Shown | None = None, period: Literal["jour", "semaine", "mois", "annee"] | None = None):
    out = print_log.history(conn, before, limit, material_id, color, filament_id, result, period)
    _add_pictures(request, out["prints"])
    return out


@router.get("/by-spool/{spool_id}")
def spool_prints(spool_id: int, request: Request, conn: DB):
    """Impressions d'une bobine : chiffres de chaque résultat, et leur liste."""
    require_row(conn, "spools", spool_id, "Bobine")
    out, notes = print_results.for_spool(conn, spool_id), print_notes.all_notes(conn)
    for p in out["prints"]:
        p.update(notes.get(p["id"], print_notes.NONE))
    _add_pictures(request, out["prints"])
    return out


@router.get("/estimate/{spool_id}")
def ams_estimate(spool_id: int, request: Request, conn: DB):
    """Reste de cette bobine d'après l'AMS ; null s'il n'en dit rien de sûr."""
    return print_estimate.estimate(conn, request.app.state.data_dir, spool_id)


@router.post("/estimate/{spool_id}")
def take_estimate(spool_id: int, body: EstimateBody, request: Request, conn: DB):
    """« Corriger » : le restant devient celui que l'AMS estime."""
    conn.execute("BEGIN IMMEDIATE")
    return print_estimate.correct(conn, request.app.state.data_dir, spool_id, body.grams)


@router.get("/weight")
def weight(conn: DB, spool_id: int, mm: float = Query(ge=0, le=1e8, allow_inf_nan=False)):
    """Grammes d'une longueur de ce filament (fichier d'impression qui ne donne que la longueur)."""
    require_row(conn, "spools", spool_id, "Bobine")
    return {"grams": round(print_log.length_grams(conn, spool_id, mm))}


@router.post("")
def note_print(body: NoteBody, conn: DB):
    conn.execute("BEGIN IMMEDIATE")
    return {"id": print_log.note(conn, body.name, body.printer_id, body.pairs(), body.result or "reussie")}


@router.post("/k")
def note_k(body: SpoolKBody, conn: DB):
    """Valeur K de cette bobine, notée pendant l'impression : elle va dans les réglages du filament, copiés à la fin."""
    conn.execute("BEGIN IMMEDIATE")
    spool = require_row(conn, "spools", body.spool_id, "Bobine")
    if not print_trace.note_k(conn, spool["filament_id"], body.k):
        raise Conflict("Choisissez d'abord la buse montée, dans Buses")
    return {"ok": True}


@router.post("/doubts/ok")
def accept_doubt(body: DoubtBody, conn: DB):
    """« C'est normal » : ne plus le signaler tant que rien ne change à cette place."""
    print_checks.accept(conn, body.key)
    return {"ok": True}


# BEGIN IMMEDIATE : de deux demandes en même temps, la seconde trouve l'impression déjà traitée

@router.post("/{print_id}/apply")
def apply_print(print_id: int, body: ApplyBody, conn: DB):
    """Retire les grammes validés (tout ou rien)."""
    conn.execute("BEGIN IMMEDIATE")
    print_log.remove(conn, print_id, body.pairs())
    if body.result is not None:
        print_results.mark(conn, print_id, body.result)
    return {"ok": True}


@router.post("/{print_id}/result")
def set_result(print_id: int, body: ResultBody, conn: DB):
    """Note le résultat ; le stock ne change pas."""
    conn.execute("BEGIN IMMEDIATE")
    print_results.mark(conn, print_id, body.result)
    print_results.seen(conn, print_id)
    return {"ok": True}


@router.put("/{print_id}/note")
def save_notes(print_id: int, body: PrintNotes, conn: DB):
    """Texte et évaluation de cette impression ; ne répond pas à la question de fin."""
    conn.execute("BEGIN IMMEDIATE")
    print_notes.save(conn, print_id, body.note, body.score)
    return {"ok": True}


@router.post("/{print_id}/seen")
def set_seen(print_id: int, conn: DB):
    """Message de fin rangé, sans rien changer d'autre."""
    print_results.seen(conn, print_id)
    return {"ok": True}


@router.post("/{print_id}/grams")
def change_grams(print_id: int, body: GramsBody, conn: DB):
    """Les grammes retirés n'étaient pas les bons ; `kept` : bobines dont le restant, noté depuis, n'a pas bougé."""
    conn.execute("BEGIN IMMEDIATE")
    return {"kept": print_correct.change_grams(conn, print_id, {l.id: l.grams for l in body.lines})}


@router.get("/{print_id}/lines/{line_id}/spool")
def preview_spool(print_id: int, line_id: int, spool_id: int, conn: DB, also: list[int] = Query(default=[], max_length=2)):
    """Ce que donnerait ce changement de bobine : le même calcul, annulé."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        return print_correct.change_spool(conn, print_id, line_id, spool_id, set(also))
    finally:
        conn.rollback()


@router.post("/{print_id}/lines/{line_id}/spool")
def change_spool(print_id: int, line_id: int, body: SpoolBody, conn: DB):
    """Une autre bobine a servi que celle notée : ses grammes changent de bobine."""
    conn.execute("BEGIN IMMEDIATE")
    return print_correct.change_spool(conn, print_id, line_id, body.spool_id, set(body.also))


@router.post("/{print_id}/lines/{line_id}/k")
def note_line_k(print_id: int, line_id: int, body: KBody, conn: DB):
    conn.execute("BEGIN IMMEDIATE")
    line = require_row(conn, "print_lines", line_id, "Bobine de l'impression")
    if line["print_id"] != print_id:
        raise NotFound("Bobine de l'impression introuvable")
    print_trace.note_line_k(conn, line, body.k)
    return {"ok": True}


@router.post("/{print_id}/undo")
def undo_print(print_id: int, conn: DB):
    conn.execute("BEGIN IMMEDIATE")
    return {"kept": print_correct.undo(conn, print_id)}


@router.delete("/{print_id}")
def forget_print(print_id: int, conn: DB):
    """Efface une impression notée à la main ; ses grammes reviennent."""
    conn.execute("BEGIN IMMEDIATE")
    print_correct.forget(conn, print_id)
    return {"ok": True}


@router.post("/{print_id}/ignore")
def ignore_print(print_id: int, conn: DB):
    conn.execute("BEGIN IMMEDIATE")
    print_log.ignore(conn, print_id)
    return {"ok": True}
