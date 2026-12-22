"""Bobine terminée : plus dans un lieu ; le filtre Lieu ne montre que les bobines présentes."""
import io
import json
import zipfile

from conftest import beta_only, make_filament


def test_location_filter_only_present_spools(client):
    f = make_filament(client, nominal_net_g=1000)
    mk = lambda: client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01"}).json()["id"]
    present, done, sold = mk(), mk(), mk()
    client.post(f"/api/spools/{done}/finish")
    client.post(f"/api/spools/{sold}/exit", json={"type": "donnee"})
    for loc in ("STOCK", "@stock"):
        ids = [s["id"] for s in client.get(f"/api/spools?location={loc}&status=@all").json()]
        assert ids == [present], loc
    # sans filtre de lieu, l'état « Toutes » les montre toutes
    assert len(client.get("/api/spools?status=@all").json()) == 3
    assert [s["id"] for s in client.get("/api/spools?status=terminee").json()] == [done]


def test_finished_spool_leaves_storage_so_it_can_be_deleted(client):
    f = make_filament(client, nominal_net_g=1000)
    cave = client.post("/api/storage-locations", json={"name": "Cave"}).json()
    code = f"STO-{cave['id']}"
    sid = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01",
                                           "location": code}).json()["id"]
    client.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": 0})
    assert client.get(f"/api/spools/{sid}").json()["location"] == "STOCK"
    assert client.delete(f"/api/storage-locations/{cave['id']}").status_code == 200


def test_migration_v7_moves_existing_finished_spools(tmp_path):
    from app.db import connect
    from test_db import _old_db
    raw = _old_db(tmp_path, 6)
    raw.execute("INSERT INTO brands(id, name) VALUES (90, 'B')")
    raw.execute("INSERT INTO filaments(id, brand_id, model, material_id, color_name, color_hex, nominal_net_g)"
                " VALUES (90, 90, 'M', 1, 'Rouge', '#FF0000', 1000)")
    raw.execute("INSERT INTO storage_locations(id, name) VALUES (5, 'Cave')")
    for sid in (1, 2):
        raw.execute("INSERT INTO spools(id, filament_id, purchase_date, initial_net_g, location, created_at)"
                    " VALUES (?, 90, '2026-01-01', 1000, 'STO-5', '2026-01-01T12:00:00')", (sid,))
    raw.execute("INSERT INTO remaining_events(spool_id, at, remaining_g) VALUES (1, '2026-02-01T12:00:00', 0)")
    raw.execute("INSERT INTO remaining_events(spool_id, at, remaining_g) VALUES (2, '2026-02-01T12:00:00', 300)")
    raw.commit()
    raw.close()
    conn = connect(tmp_path)
    locs = dict(conn.execute("SELECT id, location FROM spools").fetchall())
    assert locs == {1: "STOCK", 2: "STO-5"}
    conn.close()


@beta_only
def test_restoring_an_old_backup_moves_finished_spools(client):
    """Comme dans une sauvegarde d'avant la version 7 : une bobine terminée est encore dans l'AMS ; elle ne doit pas bloquer la place."""
    f = make_filament(client, nominal_net_g=1000)
    mk = lambda loc: client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01",
                                                      "location": loc}).json()["id"]
    done, started = mk("STOCK"), mk("AMS1-2")
    client.post(f"/api/spools/{done}/finish")
    client.post(f"/api/spools/{started}/remaining", json={"mode": "net", "value": 300})
    with zipfile.ZipFile(io.BytesIO(client.get("/api/backup").content)) as zf:
        payload = json.loads(zf.read("backup.json"))
    next(s for s in payload["tables"]["spools"] if s["id"] == done)["location"] = "AMS1-1"
    old = io.BytesIO()
    with zipfile.ZipFile(old, "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    assert client.post("/api/backup", files={"file": ("a.zip", old.getvalue())}).status_code == 200
    assert client.get(f"/api/spools/{done}").json()["location"] == "STOCK"
    assert client.get(f"/api/spools/{started}").json()["location"] == "AMS1-2"
