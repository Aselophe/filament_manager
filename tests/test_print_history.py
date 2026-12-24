"""Historique des impressions : filtres, et changer la bobine d'une impression après coup."""
import pytest

from conftest import ADDON_DIR

if not (ADDON_DIR / "app" / "services" / "print_correct.py").is_file():
    pytest.skip("module sans correction de la bobine d'une impression", allow_module_level=True)

from app.db import connect  # noqa: E402
from test_failed_prints import mark, move, note  # noqa: E402
from test_prints import A2, apply, finished, follow, get, ha, history, prints, remaining, spool  # noqa: E402,F401 (fixtures)

PETG = {"material": "PETG", "model": "PETG HF"}


def names(client, query=""):
    return [p["name"] for p in get(client, f"/api/prints/history?{query}")["prints"]]


def line(client, print_id, n=0):
    return next(p for p in history(client)["prints"] if p["id"] == print_id)["lines"][n]


def change(client, print_id, to, n=0, also=()):
    return client.post(f"/api/prints/{print_id}/lines/{line(client, print_id, n)['id']}/spool", json={"spool_id": to["id"], "also": list(also)})


def changed(client, *a, **k):
    r = change(client, *a, **k)
    assert r.status_code == 200, r.text
    return {s["id"]: (s["before_g"], s["after_g"], s["since"]) for s in r.json()["spools"]}


def weigh(client, s, grams):
    assert client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": grams}).status_code == 200


def sql(client, query, *params):
    conn = connect(client.data_dir)
    out = conn.execute(query, params).fetchall()
    conn.commit()
    conn.close()
    return out


@pytest.fixture
def two(client):
    return spool(client), spool(client, color="Blanc")


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Une seconde de plus à chaque lecture de l'heure : ordre des relevés comme dans la vraie vie."""
    from datetime import datetime, timedelta
    from app.routers import _common, spools
    from app.services import print_log
    t = [datetime(2026, 12, 20, 10)]

    def now():
        t[0] += timedelta(seconds=1)
        return t[0].strftime("%Y-%m-%dT%H:%M:%S")
    for module in (_common, spools, print_log):
        monkeypatch.setattr(module, "now_at", now)


# ---------- Filtres ----------

def test_filters_combine_on_one_spool(client):
    black, white, petg = spool(client), spool(client, color="Blanc"), spool(client, filament=PETG)
    note(client, (black, 10), name="noir")
    note(client, (white, 20), (petg, 5), name="deux")
    note(client, (petg, 7), name="petg", result="ratee")
    pla, hf = black["material_id"], petg["material_id"]
    assert names(client) == ["petg", "deux", "noir"]
    assert names(client, f"material_id={pla}") == ["deux", "noir"]
    assert names(client, "color=%20NOIR") == ["petg", "deux", "noir"]
    assert names(client, f"material_id={pla}&color=noir") == ["noir"]  # « deux » a du PLA et du noir, pas du PLA noir
    assert names(client, f"filament_id={petg['filament_id']}") == ["petg", "deux"]
    assert names(client, "result=ratee") == ["petg"]
    assert names(client, f"result=reussie&material_id={hf}") == ["deux"]
    assert names(client, "color=Rose") == []
    note(client, (black, 3), name="essai", result="test")
    assert names(client, "result=test") == ["essai"] and names(client, "result=defauts") == []
    assert names(client, "result=reussie") == ["deux", "noir"]
    assert get(client, f"/api/prints/history?material_id={hf}")["figures"] | {"defauts": 0, "test": 0, "sans_reponse": 0} == {
        "reussie": {"count": 1, "grams": 5, "cost_cents": 0, "unknown_cost": True},
        "ratee": {"count": 1, "grams": 7, "cost_cents": 0, "unknown_cost": True}, "defauts": 0, "test": 0, "sans_reponse": 0}
    failed = get(client, "/api/prints/history?result=ratee")
    assert failed["found"] == 1
    assert failed["figures"] == history(client)["figures"]  # la part des ratées reste celle de l'ensemble
    assert sum(x["grams"] for x in failed["figures"].values()) == 45


