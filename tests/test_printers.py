"""Imprimantes déclarées (bêta) : avec ou sans AMS, une ou plusieurs ; places, accueil, sauvegarde."""
import io
import json
import sqlite3
import zipfile

import pytest

from conftest import ADDON_DIR, make_filament

if not (ADDON_DIR / "app" / "routers" / "printers.py").is_file():
    pytest.skip("module sans imprimantes déclarées", allow_module_level=True)


def printers(client):
    r = client.get("/api/printers")
    assert r.status_code == 200, r.text
    return r.json()


def add(client, name="Ender 3", **counts):
    r = client.post("/api/printers", json={"name": name, **counts})
    assert r.status_code == 200, r.text
    return r.json()


def labels(client, kinds=("ams", "external")):
    return {l["code"]: l["label"] for l in client.get("/api/locations").json() if l["kind"] in kinds}


def spool(client, location):
    f = make_filament(client)
    r = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01", "location": location})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def groups(client):
    return [(g["title"], [s["label"] for s in g["slots"]]) for g in client.get("/api/dashboard").json()["groups"]]


def test_existing_installation_is_one_printer_with_its_places(client):
    p, = printers(client)
    assert (p["name"], p["ams4"], p["ams1"], p["external"]) == ("Mon imprimante", 2, 0, 1)
    assert labels(client)["EXT"] == "Externe"


def test_printer_alone_without_ams_gives_its_name_to_its_place(client):
    p, = printers(client)
    r = client.put(f"/api/printers/{p['id']}", json={"name": "Ender 3", "ams4": 0, "ams1": 0, "external": 1})
    assert r.status_code == 200, r.text
    assert labels(client) == {"EXT": "Ender 3"}
    assert client.get("/api/ams-units").json() == []
    assert groups(client) == [("Sur l'imprimante", ["Ender 3"])]


def test_several_spools_directly_on_a_printer_without_ams(client):
    p, = printers(client)
    client.put(f"/api/printers/{p['id']}", json={"name": "MK4 MMU", "ams4": 0, "ams1": 0, "external": 5})
    assert list(labels(client).items())[0] == ("EXT", "MK4 MMU · 1") and labels(client)["EXT5"] == "MK4 MMU · 5"
    assert groups(client)[0][0] == "MK4 MMU"
    assert spool(client, "EXT5")


def test_second_printer_with_and_without_ams(client):
    first = printers(client)[0]
    client.put(f"/api/printers/{first['id']}", json={"name": "X2D"})
    ender = add(client)
    a1 = add(client, "A1", ams4=1, external=0)
    assert (ender["ams4"], ender["external"], a1["ams4"], a1["external"]) == (0, 1, 1, 0)
    assert labels(client)["EXT"] == "X2D · Externe" and labels(client)["EXT2"] == "Ender 3"
    assert "AMS3-4" in labels(client)
    assert groups(client) == [
        ("X2D · AMS 1", [f"AMS 1 · {k}" for k in range(1, 5)]), ("X2D · AMS 2", [f"AMS 2 · {k}" for k in range(1, 5)]),
        ("X2D · Externe", ["X2D · Externe"]), ("A1 · AMS 3", [f"AMS 3 · {k}" for k in range(1, 5)]),
        ("Sur l'imprimante", ["Ender 3"])]
    add(client, "Mini")
    assert groups(client)[-1] == ("Sur les imprimantes", ["Ender 3", "Mini"])


def test_reducing_or_removing_keeps_occupied_places(client):
    first = printers(client)[0]
    ender = add(client)
    on_ender, in_ams = spool(client, "EXT2"), spool(client, "AMS2-1")
    r = client.put(f"/api/printers/{ender['id']}", json={"name": "Ender 3", "external": 0})
    assert r.status_code == 409 and r.json()["detail"] == f"Impossible : 1 bobine dans Ender 3 (n° {on_ender})"
    assert client.delete(f"/api/printers/{ender['id']}").status_code == 409
    r = client.put(f"/api/printers/{first['id']}", json={"name": "X2D", "ams4": 1})
    assert r.status_code == 409 and f"n° {in_ams}" in r.json()["detail"]
    assert printers(client)[0]["name"] == "Mon imprimante"  # tout ou rien
    client.put(f"/api/spools/{on_ender}/location", json={"location": "STOCK"})
    assert client.delete(f"/api/printers/{ender['id']}").status_code == 200
    assert "EXT2" not in labels(client)


