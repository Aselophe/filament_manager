from conftest import make_filament


def _spool(client, filament_id, date, price=None, grams=1000):
    r = client.post("/api/spools", json={"filament_id": filament_id, "purchase_date": date,
                                         "price_cents": price, "initial_net_g": grams})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_exit_cost_is_own_spool_cost(client):
    f = make_filament(client, "Noir", "#000000")
    _spool(client, f["id"], "2026-10-15")  # plus ancienne, sans prix
    b = _spool(client, f["id"], "2026-12-13", 864)
    assert client.get(f"/api/spools/{b}/exit-preview").json()["exit_cost_cents"] == 864
    r = client.post(f"/api/spools/{b}/exit", json={"type": "vendue", "sale_price_cents": 1100})
    assert r.status_code == 200, r.text
    [e] = client.get("/api/stats/exits").json()
    assert e["exit_cost_cents"] == 864
    assert e["result_cents"] == 236


def _two_spools_and_reading(client):
    f = make_filament(client, "Noir", "#000000")
    _spool(client, f["id"], "2026-10-15", 1000)
    b = _spool(client, f["id"], "2026-12-13", 2000)
    r = client.post(f"/api/spools/{b}/remaining", json={"mode": "net", "value": 800})
    assert r.status_code == 200, r.text


def test_consumption_cost_is_own_spool_cost(client):
    _two_spools_and_reading(client)
    assert client.get("/api/stats/summary").json()["consumed_cost_cents"] == 400


def test_stock_value_per_spool(client):
    _two_spools_and_reading(client)
    assert client.get("/api/stats/summary").json()["stock_value_cents"] == 1000 + 1600


def test_settings_without_group_by_color(client):
    assert "group_by_color" not in client.get("/api/settings").json()
    r = client.put("/api/settings", json={"low_threshold_g": 50, "group_by_color": True})
    assert r.status_code == 200, r.text
    assert "low_threshold_g" not in r.json() and "group_by_color" not in r.json()  # acceptés, sans effet
