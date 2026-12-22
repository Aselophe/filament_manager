"""D'une suite de lectures à une impression finie (bêta) : quoi, combien, quel doute."""
import pytest

from conftest import ADDON_DIR

if not (ADDON_DIR / "app" / "services" / "print_job.py").is_file():
    pytest.skip("module sans suivi des impressions", allow_module_level=True)

from app.services.print_job import follow, needed  # noqa: E402

A2, A4, EXT, EXT2 = "AMS 1 Tray 2", "AMS 1 Tray 4", "External Spool", "External Spool 2"
T0, T1 = "2026-12-22T10:00:00+00:00", "2026-12-22T13:00:00+00:00"


def now(status="printing", progress=0, total=0, trays=None, job="Casque", length=None, active=None, start=None):
    return {"id": "x", "name": "P1S", "status": status, "job": job, "progress": progress, "total": total,
            "trays": trays or {}, "length": length, "active": active, "start": start, "loaded": {}, "sensors": {}}


def run(*readings):
    """Impressions finies, et ce qui est encore suivi, après ces lectures."""
    seen, out = None, []
    for r in readings:
        seen, jobs = follow(seen, r)
        out += jobs
    return out, seen


def one(*readings):
    (job,), seen = run(*readings)
    assert seen is None
    return job


def test_finished():
    job = one(now(progress=60, total=50, trays={A2: 42, A4: 8}), now("done", 100, 50, {A2: 42, A4: 8}))
    assert (job["name"], job["completed"], job["missed"], job["total"], job["parts"]) == ("Casque", True, False, 50, {A2: 42, A4: 8})


def test_nothing_before_the_first_print_seen():
    assert run(now("idle"), now("done", 100, 50, {A2: 50})) == ([], None)


def test_stopped_is_estimated_from_progress():
    job = one(now(progress=25, total=40, trays={A2: 40}), now("stopped", 0, 40, {A2: 40}))
    assert (job["completed"], job["total"], job["parts"]) == (False, 10, {A2: 10})
    assert run(now(progress=0, total=40), now("stopped", 0, 40)) == ([], None)


def test_back_to_idle_without_saying_done():
    assert one(now(progress=99, total=30), now("idle", 0))["completed"] is True
    assert one(now(progress=50, total=30), now("idle", 0))["total"] == 15


def test_other_states_wait():
    out, seen = run(now(progress=50, total=30), now("other", None), now("other", 0))
    assert out == [] and seen["progress"] == 50


# ---------- X2D et sources mélangées ----------

def test_ams_then_external_gives_the_rest_to_the_external_spool():
    """ha-bambulab met tout le poids sur le support externe tant qu'il sert, et l'oublie sinon."""
    job = one(now(progress=10, total=50, trays={A2: 30}, active=A2), now(progress=60, total=50, trays={EXT: 50}, active=EXT),
              now(progress=90, total=50, trays={A2: 30}, active=A2), now("done", 100, 50, {A2: 30}))
    assert job["parts"] == {A2: 30, EXT: 20}


def test_external_seen_but_ams_has_everything():
    job = one(now(progress=10, total=50, trays={A2: 50}, active=A2), now(progress=60, total=50, trays={EXT: 50}, active=EXT),
              now("done", 100, 50, {A2: 50}))
    assert job["parts"] == {A2: 50}


def test_two_external_spools_cannot_be_split():
    job = one(now(progress=10, total=50, trays={EXT: 50}), now(progress=60, total=50, trays={EXT2: 50}), now("done", 100, 50, {EXT2: 50}))
    assert job["parts"] == {EXT: None, EXT2: None} and job["total"] == 50


def test_place_seen_while_printing_wins_over_the_end():
    assert one(now(progress=60, total=40, trays={EXT: 40}), now("done", 100, 40, {A2: 40}))["parts"] == {EXT: 40}


# ---------- Longueur (Klipper, Creality, Elegoo) ----------

def test_length_is_what_was_really_used():
    job = one(now(progress=30, length=2000), now(progress=60, length=5000), now("stopped", 0, length=0))
    assert (job["length"], job["completed"], job["total"]) == (5000, False, 0)
    assert one(now(progress=30, length=2000), now("done", None, length=6100))["length"] == 6100


def test_active_place_tells_which_spool():
    assert one(now(progress=30, length=10, active=A2), now("done", 100, length=20))["parts"] == {A2: None}
    assert one(now(progress=30, length=10, active=A2), now(progress=40, length=10, active=A4), now("done", 100, length=20))["parts"] \
        == {A2: None, A4: None}


# ---------- Chiffres perdus, fin non vue ----------

