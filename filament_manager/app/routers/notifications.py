"""Annonce des alertes dans Home Assistant : appareils proposés, message d'essai (choix : /settings)."""
import logging
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..services import notify

router = APIRouter(prefix="/notifications", tags=["alertes de stock"])
log = logging.getLogger(__name__)


class TrialBody(BaseModel):
    target: str = Field(pattern=notify.TARGET_PATTERN)
    lang: Literal["fr", "en"] = "fr"


@router.get("/targets")
def targets():
    if not notify.available():
        return {"available": False, "targets": []}
    try:
        return {"available": True, "targets": notify.list_targets()}
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("Appareils à prévenir : Home Assistant ne répond pas (%s)", e)
        return {"available": False, "targets": []}


@router.post("/test")
def trial(body: TrialBody):
    if body.target != "off":
        notify.send_trial(body.target, body.lang)
    return {"ok": True}
