"""Durée de conservation de l'historique et des images des impressions."""
from datetime import date

import pytest

from conftest import ADDON_DIR

if not (ADDON_DIR / "app" / "services" / "print_retention.py").is_file():
    pytest.skip("module sans durée de conservation des impressions", allow_module_level=True)

from app.services import print_pictures, print_retention  # noqa: E402
from test_failed_prints import mark, note, stats  # noqa: E402
from test_print_history import sql  # noqa: E402
from test_prints import finish, get, history, prints, remaining, spool  # noqa: E402

TODAY = date(2026, 12, 24)
KB = 1024


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setattr(print_pictures, "_today", lambda: TODAY)


def storage(client):
    return get(client, "/api/prints/storage")


def choose(client, **body):
    r = client.put("/api/prints/storage", json={"confirmed": 1000, **body})
    assert r.status_code == 200, r.text
    return r.json()


def printed(client, s, day, size=KB):
    """Une impression de ce jour-là, avec une image de cette taille."""
    print_id = note(client, (s, 5), name=day)
    at = f"{day}T10:00:00"
    sql(client, "UPDATE prints SET ended_at = ? WHERE id = ?", at, print_id)
    sql(client, "UPDATE remaining_events SET at = ? WHERE id IN (SELECT event_id FROM print_lines WHERE print_id = ?)", at, print_id)
    folder = client.data_dir / "prints"
    folder.mkdir(exist_ok=True)
    (folder / f"{print_id}-{day.replace('-', '')}100000.png").write_bytes(b"x" * size)
    return print_id


def readings(client):
    return [tuple(r) for r in sql(client, "SELECT * FROM remaining_events ORDER BY id")]


def pictures(client):
    return sorted(int(f.name.split("-")[0]) for f in (client.data_dir / "prints").glob("[0-9]*.png"))


def kept(client):
    return sorted(p["id"] for p in history(client)["prints"])


def waiting(client, print_id):
    sql(client, "UPDATE prints SET status = 'attente' WHERE id = ?", print_id)


def copies(client):
    return get(client, "/api/backup/safety-copies")


def close(client, s, at):
    """Bobine finie à cette date."""
    sql(client, "UPDATE remaining_events SET at = '2026-12-01T10:00:00' WHERE spool_id = ?", s["id"])
    finish(client, s)
    sql(client, "UPDATE remaining_events SET at = ? WHERE id = (SELECT MAX(id) FROM remaining_events WHERE spool_id = ?)", at, s["id"])


# ---------- État ----------

def test_nothing_yet(client):
    r = storage(client)
    assert (r["history"], r["pictures"]) == ("tout", "auto")
    assert r["prints"] == {"count": 0, "since": None} and r["images"] == {"count": 0, "bytes": 0, "clearable": 0, "clearable_bytes": 0}
    print_retention.apply(client.data_dir)  # sans aucun dossier d'images


def test_counts_weight_and_what_each_choice_would_erase(client):
    s = spool(client)
    printed(client, s, "2025-01-10", 3 * KB)
    printed(client, s, "2026-12-01", 2 * KB)
    r = storage(client)
    assert r["prints"] == {"count": 2, "since": "2025-01-10T10:00:00"}
    assert (r["images"]["count"], r["images"]["bytes"]) == (2, 5 * KB)
    assert r["history_erases"] == {"tout": 0, "24": 0, "12": 1, "6": 1, "3": 1, "1": 1}
    assert r["pictures_erases"]["mois-1"] == {"count": 1, "bytes": 3 * KB}
    assert r["pictures_erases"]["auto"] == {"count": 0, "bytes": 0}
    assert pictures(client) and len(kept(client)) == 2  # demander n'efface rien


# ---------- Historique ----------

def test_by_default_the_history_is_never_erased(client):
    s = spool(client)
    old = printed(client, s, "2019-01-01")
    print_retention.apply(client.data_dir)
    assert kept(client) == [old] and pictures(client) == [old]


def test_old_prints_leave_but_stock_and_money_do_not_change(client):
    s = spool(client, price_cents=2000)
    old, edge, new = (printed(client, s, d) for d in ("2026-09-23", "2026-09-24", "2026-12-20"))
    assert mark(client, old, "ratee").status_code == 200
    before = remaining(client, s), get(client, "/api/stats/summary"), get(client, "/api/stats/top"), readings(client)
    assert stats(client)["ratee"]["count"] == 1
    r = choose(client, history="3")
    assert r["erased"] == 1 and r["history"] == "3" and r["prints"]["count"] == 2
    assert kept(client) == [edge, new] and pictures(client) == [edge, new]
    assert stats(client)["ratee"]["count"] == 0
    assert (remaining(client, s), get(client, "/api/stats/summary"), get(client, "/api/stats/top"), readings(client)) == before
    assert sql(client, "SELECT COUNT(*) FROM print_lines")[0][0] == 2


