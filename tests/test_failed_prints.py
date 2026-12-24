"""Impressions réussies et ratées : marquer, compter par période et par bobine."""
import pytest

from conftest import ADDON_DIR

if "failed_prints" not in (ADDON_DIR / "app" / "schema.sql").read_text(encoding="utf-8"):
    pytest.skip("module qui ne distingue pas les impressions ratées", allow_module_level=True)

from app.db import SCHEMA_VERSION, connect  # noqa: E402
from ha_sensors import sensors  # noqa: E402
from test_unsure_empty import restore  # noqa: E402
from test_prints import A2, finished, follow, get, ha, history, prints, recent, settings, spool  # noqa: E402,F401 (fixtures)

NONE = {"count": 0, "grams": 0, "cost_cents": 0, "unknown_cost": False}


def note(client, *lines, failed=None, name="Vase"):
    body = {"name": name, "lines": [{"spool_id": s["id"], "grams": g} for s, g in lines]}
    r = client.post("/api/prints", json=body if failed is None else {**body, "failed": failed})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def mark(client, print_id, failed):
    return client.post(f"/api/prints/{print_id}/result", json={"failed": failed})


def stats(client, query=""):
    return get(client, f"/api/stats/prints{query}")


def of_spool(client, s):
    return get(client, f"/api/prints/by-spool/{s['id']}")


def figures(part):
    return part["count"], part["grams"]


def move(client, print_id, day):
    conn = connect(client.data_dir)
    conn.execute("UPDATE prints SET ended_at = ? WHERE id = ?", (f"{day}T10:00:00", print_id))
    conn.commit()
    conn.close()


# ---------- Marquer ----------

def test_noted_print_succeeds_unless_told_otherwise(client):
    s = spool(client)
    note(client, (s, 30))
    note(client, (s, 10), failed=True)
    assert [p["failed"] for p in history(client)["prints"]] == [True, False]


def test_finished_print_can_be_marked_failed_when_validated(client, follow):
    s = spool(client, "AMS1-2")
    finished(follow, 40, {A2: 40})
    [p] = prints(client)
    assert p["failed"] is False
    r = client.post(f"/api/prints/{p['id']}/apply", json={"lines": [{"spool_id": s["id"], "grams": 40}], "failed": True})
    assert r.status_code == 200, r.text
    assert history(client)["prints"][0]["failed"] is True


def test_stopped_print_is_always_failed(client, follow):
    s = spool(client, "AMS1-2")
    follow(sensors("running", 50, 40, {A2: 40}))
    follow(sensors("failed", 50, 40, {A2: 40}))
    [p] = prints(client)
    assert p["failed"] is True
    lines = [{"spool_id": s["id"], "grams": 20}]
    assert client.post(f"/api/prints/{p['id']}/apply", json={"lines": lines, "failed": False}).status_code == 409
    assert get(client, f"/api/spools/{s['id']}")["remaining_g"] == 1000 and prints(client)  # rien n'est fait à moitié
    r = client.post(f"/api/prints/{p['id']}/apply", json={"lines": lines})
    assert r.status_code == 200, r.text
    assert mark(client, p["id"], False).status_code == 409
    assert history(client)["prints"][0]["failed"] is True
    assert figures(stats(client)["failed"]) == (1, 20)


def test_mark_later_and_change_back(client):
    s = spool(client)
    i = note(client, (s, 30))
    for failed in (True, True, False, False):  # deux fois de suite : sans effet
        assert mark(client, i, failed).status_code == 200
        assert history(client)["prints"][0]["failed"] is failed
    assert get(client, f"/api/spools/{s['id']}")["remaining_g"] == 970  # le stock ne bouge pas
    assert mark(client, 999, True).status_code == 404


def test_print_removed_automatically_can_be_marked(client, follow):
    settings(client, print_mode="auto")
    spool(client, "AMS1-2")
    finished(follow, 40, {A2: 40})
    [p] = recent(client)
    assert mark(client, p["id"], True).status_code == 200
    assert figures(stats(client)["failed"]) == (1, 40)


def test_undo_keeps_the_mark_but_no_longer_counts(client):
    s = spool(client)
    i = note(client, (s, 30), failed=True)
    assert client.post(f"/api/prints/{i}/undo").status_code == 200
    assert prints(client)[0]["failed"] is True
    assert stats(client) == {"done": NONE, "failed": NONE, "spools": []}
    client.post(f"/api/prints/{i}/apply", json={"lines": [{"spool_id": s["id"], "grams": 30}], "failed": False})
    assert history(client)["prints"][0]["failed"] is False


# ---------- Compter ----------

def test_figures_per_period_and_spool(client):
    a = spool(client, color="Noir", price_cents=2000)
    b = spool(client, color="Blanc", price_cents=1000)
    note(client, (a, 100), (b, 50))
    note(client, (a, 20), failed=True)
    old = note(client, (b, 10), failed=True)
    move(client, old, "2025-03-04")
    out = stats(client)
    assert out["done"] == {"count": 1, "grams": 150, "cost_cents": 250, "unknown_cost": False}
    assert out["failed"] == {"count": 2, "grams": 30, "cost_cents": 50, "unknown_cost": False}
    assert [(x["spool_id"], figures(x["done"]), figures(x["failed"])) for x in out["spools"]] == [
        (a["id"], (1, 100), (1, 20)), (b["id"], (1, 50), (1, 10))]
    assert out["spools"][0]["label"] == a["label"]
    year = stats(client, "?start=2025-01-01&end=2026-01-01")
    assert (figures(year["done"]), figures(year["failed"])) == ((0, 0), (1, 10))
    assert stats(client, "?start=2025-03-04&end=2025-03-05")["failed"]["count"] == 1
    assert stats(client, "?start=2025-03-05&end=2025-03-06")["failed"]["count"] == 0


