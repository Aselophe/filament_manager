"""Résultat des impressions (réussie, avec défauts, ratée, test) : marquer, compter par période et par bobine."""
import pytest

from conftest import ADDON_DIR

if "print_results" not in (ADDON_DIR / "app" / "schema.sql").read_text(encoding="utf-8"):
    pytest.skip("module qui ne note pas le résultat des impressions", allow_module_level=True)

from app.db import SCHEMA_VERSION, connect  # noqa: E402
from ha_sensors import sensors  # noqa: E402
from test_unsure_empty import restore  # noqa: E402
from test_prints import A2, finished, follow, get, ha, history, prints, recent, settings, spool  # noqa: E402,F401 (fixtures)

NONE = {"count": 0, "grams": 0, "cost_cents": 0, "unknown_cost": False}
EMPTY = {"reussie": NONE, "defauts": NONE, "ratee": NONE, "test": NONE, **({"sans_reponse": NONE} if SCHEMA_VERSION >= 19 else {})}


def note(client, *lines, result=None, name="Vase"):
    body = {"name": name, "lines": [{"spool_id": s["id"], "grams": g} for s, g in lines]}
    r = client.post("/api/prints", json=body if result is None else {**body, "result": result})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def mark(client, print_id, result):
    return client.post(f"/api/prints/{print_id}/result", json={"result": result})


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
    note(client, (s, 10), result="ratee")
    assert [p["result"] for p in history(client)["prints"]] == ["ratee", "reussie"]


def test_finished_print_can_be_marked_failed_when_validated(client, follow):
    s = spool(client, "AMS1-2")
    finished(follow, 40, {A2: 40})
    [p] = prints(client)
    assert p["result"] == "reussie"
    r = client.post(f"/api/prints/{p['id']}/apply", json={"lines": [{"spool_id": s["id"], "grams": 40}], "result": "ratee"})
    assert r.status_code == 200, r.text
    assert history(client)["prints"][0]["result"] == "ratee"


def test_stopped_print_is_always_failed(client, follow):
    s = spool(client, "AMS1-2")
    follow(sensors("running", 50, 40, {A2: 40}))
    follow(sensors("failed", 50, 40, {A2: 40}))
    [p] = prints(client)
    assert p["result"] == "ratee"
    lines = [{"spool_id": s["id"], "grams": 20}]
    assert client.post(f"/api/prints/{p['id']}/apply", json={"lines": lines, "result": "reussie"}).status_code == 409
    assert get(client, f"/api/spools/{s['id']}")["remaining_g"] == 1000 and prints(client)  # rien n'est fait à moitié
    r = client.post(f"/api/prints/{p['id']}/apply", json={"lines": lines})
    assert r.status_code == 200, r.text
    assert mark(client, p["id"], "test").status_code == mark(client, p["id"], "reussie").status_code == 409
    assert history(client)["prints"][0]["result"] == "ratee"
    assert figures(stats(client)["ratee"]) == (1, 20)


def test_mark_later_and_change_back(client):
    s = spool(client)
    i = note(client, (s, 30))
    for result in ("ratee", "ratee", "defauts", "test", "reussie", "reussie"):  # deux fois de suite : sans effet
        assert mark(client, i, result).status_code == 200
        assert history(client)["prints"][0]["result"] == result
    assert get(client, f"/api/spools/{s['id']}")["remaining_g"] == 970  # le stock ne bouge pas
    assert mark(client, 999, "ratee").status_code == 404
    assert mark(client, i, "autre").status_code == 400


def test_print_removed_automatically_can_be_marked(client, follow):
    settings(client, print_mode="auto")
    spool(client, "AMS1-2")
    finished(follow, 40, {A2: 40})
    [p] = recent(client)
    assert mark(client, p["id"], "ratee").status_code == 200
    assert figures(stats(client)["ratee"]) == (1, 40)


def test_undo_keeps_the_mark_but_no_longer_counts(client):
    s = spool(client)
    i = note(client, (s, 30), result="ratee")
    assert client.post(f"/api/prints/{i}/undo").status_code == 200
    assert prints(client)[0]["result"] == "ratee"
    assert stats(client) == {**EMPTY, "spools": []}
    client.post(f"/api/prints/{i}/apply", json={"lines": [{"spool_id": s["id"], "grams": 30}], "result": "reussie"})
    assert history(client)["prints"][0]["result"] == "reussie"


def test_page_from_before_the_update_gets_an_error_not_a_lost_choice(client):
    body = {"name": "Vase", "lines": [{"spool_id": spool(client)["id"], "grams": 5}], "failed": True}
    assert client.post("/api/prints", json=body).status_code == 400
    assert history(client)["prints"] == []


