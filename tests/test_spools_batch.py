from conftest import make_filament


def _batch(client, quantity, price_mode="unit", **spool):
    return client.post("/api/spools/batch", json={"quantity": quantity, "price_mode": price_mode,
                                                  "spool": {"purchase_date": "2026-12-13", **spool}})


def _all(client):
    return client.get("/api/spools?include_finished=1").json()


def test_batch_unit_price(client):
    f = make_filament(client)
    order = client.post("/api/orders", json={"order_date": "2026-12-13"}).json()
    r = _batch(client, 4, "unit", filament_id=f["id"], order_id=order["id"], price_cents=6000)
    assert r.status_code == 200, r.text
    spools = r.json()["spools"]
    assert len(spools) == 4
    assert all(s["price_cents"] == 6000 and s["order_id"] == order["id"] and s["location"] == "STOCK" for s in spools)
    assert len(_all(client)) == 4


def test_batch_lot_price_split(client):
    f = make_filament(client)
    r = _batch(client, 3, "lot", filament_id=f["id"], price_cents=5000)
    assert r.status_code == 200, r.text
    assert [s["price_cents"] for s in sorted(r.json()["spools"], key=lambda s: s["id"])] == [1667, 1667, 1666]


def test_batch_lot_price_tiny(client):
    f = make_filament(client)
    r = _batch(client, 3, "lot", filament_id=f["id"], price_cents=2)
    assert [s["price_cents"] for s in r.json()["spools"]] == [1, 1, 0]


def test_batch_lot_no_price(client):
    f = make_filament(client)
    r = _batch(client, 2, "lot", filament_id=f["id"])
    assert [s["price_cents"] for s in r.json()["spools"]] == [None, None]


def test_batch_invalid_creates_nothing(client):
    assert _batch(client, 3, filament_id=999).status_code == 400
    f = make_filament(client)
    assert _batch(client, 3, filament_id=f["id"], order_id=999).status_code == 400
    assert _all(client) == []


def test_batch_refuses_ams_location(client):
    f = make_filament(client)
    r = _batch(client, 2, filament_id=f["id"], location="AMS1-1")
    assert r.status_code == 400
    assert "Stock" in r.json()["detail"]
    assert _all(client) == []


def test_batch_single_may_go_to_ams(client):
    f = make_filament(client)
    r = _batch(client, 1, filament_id=f["id"], location="AMS1-1")
    assert r.status_code == 200, r.text
    assert r.json()["spools"][0]["location"] == "AMS1-1"


def test_batch_bounds(client):
    f = make_filament(client)
    assert _batch(client, 0, filament_id=f["id"]).status_code == 400
    assert _batch(client, 51, filament_id=f["id"]).status_code == 400
    assert _batch(client, 2, "x", filament_id=f["id"]).status_code == 400


def test_batch_fees_share(client):
    f = make_filament(client)
    order = client.post("/api/orders", json={"order_date": "2026-12-13", "shipping_cents": 300}).json()
    _batch(client, 3, "lot", filament_id=f["id"], order_id=order["id"], price_cents=3000)
    got = client.get(f"/api/orders/{order['id']}").json()
    assert [s["fee_share_cents"] for s in got["spools"]] == [100, 100, 100]
