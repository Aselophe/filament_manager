"""Caméra en direct par WebRTC, comme dans l'interface de Home Assistant.

La vidéo va droit de Home Assistant (go2rtc) au navigateur ; le module ne passe que les messages du départ. Home Assistant garde la
caméra ouverte tant que la connexion qui a porté la demande est ouverte : un fil la garde, jusqu'à ce que la page parte ou se taise.
"""
import logging
import threading
import time
from uuid import uuid4

from . import camera_live

log = logging.getLogger(__name__)

ANSWER_S = 15  # Home Assistant doit d'abord préparer la caméra
CONFIG_S = 5
SILENT_S = 30  # la page donne signe de vie toutes les cinq secondes
MOST = 10


class _Session:
    def __init__(self, entity: str, offer: str):
        self.entity, self.offer = entity, offer
        self.answer: str | None = None
        self.candidates: list[dict] = []
        self.ready, self.over = threading.Event(), threading.Event()
        self.seen = time.monotonic()

    def run(self):
        try:
            with camera_live.asking("camera/webrtc/offer", self.entity, offer=self.offer) as ws:
                while not self.over.is_set() and time.monotonic() - self.seen < SILENT_S:
                    try:
                        self._hear(camera_live.read(ws, 0.5))
                    except TimeoutError:
                        pass
        except camera_live.FAILED as e:
            log.info("Direct de la caméra arrêté (%s)", type(e).__name__)
        finally:
            self.over.set()
            self.ready.set()

    def _hear(self, message: dict):
        if message.get("success") is False:
            raise ValueError("offre refusée")
        event = message.get("event") or {}
        match event.get("type"):
            case "answer":
                self.answer = event["answer"]
                self.ready.set()
            case "candidate":
                self.candidates.append(event["candidate"])
            case "error":
                raise ValueError("offre refusée")


_sessions: dict[str, _Session] = {}
_lock = threading.Lock()


def configuration(entity: str) -> dict | None:
    """Réglages pour le navigateur (RTCPeerConnection) ; None si la caméra ne donne pas de WebRTC."""
    try:
        found = camera_live.ask("camera/webrtc/get_client_config", entity, CONFIG_S)["result"]["configuration"]
    except camera_live.FAILED:
        return None
    return found if isinstance(found, dict) else None


def start(entity: str, offer: str) -> dict | None:
    """Passe l'offre du navigateur ; { session, answer, candidates }, ou None si Home Assistant ne répond pas."""
    session, name = _Session(entity, offer), uuid4().hex
    with _lock:
        for old in [n for n, s in _sessions.items() if s.over.is_set()]:
            del _sessions[old]
        if len(_sessions) >= MOST:
            return None  # la page prend le flux relayé
        _sessions[name] = session
    threading.Thread(target=session.run, daemon=True).start()
    session.ready.wait(ANSWER_S)
    if session.answer is None or session.over.is_set():
        close(name)
        return None
    session.seen = time.monotonic()
    return {"session": name, "answer": session.answer, "candidates": list(session.candidates)}


def candidates(entity: str, name: str) -> list[dict] | None:
    """Adresses proposées par Home Assistant jusqu'ici ; None si le direct est fini. Garde le direct ouvert."""
    session = _sessions.get(name)
    if session is None or session.entity != entity or session.over.is_set():
        return None
    session.seen = time.monotonic()
    return list(session.candidates)


def close(name: str) -> None:
    with _lock:
        session = _sessions.pop(name, None)
    if session:
        session.over.set()