def test_prints_to_check_are_never_erased(client):
    s = spool(client)
    old = printed(client, s, "2020-01-01")
    waiting(client, old)
    choose(client, history="1", pictures="finie")
    finish(client, s)
    print_retention.apply(client.data_dir)
    assert client.delete("/api/prints/storage/pictures?confirmed=0").status_code == 200
    assert [p["id"] for p in prints(client)] == [old] and pictures(client) == [old]


def test_applied_as_time_passes(client, monkeypatch):
    s = spool(client)
    p = printed(client, s, "2026-12-01")
    assert choose(client, history="1")["erased"] == 0
    assert not copies(client)  # rien d'effacé : pas de copie inutile
    monkeypatch.setattr(print_pictures, "_today", lambda: date(2027, 1, 1))
    print_retention.apply(client.data_dir)
    assert kept(client) == [p]
    monkeypatch.setattr(print_pictures, "_today", lambda: date(2027, 1, 2))
    print_retention.apply(client.data_dir)
    assert kept(client) == [] and pictures(client) == []


@pytest.mark.parametrize("today, months, first", [
    (date(2026, 3, 31), 1, "2026-02-28"), (date(2026, 1, 15), 3, "2025-10-15"), (date(2028, 2, 29), 12, "2027-02-28"),
    (date(2026, 12, 24), 24, "2024-12-24")])
def test_first_day_kept(monkeypatch, today, months, first):
    monkeypatch.setattr(print_pictures, "_today", lambda: today)
    assert print_pictures.first_day(months) == first


def test_safety_copy_brings_the_prints_back_for_good(client):
    s = spool(client)
    old = printed(client, s, "2020-01-01")
    choose(client, history="1", pictures="mo-50")
    copy, = copies(client)
    assert client.post(f"/api/backup/safety-copies/{copy['name']}/restore").status_code == 200
    assert storage(client)["history"] == "tout"  # le choix d'avant est revenu aussi
    print_retention.apply(client.data_dir)
    assert kept(client) == [old]
    assert storage(client)["pictures"] == "mo-50"  # réglage de cette installation : gardé


def test_restoring_never_brings_back_an_old_choice(client):
    choose(client, history="1", pictures="mois-1")
    archive = client.get("/api/backup").content
    choose(client, history="tout", pictures="auto")
    assert client.post("/api/backup", files={"file": ("a.zip", archive, "application/zip")}).status_code == 200
    assert (storage(client)["history"], storage(client)["pictures"]) == ("tout", "auto")


def test_restoring_an_older_backup_by_mistake_keeps_the_pictures_a_while(client):
    import os
    import time
    s = spool(client)
    archive = client.get("/api/backup").content
    p = printed(client, s, "2026-12-01")
    waiting(client, p)
    assert client.post("/api/backup", files={"file": ("a.zip", archive, "application/zip")}).status_code == 200
    print_retention.apply(client.data_dir)
    assert storage(client)["images"] == {"count": 1, "bytes": KB, "clearable": 1, "clearable_bytes": KB}  # sa place compte
    copy, = copies(client)
    assert client.post(f"/api/backup/safety-copies/{copy['name']}/restore").status_code == 200
    assert prints(client)[0]["picture"] is not None
    assert client.post("/api/backup", files={"file": ("a.zip", archive, "application/zip")}).status_code == 200
    old = time.time() - 31 * 86400
    os.utime(client.data_dir / "prints" / print_pictures.RESTORED, (old, old))
    print_retention.apply(client.data_dir)
    assert pictures(client) == []


def test_erased_prints_take_their_pictures_even_after_a_restore(client):
    s = spool(client)
    printed(client, s, "2020-01-01")
    (client.data_dir / "prints" / print_pictures.RESTORED).touch()
    choose(client, history="1")
    assert pictures(client) == []


