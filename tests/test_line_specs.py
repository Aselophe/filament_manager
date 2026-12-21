"""Fiche fabricant et réglages par gamme (marque + modèle + matière), repris par chaque couleur sauf ses
propres valeurs."""
import sqlite3
from pathlib import Path

from app.db import connect
from conftest import make_filament

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _nozzle(client, mounted=False):
    n = client.post("/api/nozzles", json={"brand": "Bambu", "type_id": 2, "diameter_mm": 0.4}).json()
    if mounted:
        client.post(f"/api/nozzles/{n['id']}/mount")
    return n


def _line(f):
    return {"brand_id": f["brand_id"], "material_id": f["material_id"], "model": f["model"]}


def test_spec_inherited_and_overridden_per_color(client):
    white = make_filament(client, color_name="Blanc", model="PETG HF", material="PETG")
    black = make_filament(client, color_name="Noir", model=" petg hf ", material="PETG")  # même gamme
    other = make_filament(client, color_name="Noir", model="PETG Basic", material="PETG")
    r = client.put("/api/lines/spec", json={**_line(white), "nozzle_min_c": 230, "nozzle_max_c": 260,
                                            "chamber_min_c": 30, "chamber_max_c": 40, "plate": "PEI texturé"})
    assert r.status_code == 200, r.text
    assert client.put(f"/api/filaments/{black['id']}/spec", json={"nozzle_max_c": 255}).status_code == 200
    b = client.get(f"/api/filaments/{black['id']}/spec").json()
    assert (b["effective"]["nozzle_min_c"], b["sources"]["nozzle_min_c"]) == (230, "gamme")
    assert (b["effective"]["nozzle_max_c"], b["sources"]["nozzle_max_c"]) == (255, "couleur")
    assert (b["effective"]["chamber_max_c"], b["effective"]["plate"]) == (40, "PEI texturé")
    assert b["gamme"]["nozzle_max_c"] == 260 and b["own"]["nozzle_min_c"] is None
    assert (b["line"]["brand"], b["line"]["model"], b["line"]["material"]) == ("Bambu Lab", "petg hf", "PETG")
    assert client.get(f"/api/filaments/{white['id']}/spec").json()["effective"]["nozzle_max_c"] == 260
    assert client.get(f"/api/filaments/{other['id']}/spec").json()["effective"]["nozzle_min_c"] is None
    # vider la valeur de la couleur : retour à la gamme
    client.put(f"/api/filaments/{black['id']}/spec", json={})
    assert client.get(f"/api/filaments/{black['id']}/spec").json()["sources"]["nozzle_max_c"] == "gamme"


def test_spec_validation(client):
    f = make_filament(client)
    bad = [{"nozzle_min_c": 260, "nozzle_max_c": 230}, {"fan_max_pct": 120},
           {"datasheet_url": "javascript:alert(1)"}, {"chamber_min_c": 50, "chamber_max_c": 40}]
    for body in bad:
        assert client.put(f"/api/filaments/{f['id']}/spec", json=body).status_code == 400, body
        assert client.put("/api/lines/spec", json={**_line(f), **body}).status_code == 400, body
    assert client.put(f"/api/filaments/{f['id']}/spec", json={"datasheet_url": "https://exemple.ch/fiche.pdf"}).status_code == 200


def test_nozzle_settings_inherited_with_sources(client):
    white = make_filament(client, color_name="Blanc", model="PETG HF", material="PETG")
    black = make_filament(client, color_name="Noir", model="PETG HF", material="PETG")
    n = _nozzle(client, mounted=True)
    r = client.put(f"/api/lines/settings/{n['id']}", json={**_line(white), "nozzle_temp_c": 250, "k_factor": 0.024,
                                                           "flow_ratio": 0.98, "max_volumetric_mm3_s": 18})
    assert r.status_code == 200, r.text
    client.put(f"/api/filaments/{black['id']}/settings/{n['id']}", json={"nozzle_temp_c": 255})
    s = client.get(f"/api/filaments/{black['id']}/settings").json()[0]
    assert (s["nozzle_temp_c"], s["sources"]["nozzle_temp_c"]) == (255, "couleur")
    assert (s["k_factor"], s["sources"]["k_factor"], s["flow_ratio"]) == (0.024, "gamme", 0.98)
    assert s["own"] is True and s["own_values"]["nozzle_temp_c"] == 255 and s["own_values"]["k_factor"] is None
    w = client.get(f"/api/filaments/{white['id']}/settings").json()[0]
    assert (w["nozzle_temp_c"], w["own"]) == (250, False)
    # accueil : réglages de la buse montée, gamme comprise
    spool = client.post("/api/spools", json={"filament_id": white["id"], "purchase_date": "2026-01-01",
                                             "location": "AMS1-1"}).json()
    slots = [x for sec in client.get("/api/dashboard").json()["groups"] for x in sec["slots"] if x.get("spool")]
    assert slots and slots[0]["spool"]["settings"]["nozzle_temp_c"] == 250, slots
    # suppression côté couleur : retour à la gamme ; côté gamme : plus rien
    assert client.delete(f"/api/filaments/{black['id']}/settings/{n['id']}").status_code == 200
    assert client.get(f"/api/filaments/{black['id']}/settings").json()[0]["nozzle_temp_c"] == 250
    assert client.delete(f"/api/lines/settings/{n['id']}", params=_line(white)).status_code == 200
    assert client.get(f"/api/filaments/{black['id']}/settings").json() == []
    assert client.put(f"/api/lines/settings/{n['id']}", json={**_line(white), "flow_ratio": 3}).status_code == 400
    del spool


