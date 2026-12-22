import os

import pytest

from conftest import make_filament


def test_filament_translucent_roundtrip(client):
    f = make_filament(client, translucent=True)
    assert f["translucent"] is True
    got = client.get(f"/api/filaments/{f['id']}").json()
    assert got["translucent"] is True
    assert got["label"].endswith("translucide")
    body = {k: got[k] for k in ("brand_id", "model", "material_id", "color_name", "color_hex",
                                "diameter_mm", "nominal_net_g", "note", "barcodes")}
    r = client.put(f"/api/filaments/{f['id']}", json=body)
    assert r.status_code == 200
    assert r.json()["translucent"] is False
    assert not r.json()["label"].endswith("translucide")


def test_colors_distinct_casefold(client):
    make_filament(client, "Rouge", "#D32F2F")
    make_filament(client, "rouge ", "#C62828", model="PLA Matte")
    make_filament(client, "Rouge", "#E53935", model="PLA Silk", translucent=True)
    colors = client.get("/api/colors").json()
    assert len(colors) == 2
    assert {"name": "rouge", "hex": "#C62828", "translucent": False} in colors
    assert {"name": "Rouge", "hex": "#E53935", "translucent": True} in colors


def _spool(client, filament_id, **extra):
    r = client.post("/api/spools", json={"filament_id": filament_id, "purchase_date": "2026-01-01",
                                         "initial_net_g": 1000, **extra})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_filament_summary_counts(client):
    f = make_filament(client)
    other = make_filament(client, "Noir", "#000000")
    _spool(client, f["id"])  # neuve
    s = _spool(client, f["id"])
    client.post(f"/api/spools/{s}/remaining", json={"mode": "net", "value": 400})
    s = _spool(client, f["id"])
    client.post(f"/api/spools/{s}/remaining", json={"mode": "net", "value": 0})
    for kind in ("vendue", "donnee", "jetee"):
        s = _spool(client, f["id"])
        r = client.post(f"/api/spools/{s}/exit", json={"type": kind, "sale_price_cents": 500 if kind == "vendue" else None})
        assert r.status_code == 200, r.text
    summary = {x["filament_id"]: x for x in client.get("/api/filaments/summary").json()}
    a = summary[f["id"]]
    assert a["counts"] == {"commandee": 0, "neuve": 1, "entamee": 1, "terminee": 1, "vendue": 1, "donnee": 1, "jetee": 1}
    assert a["remaining_g"] == 1400
    assert a["brand"] == "Bambu Lab" and a["material"] == "PLA" and a["model"] == "PLA Basic"
    assert a["color_name"] == "Rouge" and a["translucent"] is False
    b = summary[other["id"]]
    assert b["counts"] == {k: 0 for k in a["counts"]}
    assert b["remaining_g"] == 0


def test_spool_exposes_translucent(client):
    f = make_filament(client, translucent=True)
    sid = _spool(client, f["id"])
    s = client.get(f"/api/spools/{sid}").json()
    assert s["translucent"] is True and s["label"].endswith("translucide")
    assert s["model"] == "PLA Basic" and s["color_name"] == "Rouge"


def test_order_and_stats_labels_show_translucent(client):
    f = make_filament(client, translucent=True)
    order = client.post("/api/orders", json={"order_date": "2026-01-01"})
    assert order.status_code == 200, order.text
    sid = _spool(client, f["id"], order_id=order.json()["id"])
    got = client.get(f"/api/orders/{order.json()['id']}").json()
    assert got["spools"][0]["label"].endswith("translucide")
    assert client.post(f"/api/spools/{sid}/exit", json={"type": "jetee"}).status_code == 200
    exits = client.get("/api/stats/exits").json()
    assert exits and all(e["label"].endswith("translucide") for e in exits)


def test_spools_csv_has_conditionnement(client):
    import csv
    import io
    f = make_filament(client)
    for support in ("personnel", "marque", None):
        _spool(client, f["id"], support=support)
    text = client.get("/api/export/spools.csv").content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    col = next(i for i, name in enumerate(rows[0]) if name in ("Type de bobine", "Conditionnement"))  # bêta, normal
    assert rows[0][col - 1] == "Poids initial (g)"
    assert [r[col] for r in rows[1:]] == ["Recharge", "Livrée avec sa bobine", ""]


