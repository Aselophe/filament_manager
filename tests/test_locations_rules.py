import io
import json
import zipfile

from conftest import make_filament


def _spool(client, location="STOCK", f=None):
    f = f or make_filament(client)
    return client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01",
                                            "location": location})


def _cave(client):
    return f"STO-{client.post('/api/storage-locations', json={'name': 'Cave'}).json()['id']}"


def test_unknown_location_refused(client):
    r = _spool(client, "AMS3-1")
    assert r.status_code == 400 and "Emplacement inconnu" in r.json()["detail"]
    sid = _spool(client).json()["id"]
    r = client.put(f"/api/spools/{sid}/location", json={"location": "STO-99"})
    assert r.status_code == 400


def test_storage_holds_many(client):
    cave = _cave(client)
    a, b = _spool(client, cave), _spool(client, cave)
    assert a.status_code == 200 and b.status_code == 200, (a.text, b.text)
    assert a.json()["location"] == b.json()["location"] == cave
    assert a.json()["moved_to_stock"] is None


def test_finished_leaves_its_place(client):
    cave = _cave(client)
    s = _spool(client, cave).json()["id"]
    client.post(f"/api/spools/{s}/remaining", json={"mode": "net", "value": 0})
    assert client.get(f"/api/spools/{s}").json()["location"] == "STOCK"  # plus rangée nulle part
    a = _spool(client, "AMS1-1").json()["id"]
    client.post(f"/api/spools/{a}/remaining", json={"mode": "net", "value": 0})
    assert client.get(f"/api/spools/{a}").json()["location"] == "STOCK"
    e = _spool(client, cave).json()["id"]
    client.post(f"/api/spools/{e}/exit", json={"type": "jetee"})
    assert client.get(f"/api/spools/{e}").json()["location"] == "STOCK"
    # une bobine terminée n'est plus rangée : ni emplacement de stock, ni AMS
    assert client.put(f"/api/spools/{a}/location", json={"location": cave}).status_code == 409
    assert client.put(f"/api/spools/{a}/location", json={"location": "AMS1-2"}).status_code == 409
    # une bobine sortie ne peut pas être déplacée
    assert client.put(f"/api/spools/{e}/location", json={"location": cave}).status_code == 409


def test_batch_into_storage(client):
    cave = _cave(client)
    f = make_filament(client)
    body = {"quantity": 3, "spool": {"filament_id": f["id"], "purchase_date": "2026-01-01", "location": cave}}
    r = client.post("/api/spools/batch", json=body)
    assert r.status_code == 200, r.text
    assert {s["location"] for s in r.json()["spools"]} == {cave}
    body["spool"]["location"] = "AMS1-1"
    r = client.post("/api/spools/batch", json=body)
    assert r.status_code == 400
    assert r.json()["detail"] == "Plusieurs bobines : choisissez Stock ou un emplacement de stock"


def test_list_filter_printer_and_stock(client):
    cave = _cave(client)
    f = make_filament(client)
    ids = {loc: _spool(client, loc, f).json()["id"] for loc in ("AMS1-1", "EXT", "STOCK", cave)}
    got = lambda loc: {s["id"] for s in client.get(f"/api/spools?location={loc}").json()}
    assert got("@printer") == {ids["AMS1-1"], ids["EXT"]}
    assert got("@stock") == {ids["STOCK"], ids[cave]}
    assert got(cave) == {ids[cave]}


def test_dashboard_groups(client):
    groups = client.get("/api/dashboard").json()["groups"]
    assert [g["title"] for g in groups] == ["AMS 1", "AMS 2", "Supports externes"]
    assert [s["label"] for s in groups[0]["slots"]] == ["AMS 1 · 1", "AMS 1 · 2", "AMS 1 · 3", "AMS 1 · 4"]
    for u in client.get("/api/ams-units").json():
        client.delete(f"/api/ams-units/{u['id']}")
    s = client.get("/api/settings").json()
    client.put("/api/settings", json={**s, "external_slots": 0})
    assert client.get("/api/dashboard").json()["groups"] == []


def test_csv_location_name(client):
    cave = _cave(client)
    _spool(client, cave)
    text = client.get("/api/export/spools.csv").content.decode("utf-8-sig")
    assert ";Cave;" in text


def _archive_from(client, mutate):
    src = zipfile.ZipFile(io.BytesIO(client.get("/api/backup").content))
    payload = json.loads(src.read("backup.json"))
    mutate(payload["tables"])
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name in src.namelist():
            if name != "backup.json":
                zf.writestr(name, src.read(name))
        zf.writestr("backup.json", json.dumps(payload))
    return client.post("/api/backup", files={"file": ("a.zip", out.getvalue(), "application/zip")})


def test_import_v2_archive_defaults(client):
    sid = _spool(client, "AMS2-3").json()["id"]

    def as_v2(tables):
        del tables["ams_units"], tables["storage_locations"]
        tables["settings"] = [r for r in tables["settings"] if r["key"] not in ("external_slots", "stock_name")]

    client.post("/api/ams-units", json={"name": "AMS HT", "slots": 1})  # remplacé par l'import
    r = _archive_from(client, as_v2)
    assert r.status_code == 200, r.text
    assert [u["name"] for u in client.get("/api/ams-units").json()] == ["AMS 1", "AMS 2"]
    assert client.get("/api/settings").json()["external_slots"] == 1
    assert client.get(f"/api/spools/{sid}").json()["location"] == "AMS2-3"


def test_import_archive_unknown_location_refused(client):
    _spool(client, "AMS2-3")

    def drop_unit_2(tables):
        tables["ams_units"] = [u for u in tables["ams_units"] if u["number"] != 2]

    r = _archive_from(client, drop_unit_2)
    assert r.status_code == 400 and r.json()["detail"] == "Archive non reconnue"


def test_list_filter_whole_ams_unit(client):
    f = make_filament(client)
    ids = {loc: _spool(client, loc, f).json()["id"] for loc in ("AMS1-1", "AMS1-4", "AMS2-1", "EXT", "STOCK")}
    got = lambda loc: {s["id"] for s in client.get(f"/api/spools?location={loc}").json()}
    assert got("@ams-1") == {ids["AMS1-1"], ids["AMS1-4"]}
    assert got("@ams-2") == {ids["AMS2-1"]}
    assert got("@ams-9") == set()  # AMS inexistant : aucune bobine


def test_list_filter_status_exit_types(client):
    f = make_filament(client)
    sid = lambda: _spool(client, "STOCK", f).json()["id"]
    neuve, finie, vendue, donnee, jetee = sid(), sid(), sid(), sid(), sid()
    client.post(f"/api/spools/{finie}/remaining", json={"mode": "net", "value": 0})
    client.post(f"/api/spools/{vendue}/exit", json={"type": "vendue", "sale_price_cents": 500})
    client.post(f"/api/spools/{donnee}/exit", json={"type": "donnee"})
    client.post(f"/api/spools/{jetee}/exit", json={"type": "jetee"})
    got = lambda st: {s["id"] for s in client.get(f"/api/spools?status={st}").json()}
    assert got("vendue") == {vendue}
    assert got("donnee") == {donnee}
    assert got("jetee") == {jetee}
    assert got("sortie") == {vendue, donnee, jetee}
    assert got("terminee") == {finie}
    assert got("@all") == {neuve, finie, vendue, donnee, jetee}
    assert got("") == {neuve}