# ---------- Compter ----------

def test_figures_per_period_and_spool(client):
    a = spool(client, color="Noir", price_cents=2000)
    b = spool(client, color="Blanc", price_cents=1000)
    note(client, (a, 100), (b, 50))
    note(client, (a, 20), result="ratee")
    old = note(client, (b, 10), result="ratee")
    move(client, old, "2025-03-04")
    out = stats(client)
    assert out["reussie"] == {"count": 1, "grams": 150, "cost_cents": 250, "unknown_cost": False}
    assert out["ratee"] == {"count": 2, "grams": 30, "cost_cents": 50, "unknown_cost": False}
    assert [(x["spool_id"], figures(x["reussie"]), figures(x["ratee"])) for x in out["spools"]] == [
        (a["id"], (1, 100), (1, 20)), (b["id"], (1, 50), (1, 10))]
    assert out["spools"][0]["label"] == a["label"]
    year = stats(client, "?start=2025-01-01&end=2026-01-01")
    assert (figures(year["reussie"]), figures(year["ratee"])) == ((0, 0), (1, 10))
    assert stats(client, "?start=2025-03-04&end=2025-03-05")["ratee"]["count"] == 1
    assert stats(client, "?start=2025-03-05&end=2025-03-06")["ratee"]["count"] == 0


def test_spool_page_counts_its_own_grams(client):
    a, b = spool(client), spool(client, color="Blanc")
    first = note(client, (a, 100), (b, 50), name="Vase")
    second = note(client, (a, 20), result="ratee", name="Clip")
    out = of_spool(client, a)
    assert (figures(out["reussie"]), figures(out["ratee"])) == ((1, 100), (1, 20))
    assert [(p["id"], p["name"], p["result"], p["completed"], p["grams"]) for p in out["prints"]] == [
        (second, "Clip", "ratee", True, 20), (first, "Vase", "reussie", True, 100)]
    assert out["reussie"]["unknown_cost"] is True  # pas de prix
    assert figures(of_spool(client, b)["reussie"]) == (1, 50)
    assert client.get("/api/prints/by-spool/999").status_code == 404


def test_same_spool_twice_in_a_print_is_one_print(client):
    s = spool(client)
    note(client, (s, 10), (s, 5), result="ratee")
    out = of_spool(client, s)
    assert figures(out["ratee"]) == (1, 15)
    assert [p["grams"] for p in out["prints"]] == [15]


def test_print_counts_even_when_the_spool_had_nothing_left(client):
    s = spool(client)
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 0})
    note(client, (s, 30), result="ratee")  # restant noté trop bas : rien à retirer
    assert figures(stats(client)["ratee"]) == (1, 0)
    assert [(m["count"], m["failed"], m["unknown_cost"]) for m in history(client)["months"]] == [(1, 1, False)]


def test_quick_removal_and_ignored_print_do_not_count(client):
    s = spool(client)
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 900})
    i = note(client, (s, 30))
    client.post(f"/api/prints/{i}/undo")
    client.post(f"/api/prints/{i}/ignore")
    assert stats(client)["spools"] == []
    assert of_spool(client, s) == {**EMPTY, "prints": []}


def test_deleted_spool_keeps_its_figures(client):
    s = spool(client)
    note(client, (s, 30), result="ratee")
    client.delete(f"/api/spools/{s['id']}")
    out = stats(client)
    assert figures(out["ratee"]) == (1, 30) and out["ratee"]["unknown_cost"]
    assert [(x["spool_id"], x["label"]) for x in out["spools"]] == [(None, s["label"])]


def test_months_count_the_failed_ones(client):
    s = spool(client)
    note(client, (s, 30))
    note(client, (s, 10), result="ratee")
    [m] = history(client)["months"]
    assert (m["count"], m["failed"], m["grams"]) == (2, 1, 40)


def chart(client, query=""):
    return get(client, f"/api/stats/periods?start=2025-03-01&end=2025-05-01{query}")