def test_never_erases_more_than_what_was_confirmed(client):
    s = spool(client)
    a, b = printed(client, s, "2020-01-01"), printed(client, s, "2020-01-02")
    for body in ({"history": "1"}, {"history": "1", "confirmed": 1}, {"pictures": "mois-1", "confirmed": 1}):
        assert client.put("/api/prints/storage", json=body).status_code == 409
    assert client.delete("/api/prints/storage/pictures?confirmed=1").status_code == 409
    assert kept(client) == pictures(client) == [a, b] and not copies(client)
    assert (storage(client)["history"], storage(client)["pictures"]) == ("tout", "auto")


def test_print_validated_late_stays_as_long_as_its_reading(client):
    """Sinon son relevé passerait pour une pesée, et changer la bobine d'une impression d'avant ne le suivrait plus."""
    s = spool(client)
    late = printed(client, s, "2026-06-01")
    sql(client, "UPDATE remaining_events SET at = '2026-12-20T10:00:00'")
    assert storage(client)["history_erases"]["1"] == 0
    choose(client, history="1")
    assert kept(client) == [late]

# ---------- Images ----------

def test_as_soon_as_the_spool_is_finished(client):
    a, b = spool(client), spool(client, color="Blanc")
    first, second = printed(client, a, "2026-12-01"), printed(client, b, "2026-12-02")
    assert choose(client, pictures="finie")["images"]["count"] == 2
    finish(client, a)
    print_retention.apply(client.data_dir)
    assert pictures(client) == [second] and kept(client) == [first, second]  # l'impression reste


def test_picture_without_a_known_spool_is_not_a_finished_spool(client, monkeypatch):
    s = spool(client)
    ids = [printed(client, s, "2026-12-01"), printed(client, s, "2026-12-02")]
    sql(client, "UPDATE print_lines SET spool_id = NULL")
    choose(client, pictures="finie")
    assert pictures(client) == ids
    monkeypatch.setattr(print_pictures, "KEPT", 1)
    print_retention.apply(client.data_dir)
    assert pictures(client) == ids[1:]


def test_after_several_finished_spools(client):
    spools = [spool(client, color=c) for c in ("Noir", "Blanc", "Rouge", "Vert")]
    ids = [printed(client, s, "2026-12-01") for s in spools]
    for s, at in zip(spools, ("2026-12-10T08:00:00", "2026-12-12T08:00:00", "2026-12-11T08:00:00")):
        close(client, s, at)
    choose(client, pictures="bobines-2")
    assert pictures(client) == ids[1:]  # Noir a fini la première ; Vert sert encore


def test_after_a_period(client):
    s = spool(client)
    _, recent = printed(client, s, "2026-11-23"), printed(client, s, "2026-11-24")
    choose(client, pictures="mois-1")
    assert pictures(client) == [recent]


def test_only_the_last_ones_within_a_volume(client):
    s = spool(client)
    ids = [printed(client, s, f"2026-12-0{n}", 4 * KB * KB) for n in range(1, 5)]
    choose(client, pictures="mo-10")
    assert pictures(client) == ids[2:]


def test_history_choice_does_not_change_the_pictures_choice(client):
    choose(client, pictures="mois-6")
    r = choose(client, history="12")
    assert (r["history"], r["pictures"]) == ("12", "mois-6")


def test_empty_the_pictures(client):
    s = spool(client)
    a, b = printed(client, s, "2026-12-01", 3 * KB), printed(client, s, "2026-12-02")
    waiting(client, b)
    live = client.data_dir / "prints" / "en-cours-1.png"
    live.write_bytes(b"x")
    assert storage(client)["images"] == {"count": 2, "bytes": 4 * KB, "clearable": 1, "clearable_bytes": 3 * KB}
    r = client.delete("/api/prints/storage/pictures?confirmed=1").json()
    assert r["images"] == {"count": 1, "bytes": KB, "clearable": 0, "clearable_bytes": 0}
    assert pictures(client) == [b] and live.is_file()
    assert kept(client) == [a] and history(client)["prints"][0]["picture"] is None


def test_unknown_choices_are_refused_or_erase_nothing(client):
    assert client.put("/api/prints/storage", json={"history": "0"}).status_code == 400
    assert client.put("/api/prints/storage", json={"pictures": "mois-0"}).status_code == 400
    s = spool(client)
    old = printed(client, s, "2019-01-01")
    for key in ("print_history_keep", "print_pictures_keep"):  # sauvegarde d'une version plus récente
        sql(client, "INSERT INTO settings(key, value) VALUES (?, 'inconnu')", key)
    print_retention.apply(client.data_dir)
    assert kept(client) == [old] and pictures(client) == [old] and storage(client)["history"] == "tout"