def test_spool_page_counts_its_own_grams(client):
    a, b = spool(client), spool(client, color="Blanc")
    first = note(client, (a, 100), (b, 50), name="Vase")
    second = note(client, (a, 20), failed=True, name="Clip")
    out = of_spool(client, a)
    assert (figures(out["done"]), figures(out["failed"])) == ((1, 100), (1, 20))
    assert [(p["id"], p["name"], p["failed"], p["completed"], p["grams"]) for p in out["prints"]] == [
        (second, "Clip", True, True, 20), (first, "Vase", False, True, 100)]
    assert out["done"]["unknown_cost"] is True  # pas de prix
    assert figures(of_spool(client, b)["done"]) == (1, 50)
    assert client.get("/api/prints/by-spool/999").status_code == 404


def test_same_spool_twice_in_a_print_is_one_print(client):
    s = spool(client)
    note(client, (s, 10), (s, 5), failed=True)
    out = of_spool(client, s)
    assert figures(out["failed"]) == (1, 15)
    assert [p["grams"] for p in out["prints"]] == [15]


def test_print_counts_even_when_the_spool_had_nothing_left(client):
    s = spool(client)
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 0})
    note(client, (s, 30), failed=True)  # restant noté trop bas : rien à retirer
    assert figures(stats(client)["failed"]) == (1, 0)
    assert [(m["count"], m["failed"], m["unknown_cost"]) for m in history(client)["months"]] == [(1, 1, False)]


def test_quick_removal_and_ignored_print_do_not_count(client):
    s = spool(client)
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 900})
    i = note(client, (s, 30))
    client.post(f"/api/prints/{i}/undo")
    client.post(f"/api/prints/{i}/ignore")
    assert stats(client)["spools"] == []
    assert of_spool(client, s) == {"done": NONE, "failed": NONE, "prints": []}


def test_deleted_spool_keeps_its_figures(client):
    s = spool(client)
    note(client, (s, 30), failed=True)
    client.delete(f"/api/spools/{s['id']}")
    out = stats(client)
    assert figures(out["failed"]) == (1, 30) and out["failed"]["unknown_cost"]
    assert [(x["spool_id"], x["label"]) for x in out["spools"]] == [(None, s["label"])]


def test_months_count_the_failed_ones(client):
    s = spool(client)
    note(client, (s, 30))
    note(client, (s, 10), failed=True)
    [m] = history(client)["months"]
    assert (m["count"], m["failed"], m["grams"]) == (2, 1, 40)


def chart(client, query=""):
    return get(client, f"/api/stats/periods?start=2025-03-01&end=2025-05-01{query}")


def test_chart_shows_the_failed_grams_of_each_month(client):
    a = spool(client, price_cents=2000)
    b = spool(client, color="Blanc", filament={"brand": "Azure Film", "material": "PETG"})  # sans prix
    for day, s, g, failed in (("2025-03-04", a, 100, True), ("2025-03-31", b, 20, True), ("2025-04-01", a, 30, True), ("2025-04-02", a, 50, False)):
        move(client, note(client, (s, g), failed=failed), day)
    d = chart(client)
    assert [(r["key"], r["failed_g"], r["failed_cost_cents"]) for r in d["rows"]] == [("2025-03", 120, 200), ("2025-04", 30, 60)]
    assert (d["totals"]["failed_g"], d["totals"]["failed_cost_cents"]) == (150, 260)
    card = stats(client, "?start=2025-03-01&end=2025-05-01")["failed"]
    assert (card["grams"], card["cost_cents"]) == (150, 260)  # les mêmes chiffres que la carte
    petg = next(m["id"] for m in get(client, "/api/materials") if m["name"] == "PETG")
    assert [r["failed_g"] for r in chart(client, f"&material_id={petg}")["rows"]] == [20, 0]


def test_chart_starts_early_enough_for_the_first_failed_print(client):
    s = spool(client)
    move(client, note(client, (s, 10), failed=True), "2026-10-04")  # avant l'achat noté
    assert get(client, "/api/stats/periods")["totals"]["failed_g"] == 10


def test_print_of_a_deleted_spool_does_not_stretch_the_chart(client):
    kept, gone = spool(client), spool(client, color="Blanc")
    for failed in (True, False):
        move(client, note(client, (gone, 10), failed=failed), "2022-10-04")
    client.delete(f"/api/spools/{gone['id']}")
    d = get(client, "/api/stats/periods")
    assert d["unit"] == "month" and d["rows"][0]["key"] == kept["purchase_date"][:7] and d["totals"]["failed_g"] == 0


# ---------- Base ----------

def test_migration_from_v14_keeps_prints(client):
    s = spool(client)
    note(client, (s, 30))
    raw = connect(client.data_dir)
    raw.executescript("DROP TABLE failed_prints; PRAGMA user_version = 14;")
    raw.close()
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 15
    conn.close()
    assert figures(stats(client)["done"]) == (1, 30)


def test_backup_keeps_the_mark_and_older_ones_still_open(client):
    s = spool(client)
    note(client, (s, 30), failed=True)
    restore(client)
    assert figures(stats(client)["failed"]) == (1, 30)
    restore(client, lambda tables: tables.pop("failed_prints"))
    assert figures(stats(client)["done"]) == (1, 30)
