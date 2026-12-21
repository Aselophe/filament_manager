"""Emplacement « Commandé » : bobines achetées pas encore arrivées, hors du stock."""
import sqlite3

import pytest

from app.db import SCHEMA_VERSION, connect
from conftest import make_filament
from test_db import _old_db


def _order(client, supplier=None, date="2026-12-01", **fees):
    body = {"order_date": date, **fees}
    if supplier:
        body["supplier_id"] = client.post("/api/suppliers", json={"name": supplier}).json()["id"]
    return client.post("/api/orders", json=body).json()


def _spool(client, f, order=None, location="COMMANDE", price=2000):
    body = {"filament_id": f["id"], "purchase_date": "2026-12-01", "price_cents": price, "location": location}
    if order:
        body["order_id"] = order["id"]
    r = client.post("/api/spools", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_location_listed(client):
    locs = {l["code"]: l for l in client.get("/api/locations").json()}
    assert locs["COMMANDE"]["label"] == "Commandé"
    assert locs["COMMANDE"]["kind"] == "ordered"


def test_several_spools_and_state(client):
    f = make_filament(client, nominal_net_g=1000)
    a, b = _spool(client, f), _spool(client, f)
    assert (a["location"], a["status"], b["status"]) == ("COMMANDE", "commandee", "commandee")
    batch = client.post("/api/spools/batch", json={"quantity": 2, "spool": {
        "filament_id": f["id"], "purchase_date": "2026-12-01", "location": "COMMANDE"}})
    assert batch.status_code == 200, batch.text
    # liste par défaut et filtre de lieu
    assert len(client.get("/api/spools").json()) == 4
    assert len(client.get("/api/spools?location=COMMANDE").json()) == 4
    assert client.get("/api/spools?location=@stock").json() == []
    assert len(client.get("/api/spools?status=commandee").json()) == 4


def test_not_counted_in_stock(client):
    f = make_filament(client, nominal_net_g=1000)
    _spool(client, f, location="STOCK", price=1000)
    _spool(client, f, price=2000)
    d = client.get("/api/dashboard").json()
    assert d["stock_value_cents"] == 1000
    assert d["stock_value_new_cents"] == 1000
    assert [m["new_count"] for m in d["stock_by_material"]] == [1]
    assert d["stock_by_material"][0]["grams"] == 1000
    assert d["stock_value_by_brand"][0]["cents"] == 1000
    acc = client.get("/api/stats/summary").json()
    assert acc["stock_value_cents"] == 1000
    summary = next(s for s in client.get("/api/filaments/summary").json() if s["filament_id"] == f["id"])
    assert (summary["counts"]["neuve"], summary["counts"]["commandee"], summary["remaining_g"]) == (1, 1, 1000)
    client.post("/api/stock-alerts", json={"filament_id": f["id"], "unit": "neuves", "threshold": 2})
    alert = client.get("/api/stock-alerts").json()[0]
    assert (alert["current"], alert["triggered"]) == (1, True)


def test_dashboard_ordered_card(client):
    pla = make_filament(client, nominal_net_g=1000)
    petg = make_filament(client, material="PETG", color_name="Bleu", color_hex="#1565C0", nominal_net_g=1000)
    order = _order(client, supplier="Amazon", shipping_cents=300)
    _spool(client, pla, order, price=1000)
    _spool(client, pla, order, price=1000)
    _spool(client, petg, order, price=1000)
    _spool(client, pla, order, location="STOCK", price=1000)  # déjà rangée : pas en commande
    d = client.get("/api/dashboard").json()
    (o,) = d["ordered"]
    assert (o["order_id"], o["supplier"], o["order_date"], o["count"]) == (order["id"], "Amazon", "2026-12-01", 3)
    assert o["cents"] == 3000 + 225  # prix + quote-part des frais (300 répartis sur 4 bobines)
    lines = {l["label"]: l for l in o["lines"]}
    pla_line = next(l for l in o["lines"] if l["material"] == "PLA")
    assert (pla_line["count"], pla_line["cents"], pla_line["color_name"], pla_line["color_hex"]) == (
        2, 2150, "Rouge", "#D32F2F")
    assert len(lines) == 2


def test_ordered_without_order(client):
    f = make_filament(client)
    _spool(client, f)
    (o,) = client.get("/api/dashboard").json()["ordered"]
    assert (o["order_id"], o["supplier"], o["count"]) == (None, None, 1)


def test_no_reading_while_ordered(client):
    f = make_filament(client, nominal_net_g=1000)
    s = _spool(client, f)
    r = client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 500})
    assert r.status_code == 409 and "rangez-la d'abord" in r.json()["detail"]
    assert client.post(f"/api/spools/{s['id']}/finish").status_code == 409


def test_only_untouched_spool_goes_to_ordered(client):
    f = make_filament(client, nominal_net_g=1000)
    s = _spool(client, f, location="STOCK")
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 500})
    r = client.put(f"/api/spools/{s['id']}/location", json={"location": "COMMANDE"})
    assert r.status_code == 409
    fresh = _spool(client, f, location="STOCK")
    assert client.put(f"/api/spools/{fresh['id']}/location", json={"location": "COMMANDE"}).status_code == 200