def test_reference_review(client):
    """Avis sur une référence : note 1 à 10, commentaire, statut (ok, plus livrable, bloquée, pas compatible)."""
    from conftest import make_filament
    f = make_filament(client)
    if "usage_status" not in f:
        pytest.skip("avis absent de ce module")
    assert (f["rating"], f["review"], f["usage_status"]) == (None, None, "ok")
    r = client.put(f"/api/filaments/{f['id']}/review", json={"rating": 8, "review": "  Très propre  ", "usage_status": "bloquee"})
    assert r.status_code == 200, r.text
    assert (r.json()["rating"], r.json()["review"], r.json()["usage_status"]) == (8, "Très propre", "bloquee")
    summary = next(x for x in client.get("/api/filaments/summary").json() if x["filament_id"] == f["id"])
    assert (summary["rating"], summary["usage_status"]) == (8, "bloquee")
    assert client.put(f"/api/filaments/{f['id']}/review", json={"rating": 11}).status_code == 400
    assert client.put(f"/api/filaments/{f['id']}/review", json={"usage_status": "autre"}).status_code == 400
    # modifier la fiche de la référence ne touche pas à l'avis
    body = {k: f[k] for k in ("brand_id", "model", "material_id", "color_name", "color_hex", "translucent",
                              "diameter_mm", "nominal_net_g", "note", "barcodes")}
    assert client.put(f"/api/filaments/{f['id']}", json=body).json()["usage_status"] == "bloquee"


@pytest.mark.parametrize("model", ["", "  "])
def test_reference_without_model(client, model):
    """Certains filaments n'ont pas de nom de modèle (« Bambu Lab ASA ») : la matière suffit."""
    if "beta" not in os.environ.get("ADDON", ""):
        pytest.skip("modèle obligatoire dans ce module")
    named = make_filament(client, "Noir", model="ASA Aero", material="ASA")
    f = make_filament(client, "Noir", model=model, material="ASA")
    assert (f["model"], f["label"]) == ("", "Bambu Lab ASA Noir")
    # sa gamme : marque + matière, distincte de celle du modèle « ASA Aero »
    key = {"brand_id": f["brand_id"], "material_id": f["material_id"], "model": ""}
    assert client.put("/api/lines/spec", json={**key, "nozzle_min_c": 240}).status_code == 200
    detail = client.get("/api/lines/detail", params=key)
    assert detail.status_code == 200, detail.text
    assert [c["id"] for c in detail.json()["colors"]] == [f["id"]]
    assert client.get(f"/api/filaments/{f['id']}/spec").json()["effective"]["nozzle_min_c"] == 240
    assert client.get(f"/api/filaments/{named['id']}/spec").json()["effective"]["nozzle_min_c"] is None
    # bobine, recherche
    spool = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-22"})
    assert spool.status_code == 200, spool.text
    assert client.get("/api/spools").json()[0]["label"] == "Bambu Lab ASA Noir"
    assert f["id"] in [x["id"] for x in client.get("/api/filaments", params={"q": "bambu asa"}).json()]


def test_reference_model_can_be_removed(client):
    if "beta" not in os.environ.get("ADDON", ""):
        pytest.skip("modèle obligatoire dans ce module")
    f = make_filament(client, "Noir", model="ASA Basic", material="ASA")
    key = {"brand_id": f["brand_id"], "material_id": f["material_id"]}
    client.put("/api/lines/spec", json={**key, "model": "ASA Basic", "nozzle_min_c": 240})
    r = client.put(f"/api/filaments/{f['id']}", json={**key, "model": "", "color_name": "Noir"})
    assert r.status_code == 200, r.text
    assert r.json()["label"] == "Bambu Lab ASA Noir"
    # les réglages de la gamme suivent la référence
    assert client.get(f"/api/filaments/{f['id']}/spec").json()["effective"]["nozzle_min_c"] == 240


def test_references_without_model_sorted_by_displayed_name(client):
    if "beta" not in os.environ.get("ADDON", ""):
        pytest.skip("modèle obligatoire dans ce module")
    for model, material in (("PLA Basic", "PLA"), ("", "PETG"), ("ABS-GF", "ABS"), ("", "ASA")):
        make_filament(client, "Noir", model=model, material=material)
    assert [x["model"] or x["material"] for x in client.get("/api/lines").json()] == ["ABS-GF", "ASA", "PETG", "PLA Basic"]
    assert [f["label"] for f in client.get("/api/filaments").json()] == [
        "Bambu Lab ABS-GF Noir", "Bambu Lab ASA Noir", "Bambu Lab PETG Noir", "Bambu Lab PLA Basic Noir"]


def test_update_without_model_field_refused(client):
    """Champ oublié par un appel : refusé, plutôt que d'effacer le modèle en silence."""
    f = make_filament(client)
    r = client.put(f"/api/filaments/{f['id']}", json={"brand_id": f["brand_id"], "material_id": f["material_id"],
                                                      "color_name": "Rouge"})
    assert r.status_code in (400, 422)
    assert client.get(f"/api/filaments/{f['id']}").json()["model"] == "PLA Basic"


@pytest.mark.parametrize("name, shown", [("Translucide", "Translucide"), ("bleu translucide", "bleu translucide"),
                                         ("Translucent Red", "Translucent Red"), ("Transparent", "Transparent"), ("Bleu", "Bleu translucide")])
def test_translucent_not_repeated_in_label(client, name, shown):
    if "beta" not in os.environ.get("ADDON", ""):
        pytest.skip("absent de ce module")
    f = make_filament(client, name, brand="PolyLite", model="", material="PC", translucent=True)
    assert f["label"] == f"PolyLite PC {shown}"