def test_chart_shows_the_grams_of_each_month(client):
    a = spool(client, price_cents=2000)
    b = spool(client, color="Blanc", filament={"brand": "Azure Film", "material": "PETG"})  # sans prix
    for day, s, g, result in (("2025-03-04", a, 100, "ratee"), ("2025-03-31", b, 20, "ratee"), ("2025-04-01", a, 30, "ratee"),
                              ("2025-04-02", a, 50, "reussie"), ("2025-04-03", a, 7, "test"), ("2025-04-03", a, 8, "defauts")):
        move(client, note(client, (s, g), result=result), day)
    d = chart(client)
    assert [(r["key"], r["failed_g"], r["failed_cost_cents"]) for r in d["rows"]] == [("2025-03", 120, 200), ("2025-04", 30, 60)]
    assert [(r["success_g"], r["success_cost_cents"]) for r in d["rows"]] == [(0, 0), (50, 100)]  # ni le test, ni celle avec défauts
    assert (d["totals"]["failed_g"], d["totals"]["failed_cost_cents"]) == (150, 260)
    card = stats(client, "?start=2025-03-01&end=2025-05-01")["ratee"]
    assert (card["grams"], card["cost_cents"]) == (150, 260)  # les mêmes chiffres que la carte
    petg = next(m["id"] for m in get(client, "/api/materials") if m["name"] == "PETG")
    assert [r["failed_g"] for r in chart(client, f"&material_id={petg}")["rows"]] == [20, 0]


def test_chart_starts_early_enough_for_the_first_failed_print(client):
    s = spool(client)
    move(client, note(client, (s, 10), result="ratee"), "2026-10-04")  # avant l'achat noté
    assert get(client, "/api/stats/periods")["totals"]["failed_g"] == 10


def test_print_of_a_deleted_spool_does_not_stretch_the_chart(client):
    kept, gone = spool(client), spool(client, color="Blanc")
    for result in ("ratee", "reussie"):
        move(client, note(client, (gone, 10), result=result), "2022-10-04")
    client.delete(f"/api/spools/{gone['id']}")
    d = get(client, "/api/stats/periods")
    assert d["unit"] == "month" and d["rows"][0]["key"] == kept["purchase_date"][:7] and d["totals"]["failed_g"] == d["totals"]["success_g"] == 0


def test_tests_and_flawed_prints_are_counted_apart(client):
    s = spool(client, price_cents=2000)
    for result, g in (("reussie", 100), ("defauts", 30), ("ratee", 20), ("test", 10)):
        note(client, (s, g), result=result)
    for out in (stats(client), of_spool(client, s), stats(client)["spools"][0]):
        assert {k: (*figures(out[k]), out[k]["cost_cents"]) for k in EMPTY} == {
            "reussie": (1, 100, 200), "defauts": (1, 30, 60), "ratee": (1, 20, 40), "test": (1, 10, 20), **({"sans_reponse": (0, 0, 0)} if SCHEMA_VERSION >= 19 else {})}
    [m] = history(client)["months"]
    assert (m["count"], m["failed"], m["grams"]) == (4, 1, 160)


# ---------- Base ----------

def back_to(client, version):
    raw = connect(client.data_dir)
    raw.executescript("DROP TABLE IF EXISTS print_notes; DROP TABLE IF EXISTS unanswered_prints; DROP TABLE IF EXISTS seen_prints; DROP TABLE IF EXISTS print_line_settings; DROP TABLE IF EXISTS print_conditions; DROP TABLE print_results;" + (
        "CREATE TABLE failed_prints (print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE);" if version == 15 else "")
        + f"PRAGMA user_version = {version};")
    return raw


def test_migration_from_v14_keeps_prints(client):
    note(client, (spool(client), 30))
    back_to(client, 14).close()
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 16
    conn.close()
    assert figures(stats(client)["reussie"]) == (1, 30)


def test_migration_from_v15_keeps_failed_marks(client):
    s = spool(client)
    i = note(client, (s, 30))
    note(client, (s, 10))
    raw = back_to(client, 15)
    raw.execute("INSERT INTO failed_prints VALUES (?)", (i,))
    raw.commit()
    raw.close()
    out = stats(client)
    assert (figures(out["ratee"]), figures(out["reussie"])) == ((1, 30), (1, 10))


def old_backup(tables):
    """Sauvegarde de la 0.7.9 ou 0.7.10 : seules les ratées y sont notées."""
    tables["failed_prints"] = [{"print_id": r["print_id"]} for r in tables.pop("print_results")]


def test_backup_keeps_the_mark_and_older_ones_still_open(client):
    s = spool(client)
    i = note(client, (s, 30), result="test")
    restore(client)
    assert figures(stats(client)["test"]) == (1, 30)
    mark(client, i, "ratee")
    restore(client, old_backup)
    assert figures(stats(client)["ratee"]) == (1, 30)
    restore(client, lambda tables: tables.pop("print_results"))
    assert figures(stats(client)["reussie"]) == (1, 30)