def test_filters_offer_only_what_was_used(client, two):
    a, b = two
    note(client, (a, 10))
    ref, = history(client)["references"]
    assert (ref["filament_id"], ref["material"], ref["color_name"], ref["label"]) == (a["filament_id"], "PLA", "Noir", a["label"])
    assert (ref["color_hex"], ref["translucent"]) == (get(client, f"/api/filaments/{a['filament_id']}")["color_hex"], False)
    pid = note(client, (b, 10))
    client.post(f"/api/prints/{pid}/undo")  # à valider : pas encore dans l'historique
    assert len(history(client)["references"]) == 1


def test_filter_forgets_a_proposed_spool_not_used(client, follow):
    a, b = spool(client, "AMS1-2"), spool(client, "AMS1-4", "Blanc")
    finished(follow, 40, {A2: 32, "AMS 1 Tray 4": 8})
    apply(client, prints(client)[0]["id"], (a, 40))
    assert len(names(client, f"filament_id={a['filament_id']}")) == 1
    assert names(client, f"filament_id={b['filament_id']}") == []


def test_ignored_prints_have_no_result(client, follow):
    a = spool(client, "AMS1-2")
    finished(follow, 40, {A2: 40})
    client.post(f"/api/prints/{prints(client)[0]['id']}/ignore")
    assert len(names(client, f"filament_id={a['filament_id']}")) == 1
    assert names(client, "result=reussie") == names(client, "result=ratee") == []


def test_period(client, two, monkeypatch):
    from datetime import date
    from app.services import print_log
    wednesday = date(2026, 12, 23)
    assert [print_log.period_start(p, wednesday) for p in ("jour", "semaine", "mois", "annee", None)] == [
        "2026-12-23", "2026-12-21", "2026-12-01", "2026-01-01", None]
    assert print_log.period_start("semaine", date(2026, 12, 21)) == "2026-12-21"
    assert print_log.period_start("semaine", date(2027, 1, 1)) == "2026-12-28"
    a, b = two
    for name, day in (("avant", "2025-12-31"), ("janvier", "2026-01-01"), ("mois", "2026-12-20"), ("lundi", "2026-12-21"), ("jour", "2026-12-23")):
        move(client, note(client, (a, 10), name=name), day)
    start = print_log.period_start
    monkeypatch.setattr(print_log, "period_start", lambda period: start(period, wednesday))
    assert names(client, "period=jour") == ["jour"]
    assert names(client, "period=semaine") == ["jour", "lundi"]
    assert names(client, "period=mois") == ["jour", "lundi", "mois"]
    out = get(client, f"/api/prints/history?period=annee&filament_id={a['filament_id']}")
    assert (out["found"], out["figures"]["reussie"]["grams"]) == (4, 40)
    assert get(client, f"/api/prints/history?period=annee&filament_id={b['filament_id']}")["found"] == 0
    assert client.get("/api/prints/history?period=siecle").status_code in (400, 422)


def test_filtered_pages(client, two):
    a, b = two
    for i in range(3):
        note(client, (a, 1), name=f"a{i}")
        note(client, (b, 1), name=f"b{i}")
    query = f"/api/prints/history?limit=2&filament_id={a['filament_id']}"
    page = get(client, query)
    assert [p["name"] for p in page["prints"]] == ["a2", "a1"] and page["more"] and page["found"] == 3
    page = get(client, f"{query}&before={page['prints'][-1]['id']}")
    assert [p["name"] for p in page["prints"]] == ["a0"] and not page["more"]


# ---------- Changer la bobine ----------

def test_grams_move_to_the_other_spool(client, two):
    a, b = two
    pid = note(client, (a, 30), result="ratee")
    assert changed(client, pid, b) == {a["id"]: (970, 1000, None), b["id"]: (1000, 970, None)}
    assert (remaining(client, a), remaining(client, b)) == (1000, 970)
    p, = history(client)["prints"]
    assert (p["removed_g"], p["result"], p["can_undo"]) == (30, "ratee", True)
    assert (p["lines"][0]["spool_id"], p["lines"][0]["label"]) == (b["id"], b["label"])
    assert get(client, f"/api/spools/{a['id']}/events") == []
    event, = get(client, f"/api/spools/{b['id']}/events")
    assert event["at"] == p["ended_at"]  # la consommation reste au mois de l'impression
    assert get(client, f"/api/prints/by-spool/{a['id']}")["prints"] == []


