"""Reste d'une bobine Bambu Lab lu par l'AMS : montré à côté de celui de l'application, et repris seulement si on le demande."""
import pytest

from conftest import ADDON_DIR

if not (ADDON_DIR / "app" / "services" / "print_estimate.py").is_file():
    pytest.skip("module sans le reste lu par l'AMS", allow_module_level=True)

from app.services import prints as watcher  # noqa: E402
from ha_sensors import sensors  # noqa: E402
from test_print_chips import A, B, black, gone, place, see, tray  # noqa: E402,F401 (see : fixture)
from test_prints import apply, follow, get, ha, prints, spool  # noqa: E402,F401 (follow, ha : fixtures)

AT = "AMS 1 Tray 1"


def left(percent, **more):
    return tray(1, A, **{"remain": percent, "remain_enabled": True, **more})


def estimate(client, spool_id):
    return get(client, f"/api/prints/estimate/{spool_id}")


def correct(client, spool_id, grams):
    return client.post(f"/api/prints/estimate/{spool_id}", json={"grams": grams})


def remaining(client, spool_id):
    return get(client, f"/api/spools/{spool_id}")["remaining_g"]


def note(client, spool_id, grams, **more):
    assert client.post(f"/api/spools/{spool_id}/remaining", json={"mode": "net", "value": grams, **more}).status_code == 200


@pytest.fixture
def known(client, see):  # noqa: F811
    """Bobine noire reconnue par sa puce en AMS1-1, où l'AMS lit 62 %."""
    s = black(client, "AMS1-1")
    see(left(62), times=2)
    return s


# ---------- Montrer ----------

def test_estimate_is_shown_and_changes_nothing(client, known):
    assert estimate(client, known) == {"grams": 620, "can_correct": True, "wait": False, "never_noted": True}
    assert remaining(client, known) == 1000


def test_a_noted_spool_is_not_said_full(client, known):
    note(client, known, 700)
    assert estimate(client, known) == {"grams": 620, "can_correct": True, "wait": False, "never_noted": False}


def test_grams_given_by_home_assistant_come_first(client, see, known):  # noqa: F811
    see(left(62, remaining_weight_g=615))
    assert estimate(client, known)["grams"] == 615


def test_never_more_than_a_full_spool(client, see):  # noqa: F811
    s = spool(client, "AMS1-1", "Noir", {"color_hex": "#1C1C1C"}, initial_net_g=500)["id"]
    see(left(100, remaining_weight_g=1000), times=2)
    assert estimate(client, s)["grams"] == 500


@pytest.mark.parametrize("noted,offered", [(630, False), (610, False), (631, True), (609, True)])
def test_a_gap_of_one_percent_is_no_gap(client, known, noted, offered):
    note(client, known, noted)
    assert estimate(client, known)["can_correct"] is offered


@pytest.mark.parametrize("seen", [
    left(0), left(-1), left(62, remain_enabled=False), tray(1, None, remain=62, remain_enabled=True, remaining_weight_g=620),
    tray(1, B, remain=62, remain_enabled=True), gone(1)], ids=["zero", "inconnu", "non mesuré", "sans puce", "autre puce", "vide"])
def test_nothing_without_a_sure_reading(client, see, known, seen):  # noqa: F811
    see(seen)
    assert estimate(client, known) is None
    assert correct(client, known, 620).status_code == 409


def test_nothing_on_the_external_spool_or_in_stock(client, see):  # noqa: F811
    outside, stored = black(client, "EXT"), black(client)
    see(("P1S_1_ExternalSpool", {"empty": False, "type": "PLA", "color": "#1C1C1CFF", "remain": 62, "remain_enabled": True}), times=2)
    assert estimate(client, outside) is None and estimate(client, stored) is None


def test_nothing_when_the_spool_left_the_ams(client, known):
    place(client, known, "STOCK")
    assert estimate(client, known) is None


def test_nothing_from_an_old_reading(client, known, monkeypatch):
    monkeypatch.setattr(watcher, "STALE_S", -1)
    assert estimate(client, known) is None


def test_unknown_spool(client):
    assert client.get("/api/prints/estimate/999").status_code == 404
    assert correct(client, 999, 10).status_code == 404


# ---------- Corriger ----------

def test_correcting_notes_what_was_shown(client, known):
    assert correct(client, known, 620).status_code == 200
    assert remaining(client, known) == 620 and len(get(client, f"/api/spools/{known}/events")) == 1
    assert estimate(client, known) == {"grams": 620, "can_correct": False, "wait": False, "never_noted": False}


def test_a_figure_that_changed_since_is_refused(client, see, known):  # noqa: F811
    see(left(55))
    assert correct(client, known, 620).status_code == 409
    assert remaining(client, known) == 1000


def test_correcting_wins_over_a_later_date(client, known):
    note(client, known, 900, at="2099-01-01T00:00")
    assert correct(client, known, 620).status_code == 200
    assert remaining(client, known) == 620


def test_a_print_is_never_counted_twice(client, follow, known):  # noqa: F811
    """L'AMS a déjà déduit l'impression ; l'application la retire à la validation."""
    follow(sensors("running", 60, 90, {AT: 90}, parts=[left(57)]))
    assert estimate(client, known) == {"grams": 570, "can_correct": False, "wait": True, "never_noted": True}
    assert correct(client, known, 570).status_code == 409
    follow(sensors("finish", 100, 90, {AT: 90}, parts=[left(53)]))
    assert estimate(client, known)["wait"] and correct(client, known, 530).status_code == 409
    p, = prints(client)
    assert apply(client, p["id"], ({"id": known}, 90)).status_code == 200
    assert estimate(client, known) == {"grams": 530, "can_correct": True, "wait": False, "never_noted": False}
    assert correct(client, known, 530).status_code == 200 and remaining(client, known) == 530


def test_an_ignored_print_no_longer_blocks(client, follow, known):  # noqa: F811
    follow(sensors("running", 60, 90, {AT: 90}, parts=[left(57)]))
    follow(sensors("finish", 100, 90, {AT: 90}, parts=[left(53)]))
    client.post(f"/api/prints/{prints(client)[0]['id']}/ignore")
    assert estimate(client, known)["can_correct"]
