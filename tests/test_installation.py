from conftest import ADDON_DIR, make_filament

BETA = ADDON_DIR.name == "filament_manager_beta"


def _codes(client):
    return [l["code"] for l in client.get("/api/locations").json()]


def _spool(client, location="STOCK"):
    f = make_filament(client)
    r = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "location": location})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_default_locations(client):
    locs = client.get("/api/locations").json()
    assert [l["code"] for l in locs] == ["AMS1-1", "AMS1-2", "AMS1-3", "AMS1-4",
                                        "AMS2-1", "AMS2-2", "AMS2-3", "AMS2-4", "EXT", "STOCK", "COMMANDE"]
    by = {l["code"]: l for l in locs}
    assert by["AMS1-2"]["label"] == "AMS 1 · 2" and by["AMS1-2"]["kind"] == "ams"
    assert by["EXT"]["label"] == "Externe" and by["EXT"]["kind"] == "external"
    assert by["STOCK"]["label"] == "Stock" and by["STOCK"]["kind"] == "stock"
    s = client.get("/api/settings").json()
    assert s["external_slots"] == 1 and s["stock_name"] == "Stock"


def test_storage_crud_and_rename(client):
    r = client.post("/api/storage-locations", json={"name": "Cave"})
    assert r.status_code == 200, r.text
    sto = r.json()
    code = f"STO-{sto['id']}"
    assert code in _codes(client)
    sid = _spool(client, code)
    client.put(f"/api/storage-locations/{sto['id']}", json={"name": "Cave — boîte sèche"})
    label = {l["code"]: l["label"] for l in client.get("/api/locations").json()}[code]
    assert label == "Cave — boîte sèche"
    assert client.get(f"/api/spools/{sid}").json()["location"] == code
    # ordre : Stock, emplacements par nom, puis Commandé
    client.post("/api/storage-locations", json={"name": "Bureau"})
    tail = [l["label"] for l in client.get("/api/locations").json()][-4:]
    assert tail == ["Stock", "Bureau", "Cave — boîte sèche", "Commandé"]


def test_remove_refused_when_used(client):
    units = {u["number"]: u for u in client.get("/api/ams-units").json()}
    a = _spool(client, "AMS2-3")
    r = client.delete(f"/api/ams-units/{units[2]['id']}")
    assert r.status_code == 409
    assert r.json()["detail"] == (
        f"Impossible : 1 bobine dans AMS 2 (n° {a})" if BETA else f"Impossible : 1 bobine(s) dans AMS 2 (n° {a})")
    _spool(client, "EXT")
    s = client.get("/api/settings").json()
    r = client.put("/api/settings", json={**s, "external_slots": 0})
    assert r.status_code == 409 and "Externe" in r.json()["detail"]
    cave = client.post("/api/storage-locations", json={"name": "Cave"}).json()
    _spool(client, f"STO-{cave['id']}")
    r = client.delete(f"/api/storage-locations/{cave['id']}")
    assert r.status_code == 409 and "Cave" in r.json()["detail"]
    # réduire une unité de 4 à 1 place alors que la place 3 est occupée
    r = client.put(f"/api/ams-units/{units[2]['id']}", json={"name": "AMS 2", "slots": 1})
    assert r.status_code == 409


def test_refusal_lists_at_most_ten(client):
    cave = client.post("/api/storage-locations", json={"name": "Cave"}).json()
    f = make_filament(client)
    r = client.post("/api/spools/batch", json={"quantity": 12, "spool": {
        "filament_id": f["id"], "purchase_date": "2026-01-01", "location": f"STO-{cave['id']}"}})
    assert r.status_code == 200, r.text
    detail = client.delete(f"/api/storage-locations/{cave['id']}").json()["detail"]
    assert detail.startswith(f"Impossible : 12 {'bobines' if BETA else 'bobine(s)'} dans Cave (n° ")
    assert detail.endswith(", …)")
    assert detail.count(",") == 10


def test_unit_number_reused(client):
    units = {u["number"]: u for u in client.get("/api/ams-units").json()}
    assert client.delete(f"/api/ams-units/{units[2]['id']}").status_code == 200
    assert "AMS2-1" not in _codes(client)
    r = client.post("/api/ams-units", json={"name": "AMS du haut", "slots": 4})
    assert r.status_code == 200, r.text
    assert r.json()["number"] == 2
    assert "AMS2-4" in _codes(client)


def test_ams_ht_single_slot(client):
    r = client.post("/api/ams-units", json={"name": "AMS HT", "slots": 1})
    assert r.json()["number"] == 3
    locs = {l["code"]: l for l in client.get("/api/locations").json()}
    assert "AMS3-1" in locs and "AMS3-2" not in locs
    assert locs["AMS3-1"]["label"] == "AMS HT"
    # ordre : unités 4 places, puis 1 place, puis externes
    assert _codes(client)[8:10] == ["AMS3-1", "EXT"]


def test_names_unique_casefold(client):
    client.post("/api/storage-locations", json={"name": "Cave"})
    assert client.post("/api/storage-locations", json={"name": "cave"}).status_code == 409
    assert client.post("/api/storage-locations", json={"name": "stock"}).status_code == 409
    assert client.post("/api/ams-units", json={"name": "ams 1", "slots": 4}).status_code == 409


def test_stock_rename_and_external_two(client):
    s = client.get("/api/settings").json()
    r = client.put("/api/settings", json={**s, "stock_name": "Atelier", "external_slots": 2})
    assert r.status_code == 200, r.text
    locs = {l["code"]: l["label"] for l in client.get("/api/locations").json()}
    assert locs["STOCK"] == "Atelier" and locs["EXT2"] == "Externe 2"
    assert client.put("/api/settings", json={**s, "external_slots": 3}).status_code == 400


def test_occupied_by(client):
    a = _spool(client, "AMS1-1")
    locs = {l["code"]: l for l in client.get("/api/locations").json()}
    assert locs["AMS1-1"]["occupied_by"] == a and locs["AMS1-2"]["occupied_by"] is None


def test_at_most_four_units_per_type(client):
    # 2 AMS à 4 places par défaut : 2 de plus, puis refus
    for name in ("AMS 3", "AMS 4"):
        assert client.post("/api/ams-units", json={"name": name, "slots": 4}).status_code == 200
    r = client.post("/api/ams-units", json={"name": "AMS 5", "slots": 4})
    assert r.status_code == 409 and r.json()["detail"] == "4 AMS à 4 places au maximum"
    # 4 AMS HT : acceptés, le 5e refusé
    ht = [client.post("/api/ams-units", json={"name": f"HT {i}", "slots": 1}).json() for i in range(4)]
    r = client.post("/api/ams-units", json={"name": "HT 5", "slots": 1})
    assert r.status_code == 409 and r.json()["detail"] == "4 AMS HT (1 place) au maximum"
    # passer un AMS HT à 4 places alors qu'il y en a déjà 4 : refusé ; garder 1 place : accepté
    r = client.put(f"/api/ams-units/{ht[0]['id']}", json={"name": "HT 0", "slots": 4})
    assert r.status_code == 409 and r.json()["detail"] == "4 AMS à 4 places au maximum"
    assert client.put(f"/api/ams-units/{ht[0]['id']}", json={"name": "HT zéro", "slots": 1}).status_code == 200