def test_move_to_ams_receives_it(client):
    f = make_filament(client, nominal_net_g=1000)
    s = _spool(client, f)
    r = client.put(f"/api/spools/{s['id']}/location", json={"location": "AMS1-1"})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/spools/{s['id']}").json()["status"] == "neuve"


def test_receive_order(client):
    f = make_filament(client)
    order = _order(client)
    a, b = _spool(client, f, order), _spool(client, f, order)
    other = _spool(client, f)  # sans commande : ne bouge pas
    cave = client.post("/api/storage-locations", json={"name": "Cave"}).json()
    r = client.post(f"/api/orders/{order['id']}/receive", json={"location": f"STO-{cave['id']}"})
    assert r.status_code == 200, r.text
    assert r.json()["moved"] == 2
    assert {s["location"] for s in r.json()["order"]["spools"]} == {f"STO-{cave['id']}"}
    assert client.get(f"/api/spools/{other['id']}").json()["location"] == "COMMANDE"
    assert client.get(f"/api/spools/{a['id']}").json()["status"] == "neuve"
    assert b["id"]


def test_receive_order_refuses_printer(client):
    order = _order(client)
    for loc in ("AMS1-1", "COMMANDE", "NOPE"):
        r = client.post(f"/api/orders/{order['id']}/receive", json={"location": loc})
        assert r.status_code == 400, loc
    assert client.post("/api/orders/999/receive", json={"location": "STOCK"}).status_code == 404


def test_migrates_v5_to_v6(tmp_path):
    raw = _old_db(tmp_path, 5)
    raw.close()
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'spools_one_per_location'").fetchone()[0]
    assert "COMMANDE" in sql
    conn.close()


def test_backup_roundtrip_with_ordered(client):
    f = make_filament(client)
    _spool(client, f)
    archive = client.get("/api/backup")
    assert archive.status_code == 200
    r = client.post("/api/backup", files={"file": ("b.zip", archive.content, "application/zip")})
    assert r.status_code == 200, r.text
    assert client.get("/api/spools?location=COMMANDE").json()[0]["status"] == "commandee"


def test_storage_name_cannot_be_ordered_label(client):
    r = client.post("/api/storage-locations", json={"name": "commandé"})
    assert r.status_code == 409 and "Commandé" in r.json()["detail"]


def test_csv_export_with_ordered_spool(client):
    f = make_filament(client)
    _spool(client, f)
    r = client.get("/api/export/spools.csv")
    assert r.status_code == 200 and "commandée" in r.text


def test_ordered_small_spool_not_low(client):
    f = make_filament(client, nominal_net_g=100)  # sous le seuil bas par défaut
    s = _spool(client, f)
    assert "low" not in s


def test_duplicate_of_ordered_stays_ordered(client):
    f = make_filament(client)
    s = _spool(client, f)
    copy = client.post(f"/api/spools/{s['id']}/duplicate").json()
    assert client.get(f"/api/spools/{copy['id']}").json()["location"] == "COMMANDE"


def test_receive_part_of_one_reference(client):
    blanc = make_filament(client, color_name="Blanc", color_hex="#FFFFFF")
    noir = make_filament(client, color_name="Noir", color_hex="#000000")
    order = _order(client)
    blancs = [_spool(client, blanc, order)["id"] for _ in range(3)]
    other = _spool(client, noir, order)["id"]
    r = client.post("/api/spools/receive", json={"order_id": order["id"], "filament_id": blanc["id"],
                                                 "count": 2, "location": "STOCK"})
    assert r.status_code == 200, r.text
    assert r.json()["moved"] == 2
    loc = lambda i: client.get(f"/api/spools/{i}").json()["location"]
    assert [loc(i) for i in blancs] == ["STOCK", "STOCK", "COMMANDE"]  # les plus anciennes d'abord
    assert loc(other) == "COMMANDE"
    (o,) = client.get("/api/dashboard").json()["ordered"]
    assert sorted((l["color_name"], l["count"]) for l in o["lines"]) == [("Blanc", 1), ("Noir", 1)]


def test_receive_reference_without_order(client):
    f = make_filament(client)
    a = _spool(client, f)["id"]
    order = _order(client)
    in_order = _spool(client, f, order)["id"]
    r = client.post("/api/spools/receive", json={"order_id": None, "filament_id": f["id"], "location": "STOCK"})
    assert r.json()["moved"] == 1
    assert client.get(f"/api/spools/{a}").json()["location"] == "STOCK"
    assert client.get(f"/api/spools/{in_order}").json()["location"] == "COMMANDE"


def test_receive_too_many_or_bad_place(client):
    f = make_filament(client)
    order = _order(client)
    _spool(client, f, order)
    body = {"order_id": order["id"], "filament_id": f["id"], "location": "STOCK"}
    r = client.post("/api/spools/receive", json={**body, "count": 2})
    assert r.status_code == 400 and "1 bobine commandée" in r.json()["detail"]
    assert client.post("/api/spools/receive", json={**body, "count": 0}).status_code == 400
    assert client.post("/api/spools/receive", json={**body, "location": "AMS1-1"}).status_code == 400