def test_preview_changes_nothing(client, two):
    a, b = two
    pid = note(client, (a, 30))
    l = line(client, pid)
    out = get(client, f"/api/prints/{pid}/lines/{l['id']}/spool?spool_id={b['id']}")
    assert [(s["id"], s["before_g"], s["after_g"]) for s in out["spools"]] == [(a["id"], 970, 1000), (b["id"], 1000, 970)]
    assert (out["grams"], out["missing"]) == (30, 0)
    assert (remaining(client, a), remaining(client, b)) == (970, 1000)
    assert line(client, pid) == l


def test_later_prints_of_both_spools_follow(client, two):
    a, b = two
    pid = note(client, (a, 30))
    later = note(client, (a, 100), (b, 200))
    assert changed(client, pid, b) == {a["id"]: (870, 900, None), b["id"]: (800, 770, None)}
    assert [e["remaining_g"] for e in get(client, f"/api/spools/{b['id']}/events")] == [970, 770]
    # l'impression suivante peut toujours être annulée, puis celle-ci
    assert client.post(f"/api/prints/{later}/undo").status_code == 200
    assert (remaining(client, a), remaining(client, b)) == (1000, 970)
    assert client.post(f"/api/prints/{pid}/undo").status_code == 200
    assert remaining(client, b) == 1000
    assert not any(l["changed"] for p in prints(client) for l in p["lines"])


def test_there_and_back(client, two):
    a, b = two
    pid = note(client, (a, 30))
    note(client, (a, 100), (b, 200))
    changed(client, pid, b)
    changed(client, pid, a)
    assert (remaining(client, a), remaining(client, b)) == (870, 800)


def test_weight_noted_by_hand_since_stays_unless_asked(client, two):
    a, b = two
    pid = note(client, (a, 30))
    weigh(client, a, 900)
    weigh(client, b, 800)
    assert changed(client, pid, b) == {a["id"]: (900, 900, "notee"), b["id"]: (800, 800, "notee")}
    assert [e["remaining_g"] for e in get(client, f"/api/spools/{b['id']}/events")] == [970, 800]
    assert changed(client, pid, a, also=[a["id"]]) == {b["id"]: (800, 800, "notee"), a["id"]: (900, 870, "notee")}
    assert changed(client, pid, b, also=[a["id"], b["id"]]) == {a["id"]: (870, 900, "notee"), b["id"]: (800, 770, "notee")}


def test_prints_after_a_weighing_do_not_move(client, two):
    a, b = two
    pid = note(client, (a, 30))
    weigh(client, a, 900)
    note(client, (a, 100))
    assert changed(client, pid, b)[a["id"]] == (800, 800, "notee")


def test_finished_spools_stay_finished(client, two):
    a, b = two
    pid = note(client, (a, 30))
    for s in (a, b):
        client.post(f"/api/spools/{s['id']}/finish", json={})
    assert changed(client, pid, b, also=[a["id"], b["id"]]) == {a["id"]: (0, 0, "finie"), b["id"]: (0, 0, "finie")}
    assert {get(client, f"/api/spools/{s['id']}")["status"] for s in two} == {"terminee"}
    assert line(client, pid)["removed_g"] == 30


def test_not_enough_left_keeps_the_wanted_grams(client, two):
    a, b = two
    c = spool(client, color="Bleu")
    weigh(client, b, 20)
    pid = note(client, (a, 50))
    assert changed(client, pid, b) == {a["id"]: (950, 1000, None), b["id"]: (20, 0, None)}
    assert get(client, f"/api/spools/{b['id']}")["status"] == "entamee"  # à vérifier, pas terminée
    assert line(client, pid)["removed_g"] == 20
    assert changed(client, pid, c) == {b["id"]: (0, 20, None), c["id"]: (1000, 950, None)}


def test_removed_at_zero_then_given_to_the_right_spool(client, two):
    """Note sur A où il ne reste que 10 g : les 50 g demandés vont à B, et A n'est plus à 0 g."""
    a, b = two
    weigh(client, a, 10)
    pid = note(client, (a, 50))
    assert remaining(client, a) == 0
    assert changed(client, pid, b) == {a["id"]: (0, 10, None), b["id"]: (1000, 950, None)}