def test_lines_list_and_detail(client):
    white = make_filament(client, color_name="Blanc", model="PETG HF", material="PETG")
    black = make_filament(client, color_name="Noir", model="PETG HF", material="PETG")
    make_filament(client, color_name="Rouge", brand="Polymaker", model="PolyTerra", material="PLA")
    client.put("/api/lines/spec", json={**_line(white), "bed_min_c": 70})
    client.put(f"/api/filaments/{black['id']}/spec", json={"bed_min_c": 75})
    lines = client.get("/api/lines").json()
    assert [(x["brand"], x["model"]) for x in lines] == [("Bambu Lab", "PETG HF"), ("Polymaker", "PolyTerra")]
    hf = lines[0]
    assert hf["spec_count"] == 1 and [c["color_name"] for c in hf["colors"]] == ["Blanc", "Noir"]
    assert [c["own_spec_count"] for c in hf["colors"]] == [0, 1]
    d = client.get("/api/lines/detail", params=_line(white)).json()
    assert d["spec"]["bed_min_c"] == 70 and d["brand"] == "Bambu Lab" and len(d["colors"]) == 2
    assert client.get("/api/lines/detail", params={**_line(white), "model": "Inconnu"}).status_code == 404
    assert client.put("/api/lines/spec", json={**_line(white), "model": "Inconnu", "bed_min_c": 1}).status_code == 404


def test_migrates_v7_to_v8_keeps_settings(tmp_path):
    raw = sqlite3.connect(tmp_path / "filaments.db")
    raw.executescript((FIXTURES / "schema_v7.sql").read_text(encoding="utf-8"))
    raw.execute("PRAGMA user_version = 7")
    raw.execute("INSERT INTO brands(name) VALUES ('B')")
    raw.execute("INSERT INTO filaments(brand_id, model, material_id, color_name) VALUES (1, 'M', 1, 'Rouge')")
    raw.execute("INSERT INTO nozzles(brand, type_id, diameter_mm) VALUES ('N', 1, 0.4)")
    raw.execute("INSERT INTO print_settings(filament_id, nozzle_id, nozzle_temp_c, k_factor) VALUES (1, 1, 215, 0.02)")
    raw.commit()
    raw.close()
    conn = connect(tmp_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 8
    row = conn.execute("SELECT * FROM print_settings").fetchone()
    assert (row["nozzle_temp_c"], row["k_factor"], row["flow_ratio"], row["max_volumetric_mm3_s"]) == (215, 0.02, None, None)
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"line_specs", "filament_specs", "line_print_settings"} <= names
    conn.close()


def test_line_grouping_matches_saved_values(client):
    """La liste groupe comme les valeurs enregistrées : majuscules sans accent confondues, accentuées non."""
    a = make_filament(client, color_name="Blanc", model="Élite", material="PETG")
    b = make_filament(client, color_name="Noir", model="élite", material="PETG")
    c = make_filament(client, color_name="Vert", model="ÉLITE", material="PETG")
    client.put("/api/lines/spec", json={**_line(a), "bed_min_c": 70})
    for f in (a, b, c):
        line = next(x for x in client.get("/api/lines").json() if any(col["id"] == f["id"] for col in x["colors"]))
        got = client.get(f"/api/filaments/{f['id']}/spec").json()["effective"]["bed_min_c"]
        assert (line["spec_count"] == 1) == (got == 70), (f["model"], line, got)


def test_validation_messages_in_french(client):
    f = make_filament(client)
    r = client.put(f"/api/filaments/{f['id']}/spec", json={"nozzle_min_c": 260, "nozzle_max_c": 230}).json()
    assert r["detail"] == "Température buse : le minimum dépasse le maximum"
    r = client.put(f"/api/filaments/{f['id']}/spec", json={"fan_max_pct": 120}).json()
    assert r["detail"] == "Champ « fan_max_pct » invalide : 100 au plus"
    r = client.put(f"/api/filaments/{f['id']}/spec", json={"density_g_cm3": 0}).json()
    assert r["detail"] == "Champ « density_g_cm3 » invalide : plus que 0 attendu"


