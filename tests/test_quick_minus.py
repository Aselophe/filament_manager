"""« −50 g » compté comme une impression : l'annuler l'efface."""
import pytest

from conftest import ADDON_DIR

if "def forget(" not in (ADDON_DIR / "app" / "services" / "print_log.py").read_text(encoding="utf-8") and not ADDON_DIR.name.endswith("_beta"):
    pytest.skip("module sans annulation d'une impression notée", allow_module_level=True)

from test_failed_prints import NONE, note, of_spool  # noqa: E402
from test_prints import finished, follow, get, ha, history, prints, spool  # noqa: E402,F401 (fixtures)


def left(client, s):
    return get(client, f"/api/spools/{s['id']}")["remaining_g"]


def test_cancelling_gives_the_grams_back_and_leaves_no_trace(client):
    s = spool(client)
    before = left(client, s)
    print_id = note(client, (s, 50), failed=True)
    assert left(client, s) == before - 50
    r = client.delete(f"/api/prints/{print_id}")
    assert r.status_code == 200, r.text
    assert left(client, s) == before
    assert get(client, f"/api/spools/{s['id']}/events") == []
    assert get(client, "/api/prints/history")["prints"] == []
    assert get(client, "/api/prints")["pending"] == []
    assert of_spool(client, s)["done"] == of_spool(client, s)["failed"] == NONE


def test_cannot_cancel_once_the_remaining_has_changed(client):
    s = spool(client)
    print_id = note(client, (s, 50))
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 300})
    r = client.delete(f"/api/prints/{print_id}")
    assert r.status_code == 409 and "a changé depuis" in r.json()["detail"]
    assert left(client, s) == 300
    assert len(get(client, "/api/prints/history")["prints"]) == 1


def test_unknown_print(client):
    assert client.delete("/api/prints/999").status_code == 404


def test_only_a_print_noted_by_hand_can_be_erased(client, follow):
    spool(client, "AMS1-1")
    finished(follow)
    print_id = prints(client)[0]["id"]
    r = client.delete(f"/api/prints/{print_id}")
    assert r.status_code == 409
    assert len(prints(client)) == 1


def test_quick_removal_during_validation_is_flagged_until_cancelled(client, follow):
    """« −50 g » pour une impression encore à valider : prévenir, sinon ses grammes partent deux fois."""
    s = spool(client, "AMS1-1")
    finished(follow)
    changed = lambda: prints(client)[0]["lines"][0]["changed"]
    assert changed() is False
    print_id = note(client, (s, 50), name=None)
    assert changed() is True
    client.delete(f"/api/prints/{print_id}")
    assert changed() is False


def test_cancelling_a_removal_that_emptied_the_spool(client):
    s = spool(client)
    before = left(client, s)
    print_id = note(client, (s, before), name=None)
    assert left(client, s) == 0
    assert client.delete(f"/api/prints/{print_id}").status_code == 200
    assert left(client, s) == before
    assert get(client, f"/api/spools/{s['id']}")["status"] == "neuve"