def test_figures_lost_during_the_print_are_kept():
    job = one(now(progress=30, total=40, trays={A2: 40}), now(progress=None, job=None), now(progress=60, total=40), now("done", 100))
    assert (job["name"], job["total"], job["parts"]) == ("Casque", 40, {A2: 40})


def ends(*readings):
    out, seen = run(*readings)
    return [(j["name"], j["missed"], j["total"], j["length"] and round(j["length"])) for j in out], seen


@pytest.mark.parametrize("a,b", [((50, 30), (100, 12)), ((80, 0), (100, 0))])
def test_next_print_already_done_without_a_start_time(a, b):
    """Imprimantes sans heure de début : le nom distingue les deux impressions, aucune n'est perdue."""
    assert ends(now(progress=a[0], total=a[1], job="A"), now("done", b[0], b[1], job="B")) \
        == ([("A", True, a[1], None), ("B", False, b[1], None)], None)


@pytest.mark.parametrize("a,b", [(20, 5), (80, 0), (80, 1), (50, 55)])
def test_next_print_running_without_a_start_time(a, b):
    out, seen = ends(now(progress=a, length=5000, job="A"), now(progress=b, length=b * 10, job="B"))
    assert [(n, m) for n, m, _, _ in out] == [("A", True)]
    assert (seen["job"], seen["progress"], seen["length"]) == ("B", b, b * 10)


def test_each_print_is_counted_once():
    out, _ = ends(now(progress=80, total=30, job="A"), now(progress=0, total=12, job="B"), now(progress=1, total=12, job="B"),
                  now("done", 100, 12, job="B"))
    assert out == [("A", True, 30, None), ("B", False, 12, None)]


def test_next_print_started_soon_after():
    out, seen = ends(now(progress=90, total=30, job="A", start=T0), now(progress=2, total=12, job="B", start="2026-12-22T10:08:00+00:00"))
    assert [o[0] for o in out] == ["A"] and seen["job"] == "B"


def test_new_name_without_progress_waits():
    out, seen = ends(now(progress=80, total=30, job="A"), now(progress=None, total=0, job="B"))
    assert out == [] and (seen["job"], seen["progress"]) == ("A", 80)


def test_renamed_at_the_very_end_is_the_same_print():
    assert ends(now(progress=80, total=30, job="plate_1"), now("done", 100, 30, job="Vase"))[0] == [("plate_1", False, 30, None)]


def test_external_then_ams_without_its_weight_is_not_split():
    job = one(now(progress=10, total=50, trays={EXT: 50}, active=EXT), now(progress=60, total=50, active=A2), now("done", 100, 50))
    assert job["parts"] == {EXT: None, A2: None}


def test_end_not_seen_then_next_print_running():
    first = now(progress=80, total=30, trays={A2: 30}, job="A", start=T0)
    second = now(progress=5, total=12, trays={A4: 12}, job="B", start=T1)
    (job,), seen = run(first, second)
    assert (job["name"], job["missed"], job["parts"], job["total"]) == ("A", True, {A2: 30}, 30)
    assert seen["job"] == "B" and seen["trays"] == {A4: 12}


def test_end_not_seen_then_next_print_done():
    jobs, seen = run(now(progress=80, total=30, trays={A2: 30}, job="A", start=T0), now("done", 100, 12, {A4: 12}, job="B", start=T1))
    assert [(j["name"], j["missed"], j["parts"]) for j in jobs] == [("A", True, {A2: 30}), ("B", False, {A4: 12})] and seen is None


def test_title_changing_during_the_print_is_the_same_print():
    for start in (None, T0):
        out, seen = run(now(progress=5, total=30, job="plate_1", start=start), now(progress=6, total=30, job="Vase", start=start))
        assert out == [] and seen["job"] == "Vase"


def test_same_file_again_without_a_start_time():
    out, seen = run(now(progress=90, length=5000), now(progress=3, length=100))
    assert out[0]["missed"] and seen["length"] == 100
    assert round(out[0]["length"]) == 5556  # estimée jusqu'à la fin
    assert run(now(progress=90, length=5000), now(progress=0, length=0))[0] == []  # avancement perdu un instant


def test_start_moving_a_little_is_the_same_print():
    assert run(now(progress=20, start=T0), now(progress=30, start="2026-12-22T10:04:00+00:00"))[0] == []


# ---------- Besoin prévu ----------

def test_needed():
    assert needed(now(progress=10, total=50, trays={A2: 30, EXT: 20})) == {A2: 30, EXT: 20}
    assert needed(now(progress=10, total=50)) == {None: 50}
    assert needed(now(progress=10)) == {}