def test_later_print_never_goes_below_zero(client, two):
    a, b = two
    pid = note(client, (a, 50))
    note(client, (b, 980))
    assert changed(client, pid, b)[b["id"]] == (20, 0, None)
    assert get(client, f"/api/spools/{b['id']}")["status"] == "entamee"
    assert [e["remaining_g"] for e in get(client, f"/api/spools/{b['id']}/events")] == [950, 0]
    c = spool(client, color="Bleu")  # rien n'est perdu en changeant encore
    assert changed(client, pid, c) == {b["id"]: (0, 20, None), c["id"]: (1000, 950, None)}
    assert history(client)["prints"][0]["removed_g"] == 980


def test_missing_grams_are_told(client, two):
    a, b = two
    pid = note(client, (a, 50))
    note(client, (b, 980))
    l = line(client, pid)["id"]
    assert get(client, f"/api/prints/{pid}/lines/{l}/spool?spool_id={b['id']}")["missing"] == 30


def test_typed_weight_counts_not_the_proposal(client, follow):
    a, b = spool(client, "AMS1-2"), spool(client, color="Blanc")
    weigh(client, a, 30)
    finished(follow, 40, {A2: 40})
    pid = prints(client)[0]["id"]
    apply(client, pid, (a, 30))
    assert changed(client, pid, b) == {a["id"]: (0, 30, None), b["id"]: (1000, 970, None)}


def test_old_spool_ran_down_to_zero_then_everything_moves(client, two):
    """Bobine remplacée sans le dire : l'ancienne arrive à 0 g dans l'appli, les impressions suivantes n'en retirent plus rien."""
    a, b = two
    weigh(client, a, 50)
    first, short, nothing = note(client, (a, 30)), note(client, (a, 50)), note(client, (a, 40))
    assert [p["removed_g"] for p in history(client)["prints"]] == [0, 20, 30]
    # la première seule : les suivantes prennent ce qu'elles auraient pris
    assert changed(client, first, b) == {a["id"]: (0, 0, None), b["id"]: (1000, 970, None)}
    assert [p["removed_g"] for p in history(client)["prints"]] == [0, 50, 30]
    assert changed(client, short, b) == {a["id"]: (0, 10, None), b["id"]: (970, 920, None)}
    assert [p["removed_g"] for p in history(client)["prints"]] == [40, 50, 30]
    assert changed(client, nothing, b) == {a["id"]: (10, 50, None), b["id"]: (920, 880, None)}
    assert get(client, f"/api/spools/{a['id']}")["remaining_g"] == 50
    for pid in (nothing, short, first):
        assert client.post(f"/api/prints/{pid}/undo").status_code == 200
    assert (remaining(client, a), remaining(client, b)) == (50, 1000)


def test_print_that_removed_nothing_moves_too(client, two):
    a, b = two
    weigh(client, a, 10)
    note(client, (a, 10))
    pid = note(client, (a, 40))
    assert changed(client, pid, b) == {a["id"]: (0, 0, None), b["id"]: (1000, 960, None)}


def test_reading_deleted_but_still_counted_by_the_next(client, two):
    a, b = two
    pid = note(client, (a, 30))
    note(client, (a, 100))
    client.delete(f"/api/events/{get(client, '/api/spools/%d/events' % a['id'])[0]['id']}")
    assert changed(client, pid, b) == {a["id"]: (870, 900, None), b["id"]: (1000, 970, None)}


def test_reading_corrected_or_deleted_by_hand(client, two):
    a, b = two
    fixed, gone = note(client, (a, 30)), note(client, (b, 40))
    e, = get(client, f"/api/spools/{a['id']}/events")
    client.put(f"/api/events/{e['id']}", json={"at": e["at"], "remaining_g": 700})
    e, = get(client, f"/api/spools/{b['id']}/events")
    client.delete(f"/api/events/{e['id']}")
    c = spool(client, color="Bleu")
    assert changed(client, fixed, c) == {a["id"]: (700, 700, "notee"), c["id"]: (1000, 970, None)}
    assert changed(client, gone, c) == {b["id"]: (1000, 1000, None), c["id"]: (970, 930, None)}


