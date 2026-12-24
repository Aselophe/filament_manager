"""Caméra en direct : le flux de Home Assistant (HLS), relayé par le module.

L'adresse du flux ne se demande que par le WebSocket de Home Assistant (camera/stream). Elle contient un jeton : la page ne la voit
pas, elle passe par le module. Le flux MJPEG (camera_proxy_stream) ne marcherait pas : le Supervisor attend la fin d'une
réponse avant de la donner. Home Assistant arrête la caméra quand plus personne ne demande de vidéo.
"""
import json
import os
import re

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from . import notify

START_TIMEOUT_S = 20  # Home Assistant doit d'abord joindre l'imprimante
FILE_TIMEOUT_S = 20
FILE = re.compile(r"(master_playlist|playlist)\.m3u8|init\.mp4|segment/\d+(\.\d+)?\.m4s")
_ADDRESS = re.compile(r"/api/(hls/[a-f0-9]+)/master_playlist\.m3u8")

_streams: dict[str, str] = {}  # { caméra : adresse du flux chez Home Assistant }


def _ask(entity: str) -> dict:
    base = notify.api_url().removesuffix("/api").replace("http", "ws", 1)
    with connect(f"{base}/websocket", proxy=None, open_timeout=notify.TIMEOUT_S, close_timeout=1) as ws:
        read = lambda: json.loads(ws.recv(timeout=START_TIMEOUT_S))
        read()  # auth_required
        ws.send(json.dumps({"type": "auth", "access_token": os.environ.get("SUPERVISOR_TOKEN", "")}))
        if read().get("type") != "auth_ok":
            raise ValueError("accès refusé par Home Assistant")
        ws.send(json.dumps({"id": 1, "type": "camera/stream", "entity_id": entity}))
        return read()


def start(entity: str) -> bool:
    """Demande le flux ; faux si la caméra n'en a pas, ou si Home Assistant ne répond pas."""
    _streams.pop(entity, None)
    try:
        found = _ADDRESS.fullmatch(_ask(entity)["result"]["url"])
    except (*notify.UNREACHABLE, WebSocketException, KeyError, TypeError, AttributeError):
        return False
    if found:
        _streams[entity] = found[1]
    return found is not None


def file(entity: str, path: str, query: str) -> tuple[bytes, str] | None:
    """(contenu, type) d'une liste ou d'un morceau de la vidéo ; None s'il n'y est pas ou plus."""
    if entity not in _streams or not FILE.fullmatch(path):
        return None
    try:
        return notify.fetch(f"{_streams[entity]}/{path}{'?' if query else ''}{query}", FILE_TIMEOUT_S)
    except notify.UNREACHABLE:
        return None
