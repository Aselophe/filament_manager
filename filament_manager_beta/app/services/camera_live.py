"""Caméra en direct : le flux de Home Assistant (HLS), relayé par le module.

L'adresse du flux ne se demande que par le WebSocket de Home Assistant (camera/stream). Elle contient un jeton : la page ne la voit
pas, elle passe par le module. Le flux MJPEG (camera_proxy_stream) ne marcherait pas : le Supervisor attend la fin d'une
réponse avant de la donner. Home Assistant arrête la caméra quand plus personne ne demande de vidéo.
"""
import json
import os
import re
from contextlib import contextmanager

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from . import notify

START_TIMEOUT_S = 20  # Home Assistant doit d'abord joindre l'imprimante
FILE_TIMEOUT_S = 20
FILE = re.compile(r"(master_playlist|playlist)\.m3u8|init\.mp4|segment/\d+(\.\d+)?\.m4s")
FAILED = (*notify.UNREACHABLE, WebSocketException, KeyError, TypeError, AttributeError)
# Morceaux d'une seconde de Home Assistant. Le dernier d'un segment peut ne durer qu'une image : hls.js le redemande alors sans fin et
# la vidéo se fige après une seconde. L'interface de Home Assistant ne s'en sert pas non plus sans HTTP/2.
_SMALL_PIECES = re.compile(rb"#EXT-X-(PART|PART-INF|SERVER-CONTROL|START|PRELOAD-HINT):[^\n]*\n?")
_ADDRESS = re.compile(r"/api/(hls/[a-f0-9]+)/master_playlist\.m3u8")

_streams: dict[str, str] = {}  # { caméra : adresse du flux chez Home Assistant }


@contextmanager
def asking(command: str, entity: str, **more):
    """Pose une question sur une caméra par le WebSocket de Home Assistant ; `ws` donne ensuite ses réponses."""
    base = notify.api_url().removesuffix("/api").replace("http", "ws", 1)
    with connect(f"{base}/websocket", proxy=None, open_timeout=notify.TIMEOUT_S, close_timeout=1) as ws:
        read(ws, notify.TIMEOUT_S)  # auth_required
        ws.send(json.dumps({"type": "auth", "access_token": os.environ.get("SUPERVISOR_TOKEN", "")}))
        if read(ws, notify.TIMEOUT_S).get("type") != "auth_ok":
            raise ValueError("accès refusé par Home Assistant")
        ws.send(json.dumps({"id": 1, "type": command, "entity_id": entity, **more}))
        yield ws


def read(ws, timeout: float = START_TIMEOUT_S) -> dict:
    return json.loads(ws.recv(timeout=timeout))


def ask(command: str, entity: str, timeout: float = START_TIMEOUT_S) -> dict:
    with asking(command, entity) as ws:
        return read(ws, timeout)


def start(entity: str) -> bool:
    """Demande le flux ; faux si la caméra n'en a pas, ou si Home Assistant ne répond pas."""
    try:
        found = _ADDRESS.fullmatch(ask("camera/stream", entity)["result"]["url"])
    except FAILED:
        return False
    if found:
        _streams[entity] = found[1]
    return found is not None


def file(entity: str, path: str, query: str) -> tuple[bytes, str] | None:
    """(contenu, type) d'une liste ou d'un morceau de la vidéo ; None s'il n'y est pas ou plus."""
    address = _streams.get(entity)
    if address is None or not FILE.fullmatch(path):
        return None
    try:
        content, kind = notify.fetch(f"{address}/{path}{'?' if query else ''}{query}", FILE_TIMEOUT_S)
    except notify.UNREACHABLE:
        return None
    return (_SMALL_PIECES.sub(b"", content) if path == "playlist.m3u8" else content), kind