def test_dashboard_slot_spec_and_reserve(client):
    f = make_filament(client, color_name="Blanc", model="PETG HF", material="PETG")
    other = make_filament(client, color_name="Noir", model="PETG HF", material="PETG")
    _nozzle(client, mounted=True)
    client.put("/api/lines/spec", json={**_line(f), "bed_min_c": 70, "bed_max_c": 80, "chamber_max_c": 40})
    client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "location": "AMS1-1"})
    for loc in ("STOCK", "STOCK", "COMMANDE"):
        client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "location": loc})
    client.post("/api/spools", json={"filament_id": other["id"], "purchase_date": "2026-01-01", "location": "STOCK"})
    slot = next(x for sec in client.get("/api/dashboard").json()["groups"] for x in sec["slots"] if x.get("spool"))
    s = slot["spool"]
    assert (s["spec"]["bed_min_c"], s["spec"]["bed_max_c"], s["spec"]["chamber_max_c"]) == (70, 80, 40)
    assert s["reserve"] == {"new": 2, "ordered": 1}


# ---------- Renommer une référence : les valeurs de gamme suivent ----------

def _edit(client, f, **changes):
    body = {k: f[k] for k in ("brand_id", "model", "material_id", "color_name", "color_hex", "translucent",
                              "diameter_mm", "nominal_net_g", "note")}
    r = client.put(f"/api/filaments/{f['id']}", json={**body, **changes})
    assert r.status_code == 200, r.text
    return r.json()


def _gamme_rows(client):
    conn = sqlite3.connect(client.data_dir / "filaments.db")
    try:
        specs = conn.execute("SELECT model, nozzle_min_c FROM line_specs ORDER BY model").fetchall()
        settings = conn.execute("SELECT model, nozzle_temp_c FROM line_print_settings ORDER BY model").fetchall()
        return specs, settings
    finally:
        conn.close()


def _set_line(client, f, n):
    assert client.put("/api/lines/spec", json={**_line(f), "nozzle_min_c": 230}).status_code == 200
    assert client.put(f"/api/lines/settings/{n['id']}", json={**_line(f), "nozzle_temp_c": 250}).status_code == 200


def test_rename_only_color_moves_gamme_values(client):
    f = make_filament(client, model="PETG Basic", material="PETG")
    n = _nozzle(client)
    _set_line(client, f, n)
    _edit(client, f, model="PETG Basic HF")
    s = client.get(f"/api/filaments/{f['id']}/spec").json()
    assert (s["effective"]["nozzle_min_c"], s["sources"]["nozzle_min_c"]) == (230, "gamme")
    st = client.get(f"/api/filaments/{f['id']}/settings").json()
    assert [(x["nozzle_temp_c"], x["sources"]["nozzle_temp_c"]) for x in st] == [(250, "gamme")]
    # plus rien ne reste rattaché à l'ancien nom
    assert _gamme_rows(client) == ([("PETG Basic HF", 230)], [("PETG Basic HF", 250)])


def test_rename_one_color_copies_and_keeps_old_gamme(client):
    white = make_filament(client, color_name="Blanc", model="PETG Basic", material="PETG")
    black = make_filament(client, color_name="Noir", model="PETG Basic", material="PETG")
    n = _nozzle(client)
    _set_line(client, white, n)
    _edit(client, black, model="PETG HF")
    for f in (white, black):
        assert client.get(f"/api/filaments/{f['id']}/spec").json()["effective"]["nozzle_min_c"] == 230
        assert client.get(f"/api/filaments/{f['id']}/settings").json()[0]["nozzle_temp_c"] == 250
    assert _gamme_rows(client) == ([("PETG Basic", 230), ("PETG HF", 230)], [("PETG Basic", 250), ("PETG HF", 250)])


def test_rename_into_existing_gamme_takes_its_values(client):
    old = make_filament(client, color_name="Blanc", model="PETG Basic", material="PETG")
    hf = make_filament(client, color_name="Noir", model="PETG HF", material="PETG")
    n = _nozzle(client)
    _set_line(client, old, n)
    assert client.put("/api/lines/spec", json={**_line(hf), "nozzle_min_c": 240}).status_code == 200
    _edit(client, old, model="petg hf")
    assert client.get(f"/api/filaments/{old['id']}/spec").json()["effective"]["nozzle_min_c"] == 240
    assert client.get(f"/api/filaments/{old['id']}/settings").json() == []
    # l'ancienne gamme n'a plus de référence : ses valeurs sont retirées
    assert _gamme_rows(client) == ([("PETG HF", 240)], [])


def test_change_brand_or_material_moves_values_too(client):
    f = make_filament(client, model="PETG Basic", material="PETG")
    n = _nozzle(client)
    _set_line(client, f, n)
    pla = {m["name"]: m["id"] for m in client.get("/api/materials").json()}["PLA"]
    _edit(client, f, material_id=pla)
    assert client.get(f"/api/filaments/{f['id']}/spec").json()["effective"]["nozzle_min_c"] == 230


def test_same_gamme_edit_keeps_values(client):
    f = make_filament(client, model="PETG Basic", material="PETG")
    n = _nozzle(client)
    _set_line(client, f, n)
    _edit(client, f, model=" petg basic ", color_name="Blanc")
    assert client.get(f"/api/filaments/{f['id']}/spec").json()["effective"]["nozzle_min_c"] == 230
    assert _gamme_rows(client) == ([("PETG Basic", 230)], [("PETG Basic", 250)])
