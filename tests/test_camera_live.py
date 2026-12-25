"""Caméra en direct : le flux de Home Assistant (HLS), demandé par son WebSocket et relayé par le module."""
import importlib.util
import json
import threading

import pytest
from ha_sensors import media, sensors
from test_prints import follow, get, ha  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(importlib.util.find_spec("app.services.camera_live") is None, reason="bêta")

TOKEN = "abc123"
FILES = {f"/api/hls/{TOKEN}/master_playlist.m3u8": (b"#EXTM3U\nplaylist.m3u8\n", "application/vnd.apple.mpegurl"),
         f"/api/hls/{TOKEN}/segment/12.m4s": (b"video", "video/iso.segment"),
         f"/api/hls/{TOKEN}/segment/12.0.m4s": (b"morceau", "video/iso.segment")}


@pytest.fixture
def core(monkeypatch):
    """Faux Home Assistant : son WebSocket et ses fichiers. `core.answer` : réponse à camera/stream."""
    from websockets.datastructures import Headers
    from websockets.http11 import Response
    from websockets.sync.server import serve

    def talk(ws):
        ws.send(json.dumps({"type": "auth_required"}))
        if json.loads(ws.recv()) != {"type": "auth", "access_token": "jeton"}:
            ws.send(json.dumps({"type": "auth_invalid", "message": "non"}))
            return
        ws.send(json.dumps({"type": "auth_ok"}))
        asked = json.loads(ws.recv())
        server.asked.append(asked)
        ws.send(json.dumps({"id": asked["id"], "type": "result", **server.answer}))

    def files(_ws, request):
        if request.path == "/websocket":
            return None
        path, _, query = request.path.partition("?")
        server.asked.append((path, query))
        body, kind = FILES.get(path, (b"", "text/plain"))
        return Response(200 if body else 404, "", Headers({"Content-Type": kind, "Content-Length": str(len(body))}), body)

    server = serve(talk, "127.0.0.1", 0, process_request=files)
    server.asked, server.answer = [], {"success": True, "result": {"url": f"/api/hls/{TOKEN}/master_playlist.m3u8"}}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


@pytest.fixture
def camera(client, ha, follow, core, monkeypatch):  # noqa: F811
    """Adresse de la caméra pendant une impression."""
    from app.services import camera_live
    monkeypatch.setattr(camera_live, "_streams", {})
    follow(sensors("running", 5) + media())
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{core.socket.getsockname()[1]}/api")
    return "/" + get(client, "/api/prints/live")[0]["camera"]


def test_live_stream_of_home_assistant(client, camera, core):
    r = client.post(f"{camera}/stream")
    assert r.status_code == 200, r.text
    assert core.asked[0]["type"] == "camera/stream" and core.asked[0]["entity_id"] == "camera.p1s_camera"
    url = r.json()["url"]
    assert TOKEN not in r.text and url == f"{camera[1:]}/stream/master_playlist.m3u8"
    r = client.get(f"/{url}")
    assert (r.text, r.headers["content-type"], r.headers["cache-control"]) == (
        "#EXTM3U\nplaylist.m3u8\n", "application/vnd.apple.mpegurl", "no-store")
    assert client.get(f"{camera}/stream/segment/12.m4s").content == b"video"
    assert client.get(f"{camera}/stream/segment/12.0.m4s?_HLS_msn=3&_HLS_part=1&autre=2").content == b"morceau"
    assert core.asked[-1] == (f"/api/hls/{TOKEN}/segment/12.0.m4s", "_HLS_msn=3&_HLS_part=1")
    assert client.get(f"{camera}/stream/segment/99.m4s").status_code == 404


LISTE = """#EXTM3U
#EXT-X-VERSION:6
#EXT-X-INDEPENDENT-SEGMENTS
#EXT-X-MAP:URI="init.mp4"
#EXT-X-TARGETDURATION:6
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-PART-INF:PART-TARGET=1.000
#EXT-X-SERVER-CONTROL:CAN-BLOCK-RELOAD=YES,PART-HOLD-BACK=2.000
#EXT-X-START:TIME-OFFSET=-2.000,PRECISE=YES
#EXT-X-PART:DURATION=0.933,URI="./segment/0.6.m4s",INDEPENDENT=YES
#EXT-X-PART:DURATION=0.033,URI="./segment/0.7.m4s"
#EXTINF:6.000,
./segment/0.m4s
#EXT-X-PART:DURATION=0.900,URI="./segment/1.0.m4s",INDEPENDENT=YES
#EXT-X-PRELOAD-HINT:TYPE=PART,URI="./segment/1.1.m4s"
"""


@pytest.mark.skipif(importlib.util.find_spec("app.services.camera_webrtc") is None, reason="bêta")
def test_whole_pieces_only(client, camera, monkeypatch):
    """Le dernier morceau d'un segment peut ne durer qu'une image : le lecteur le redemande sans fin et la vidéo se fige après une seconde."""
    monkeypatch.setitem(FILES, f"/api/hls/{TOKEN}/playlist.m3u8", (LISTE.encode(), "application/vnd.apple.mpegurl"))
    client.post(f"{camera}/stream")
    assert client.get(f"{camera}/stream/playlist.m3u8").text.splitlines() == [
        "#EXTM3U", "#EXT-X-VERSION:6", "#EXT-X-INDEPENDENT-SEGMENTS", '#EXT-X-MAP:URI="init.mp4"', "#EXT-X-TARGETDURATION:6",
        "#EXT-X-MEDIA-SEQUENCE:0", "#EXTINF:6.000,", "./segment/0.m4s"]


def test_only_the_files_of_the_stream(client, camera, core):
    assert client.get(f"{camera}/stream/master_playlist.m3u8").status_code == 404  # jamais demandé
    client.post(f"{camera}/stream")
    asked = len(core.asked)
    for path in ("..%2F..%2Fstates", "segment/a.m4s", "segment/1.m4s%3Fx=1", "autre.m3u8", "segment/1.m4s%0Ax"):
        assert client.get(f"{camera}/stream/{path}").status_code == 404
    assert len(core.asked) == asked


def test_second_viewer_does_not_cut_the_first(client, camera, core):
    """Le flux est partagé : le demander de nouveau, même sans succès, n'arrête pas la page qui le regarde."""
    client.post(f"{camera}/stream")
    core.answer = {"success": False, "error": {}}
    client.post(f"{camera}/stream")
    assert client.get(f"{camera}/stream/segment/12.m4s").content == b"video"


@pytest.mark.parametrize("answer", [{"success": False, "error": {"code": "start_stream_failed", "message": "non"}},
                                    {"success": True, "result": {"url": "/api/autre"}}, {"success": True, "result": None}])
def test_camera_without_a_stream(client, camera, core, answer):
    """A1, P1 : des images seulement."""
    core.answer = answer
    assert client.post(f"{camera}/stream").status_code == 404


def test_home_assistant_that_does_not_answer(client, camera, monkeypatch):
    monkeypatch.setenv("HA_API_URL", "http://127.0.0.1:9/api")
    assert client.post(f"{camera}/stream").status_code == 404
    monkeypatch.setenv("HA_API_URL", "http://127.0.0.1:9/api")
    assert client.get(f"{camera}/stream/master_playlist.m3u8").status_code == 404


def test_no_stream_without_a_print(client, camera, core, ha, follow, monkeypatch):  # noqa: F811
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{ha.server_port}")
    follow(sensors("idle") + media())
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{core.socket.getsockname()[1]}/api")
    assert client.post(f"{camera}/stream").status_code == 404
    assert core.asked == []
