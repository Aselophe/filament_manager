"""Caméra en direct par WebRTC, comme dans Home Assistant : le module ne passe que les messages de départ, la vidéo va droit au navigateur."""
import importlib.util
import json
import threading
import time

import pytest
from ha_sensors import media, sensors
from test_prints import follow, get, ha  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(importlib.util.find_spec("app.services.camera_webrtc") is None, reason="bêta")

ICE = {"iceServers": [{"urls": "stun:stun.example:3478"}]}
NEAR, LATE = ({"candidate": f"candidate:{n} 1 udp 1 192.0.2.{n} 18555 typ host", "sdpMid": "0"} for n in (1, 2))


@pytest.fixture
def core(monkeypatch):
    """Faux Home Assistant. `events` : ce qu'il envoie après l'offre ; `late` : ce qu'il envoie une fois `more` levé ; `open` : directs ouverts."""
    from websockets.exceptions import ConnectionClosed
    from websockets.sync.server import serve

    def wait(ws, done):
        while not done():
            try:
                ws.recv(timeout=0.05)  # lève ConnectionClosed une fois fermé
            except TimeoutError:
                pass

    def talk(ws):
        ws.send(json.dumps({"type": "auth_required"}))
        assert json.loads(ws.recv()) == {"type": "auth", "access_token": "jeton"}
        ws.send(json.dumps({"type": "auth_ok"}))
        asked = json.loads(ws.recv())
        server.asked.append(asked)
        if asked["type"] == "camera/webrtc/get_client_config":
            ws.send(json.dumps({"id": asked["id"], "type": "result", **server.config}))
            return
        event = lambda e: ws.send(json.dumps({"id": asked["id"], "type": "event", "event": e}))
        server.open += 1
        try:
            ws.send(json.dumps({"id": asked["id"], "type": "result", **server.offer}))
            for e in server.events:
                event(e)
            wait(ws, server.more.is_set)
            event({"type": "candidate", "candidate": LATE})
            wait(ws, lambda: False)
        except ConnectionClosed:
            pass
        finally:
            server.open -= 1

    server = serve(talk, "127.0.0.1", 0)
    server.asked, server.open, server.more = [], 0, threading.Event()
    server.config = {"success": True, "result": {"configuration": ICE}}
    server.offer = {"success": True, "result": None}
    server.events = [{"type": "session", "session_id": "s1"}, {"type": "answer", "answer": "réponse"}, {"type": "candidate", "candidate": NEAR}]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.more.set()
    server.shutdown()


@pytest.fixture
def camera(client, ha, follow, core, monkeypatch):  # noqa: F811
    """Adresse du direct pendant une impression."""
    from app.services import camera_webrtc
    monkeypatch.setattr(camera_webrtc, "_sessions", {})
    follow(sensors("running", 5) + media())
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{core.socket.getsockname()[1]}/api")
    return "/" + get(client, "/api/prints/live")[0]["camera"] + "/webrtc"


def until(found, what=lambda x: x):
    for _ in range(100):
        value = found()
        if what(value):
            return value
        time.sleep(0.05)
    raise AssertionError(value)


def test_the_browser_gets_the_answer_of_home_assistant(client, camera, core):
    assert get(client, camera) == {"configuration": ICE}
    r = client.post(camera, json={"offer": "offre"})
    assert r.status_code == 200, r.text
    assert core.asked[-1] == {"id": 1, "type": "camera/webrtc/offer", "entity_id": "camera.p1s_camera", "offer": "offre"}
    assert r.json()["answer"] == "réponse"
    session = f"{camera}/{r.json()['session']}"
    until(lambda: get(client, session)["candidates"], lambda c: c == [NEAR])
    core.more.set()  # les autres adresses arrivent après la réponse
    until(lambda: get(client, session)["candidates"], lambda c: c == [NEAR, LATE])


def test_leaving_the_page_closes_the_camera(client, camera, core):
    session = f"{camera}/{client.post(camera, json={'offer': 'offre'}).json()['session']}"
    assert core.open == 1
    assert client.delete(session).status_code == 204
    until(lambda: core.open, lambda n: n == 0)
    assert client.get(session).status_code == 404
    assert client.delete(session).status_code == 204  # déjà fermé


def test_a_page_that_vanished_does_not_keep_the_camera_open(client, camera, core, monkeypatch):
    from app.services import camera_webrtc
    session = f"{camera}/{client.post(camera, json={'offer': 'offre'}).json()['session']}"
    monkeypatch.setattr(camera_webrtc, "SILENT_S", 0.2)
    until(lambda: core.open, lambda n: n == 0)
    assert client.get(session).status_code == 404


def test_not_too_many_at_once(client, camera, core, monkeypatch):
    """La page de trop prend le flux relayé ; celles qui regardent déjà ne sont pas coupées."""
    from app.services import camera_webrtc
    monkeypatch.setattr(camera_webrtc, "MOST", 1)
    session = f"{camera}/{client.post(camera, json={'offer': 'offre'}).json()['session']}"
    assert client.post(camera, json={"offer": "offre"}).status_code == 404
    assert client.get(session).status_code == 200


@pytest.mark.parametrize("offer, events", [
    ({"success": False, "error": {"code": "webrtc_offer_failed", "message": "non"}}, []),
    ({"success": True, "result": None}, [{"type": "session", "session_id": "s1"}, {"type": "error", "code": "webrtc_offer_failed", "message": "non"}])])
def test_refused_offer(client, camera, core, offer, events):
    core.offer, core.events = offer, events
    assert client.post(camera, json={"offer": "offre"}).status_code == 404
    until(lambda: core.open, lambda n: n == 0)


def test_no_answer_in_time(client, camera, core, monkeypatch):
    from app.services import camera_webrtc
    monkeypatch.setattr(camera_webrtc, "ANSWER_S", 0.3)
    core.events = []
    assert client.post(camera, json={"offer": "offre"}).status_code == 404
    until(lambda: core.open, lambda n: n == 0)


def test_camera_without_webrtc(client, camera, core, monkeypatch):
    core.config = {"success": False, "error": {"code": "webrtc_get_client_config_failed", "message": "non"}}
    assert client.get(camera).status_code == 404
    monkeypatch.setenv("HA_API_URL", "http://127.0.0.1:9/api")
    assert client.get(camera).status_code == 404
    assert client.post(camera, json={"offer": "offre"}).status_code == 404


def test_only_during_a_print(client, camera, core, ha, follow, monkeypatch):  # noqa: F811
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{ha.server_port}")
    follow(sensors("idle") + media())
    monkeypatch.setenv("HA_API_URL", f"http://127.0.0.1:{core.socket.getsockname()[1]}/api")
    assert client.get(camera).status_code == client.post(camera, json={"offer": "offre"}).status_code == 404
    assert core.asked == []