def test_last_printer_stays_and_names_are_unique(client):
    p, = printers(client)
    r = client.delete(f"/api/printers/{p['id']}")
    assert r.status_code == 409 and r.json()["detail"] == "Gardez au moins une imprimante"
    r = client.post("/api/printers", json={"name": "mon imprimante"})
    assert r.status_code == 409 and r.json()["detail"] == "L'imprimante « Mon imprimante » existe déjà"
    assert client.post("/api/printers", json={"name": "  "}).status_code == 400
    assert client.post("/api/printers", json={"name": "X", "external": 9}).status_code == 400


def test_ams_goes_to_the_chosen_printer_and_limit_is_per_printer(client):
    first = printers(client)[0]
    other = add(client, "A1", ams4=4, external=0)
    assert [p["ams4"] for p in printers(client)] == [2, 4]
    body = {"name": "Boîte", "slots": 4, "printer_id": other["id"]}
    r = client.post("/api/ams-units", json=body)
    assert r.status_code == 409 and r.json()["detail"] == "4 AMS à 4 places au maximum"
    unit = client.post("/api/ams-units", json={**body, "printer_id": first["id"]}).json()
    assert [p["ams4"] for p in printers(client)] == [3, 4]
    assert client.put(f"/api/ams-units/{unit['id']}", json=body).status_code == 409  # déplacé : même limite
    client.delete(f"/api/ams-units/{unit['id']}")
    assert [p["ams4"] for p in printers(client)] == [2, 4]


def test_holes_in_external_codes(client):
    ender, mini = add(client), add(client, "Mini")
    client.delete(f"/api/printers/{ender['id']}")
    sid = spool(client, "EXT3")
    assert labels(client)["EXT3"] == "Mini"
    assert labels(client).get("EXT2") is None
    add(client, "Neuve")
    assert labels(client)["EXT2"] == "Neuve"  # numéro libre repris
    assert client.get(f"/api/spools/{sid}").json()["location"] == "EXT3"


# ---------- Sauvegarde ----------

def restore(client, mutate):
    src = zipfile.ZipFile(io.BytesIO(client.get("/api/backup").content))
    payload = json.loads(src.read("backup.json"))
    mutate(payload["tables"])
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("backup.json", json.dumps(payload))
    r = client.post("/api/backup", files={"file": ("a.zip", out.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text


def without_printers(tables):
    del tables["printers"], tables["printer_places"]


def test_backup_brings_printers_back(client):
    add(client)
    before = printers(client)
    restore(client, lambda t: None)
    assert printers(client) == before


def test_archive_of_the_normal_module_keeps_matching_printers(client):
    client.put(f"/api/printers/{printers(client)[0]['id']}", json={"name": "X2D"})
    restore(client, without_printers)
    assert [(p["name"], p["ams4"], p["external"]) for p in printers(client)] == [("X2D", 2, 1)]


def test_archive_of_the_normal_module_with_other_places(client):
    add(client)
    add(client, "A1", ams4=1)

    def other(tables):
        without_printers(tables)
        tables["ams_units"] = tables["ams_units"][:1]
        next(r for r in tables["settings"] if r["key"] == "external_slots")["value"] = "2"
    restore(client, other)
    assert [(p["name"], p["ams4"], p["external"]) for p in printers(client)] == [("Mon imprimante", 1, 2)]


def test_normal_module_finds_its_external_places(client):
    """Le module normal, qui ignore les imprimantes, lit le nombre de supports externes dans les paramètres."""
    add(client)
    conn = sqlite3.connect(client.data_dir / "filaments.db")
    assert conn.execute("SELECT value FROM settings WHERE key = 'external_slots'").fetchone()[0] == "2"
    add(client, "Mini")
    assert conn.execute("SELECT value FROM settings WHERE key = 'external_slots'").fetchone()[0] == "2"  # son maximum
    conn.close()


def test_backup_can_go_to_the_normal_module_and_come_back(client):
    """Le module normal n'a que deux supports externes : au-delà, la bobine y arrive dans le stock ; la bêta la remet en place."""
    add(client)
    add(client, "Mini")
    second, third = spool(client, "EXT2"), spool(client, "EXT3")
    data = client.get("/api/backup").content
    payload = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("backup.json"))
    assert {s["id"]: s["location"] for s in payload["tables"]["spools"]} == {second: "EXT2", third: "STOCK"}
    where = lambda: [client.get(f"/api/spools/{i}").json()["location"] for i in (second, third)]
    restore(client, lambda t: None)
    assert where() == ["EXT2", "EXT3"]
    restore(client, without_printers)  # sans ces places : la bobine reste dans le stock
    assert where()[0] == "EXT2"