def test_deleted_spool_can_be_replaced(client, two):
    a, b = two
    pid = note(client, (a, 30))
    client.delete(f"/api/spools/{a['id']}")
    assert changed(client, pid, b) == {b["id"]: (1000, 970, None)}


def test_refused(client, two, follow):
    a, b = two
    pid = note(client, (a, 30))
    assert change(client, pid, a).status_code == 400
    assert change(client, pid, {"id": 999}).status_code == 404
    assert client.post(f"/api/prints/{pid}/lines/999/spool", json={"spool_id": b["id"]}).status_code == 404
    other = line(client, note(client, (b, 5)))["id"]
    assert client.post(f"/api/prints/{pid}/lines/{other}/spool", json={"spool_id": b["id"]}).status_code == 404
    ordered = spool(client, "COMMANDE", "Vert")
    assert change(client, pid, ordered).status_code == 409
    empty = spool(client, color="Gris")
    client.post(f"/api/spools/{empty['id']}/finish", json={"at": "2026-12-01T10:00:00"})
    r = change(client, pid, empty)
    assert r.status_code == 409 and "0 g" in r.json()["detail"]
    client.post(f"/api/spools/{b['id']}/exit", json={"type": "vendue", "sale_price_cents": 500})
    assert change(client, pid, b).status_code == 409
    client.post(f"/api/spools/{a['id']}/exit", json={"type": "jetee"})
    r = change(client, pid, ordered)
    assert r.status_code == 409
    assert (remaining(client, a), remaining(client, b), remaining(client, empty)) == (970, 995, 0)
    client.post(f"/api/prints/{pid}/undo")


def test_only_prints_removed_from_stock(client, two):
    a, b = two
    pid = note(client, (a, 30))
    l = line(client, pid)["id"]
    client.post(f"/api/prints/{pid}/undo")
    assert client.post(f"/api/prints/{pid}/lines/{l}/spool", json={"spool_id": b["id"]}).status_code == 409


def test_one_spool_among_several(client, two):
    a, b = two
    c = spool(client, color="Bleu")
    pid = note(client, (a, 30), (b, 10))
    changed(client, pid, c, n=1)
    assert [remaining(client, s) for s in (a, b, c)] == [970, 1000, 990]
    changed(client, pid, a, n=1)  # la même bobine deux fois dans l'impression
    assert [remaining(client, s) for s in (a, b, c)] == [960, 1000, 1000]
    assert client.post(f"/api/prints/{pid}/undo").status_code == 200
    assert remaining(client, a) == 1000


def test_print_to_check_expects_the_new_weight(client, follow):
    """Une impression à valider sur la bobine corrigée n'est pas signalée comme pesée entre-temps."""
    a, b = spool(client, "AMS1-2"), spool(client, color="Blanc")
    pid = note(client, (b, 30))
    finished(follow, 40, {A2: 40})
    changed(client, pid, a)
    waiting, = prints(client)
    assert (waiting["lines"][0]["remaining_g"], waiting["lines"][0]["changed"]) == (970, False)
    changed(client, pid, b)
    waiting, = prints(client)
    assert (waiting["lines"][0]["remaining_g"], waiting["lines"][0]["changed"]) == (1000, False)


def test_costs_follow_the_spool(client):
    a, b = spool(client, price_cents=2000), spool(client, color="Blanc", price_cents=1000)
    pid = note(client, (a, 100))
    mark(client, pid, "ratee")
    changed(client, pid, b)
    out = get(client, "/api/stats/prints")
    assert (out["ratee"]["cost_cents"], [s["spool_id"] for s in out["spools"]]) == (100, [b["id"]])


def test_quick_minus_moves_and_still_warns_the_print_to_check(client, follow):
    a, b = spool(client, "AMS1-2"), spool(client, color="Blanc")
    finished(follow, 40, {A2: 40})
    pid = note(client, (b, 50), name=None)  # « −50 g »
    assert changed(client, pid, a) == {b["id"]: (950, 1000, None), a["id"]: (1000, 950, None)}
    assert prints(client)[0]["lines"][0]["changed"] is True  # peut-être la même impression
