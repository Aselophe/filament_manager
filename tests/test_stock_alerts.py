"""Alertes de stock (« À racheter ») : par matière ou référence, en grammes ou en bobines neuves."""
import io
import json
import zipfile

from conftest import make_filament


def _spool(client, f, remaining=None, exit_type=None):
    sid = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01"}).json()["id"]
    if remaining is not None:
        client.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": remaining})
    if exit_type:
        body = {"type": exit_type, **({"sale_price_cents": 500} if exit_type == "vendue" else {})}
        assert client.post(f"/api/spools/{sid}/exit", json=body).status_code == 200
    return sid


def _material_id(client, name="PLA"):
    return next(m["id"] for m in client.get("/api/materials").json() if m["name"] == name)


def _alert(client, **body):
    return client.post("/api/stock-alerts", json=body)


def test_counting_rules(client):
    bambu = make_filament(client, nominal_net_g=1000)
    elegoo = make_filament(client, brand="Elegoo", model="PLA+", nominal_net_g=1000)
    _spool(client, bambu)                       # neuve 1000 g
    _spool(client, elegoo, remaining=400)       # entamée 400 g (autre marque, même matière)
    _spool(client, bambu, remaining=0)          # terminée : ne compte pas
    _spool(client, elegoo, exit_type="vendue")  # sortie : ne compte pas
    pla = _material_id(client)

    g = _alert(client, material_id=pla, unit="g", threshold=2000).json()
    assert (g["target_label"], g["current"], g["triggered"]) == ("PLA (toutes marques)", 1400, True)
    client.delete(f"/api/stock-alerts/{g['id']}")
    n = _alert(client, material_id=pla, unit="neuves", threshold=3).json()
    assert (n["current"], n["triggered"]) == (1, True)  # l'entamée n'est pas neuve

    ref = _alert(client, filament_id=bambu["id"], unit="neuves", threshold=1).json()
    assert ref["target_label"] == bambu["label"]
    assert (ref["current"], ref["triggered"]) == (1, False)  # exactement au seuil : pas d'alerte
    ref_g = client.put(f"/api/stock-alerts/{ref['id']}",
                       json={"filament_id": bambu["id"], "unit": "g", "threshold": 1001}).json()
    assert (ref_g["unit"], ref_g["current"], ref_g["triggered"]) == ("g", 1000, True)


def test_crud_and_errors(client):
    f = make_filament(client)
    pla = _material_id(client)
    assert _alert(client, material_id=pla, unit="neuves", threshold=2).status_code == 200
    r = _alert(client, material_id=pla, unit="g", threshold=500)
    assert r.status_code == 409 and r.json()["detail"] == "Une alerte existe déjà pour PLA (toutes marques)"
    r = _alert(client, material_id=pla, filament_id=f["id"], unit="g", threshold=5)
    assert r.status_code == 400 and r.json()["detail"] in ("Choisissez une matière ou un filament", "Choisissez une matière ou une référence")
    r = _alert(client, unit="g", threshold=5)
    assert r.status_code == 400 and r.json()["detail"] in ("Choisissez une matière ou un filament", "Choisissez une matière ou une référence")
    assert _alert(client, filament_id=f["id"], unit="g", threshold=0).status_code == 400
    assert _alert(client, filament_id=f["id"], unit="kg", threshold=5).status_code == 400
    r = _alert(client, filament_id=9999, unit="g", threshold=5)
    assert r.status_code == 400 and r.json()["detail"] in ("Filament inconnu", "Référence inconnue")
    r = _alert(client, material_id=9999, unit="g", threshold=5)
    assert r.status_code == 400 and r.json()["detail"] == "Matière inconnue"
    ref = _alert(client, filament_id=f["id"], unit="g", threshold=5).json()
    labels = [a["target_label"] for a in client.get("/api/stock-alerts").json()]
    assert labels == sorted(labels, key=str.casefold)
    assert client.delete(f"/api/stock-alerts/{ref['id']}").json() == {"ok": True}
    assert client.delete(f"/api/stock-alerts/{ref['id']}").status_code == 404


def test_alert_removed_with_target(client):
    f = make_filament(client)
    _alert(client, filament_id=f["id"], unit="neuves", threshold=1)
    assert client.delete(f"/api/filaments/{f['id']}").status_code == 200
    mat = client.post("/api/materials", json={"name": "Matière test"}).json()
    _alert(client, material_id=mat["id"], unit="g", threshold=100)
    assert client.delete(f"/api/materials/{mat['id']}").status_code == 200
    assert client.get("/api/stock-alerts").json() == []


def test_dashboard_restock(client):
    f = make_filament(client)
    _spool(client, f)
    on = _alert(client, filament_id=f["id"], unit="neuves", threshold=2).json()
    _alert(client, material_id=_material_id(client), unit="neuves", threshold=1)  # 1 neuve : pas d'alerte
    restock = client.get("/api/dashboard").json()["restock"]
    assert [a["id"] for a in restock] == [on["id"]]


def test_import_archive_without_alerts(client):
    f = make_filament(client)
    _alert(client, filament_id=f["id"], unit="neuves", threshold=1)
    src = zipfile.ZipFile(io.BytesIO(client.get("/api/backup").content))
    payload = json.loads(src.read("backup.json"))
    del payload["tables"]["stock_alerts"]  # archive d'avant les alertes
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name in src.namelist():
            zf.writestr(name, json.dumps(payload) if name == "backup.json" else src.read(name))
    r = client.post("/api/backup", files={"file": ("a.zip", out.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text
    assert client.get("/api/stock-alerts").json() == []


def test_has_spools(client):
    f = make_filament(client)
    pla = _alert(client, material_id=_material_id(client), unit="neuves", threshold=1).json()
    assert pla["has_spools"] is False  # rien acheté : pas de lien vers une liste vide
    _spool(client, f, remaining=0)     # même terminée, la bobine existe
    a = client.get("/api/stock-alerts").json()[0]
    assert a["has_spools"] is True and a["current"] == 0


def test_material_with_optional_color(client):
    rouge = make_filament(client, color_name="Rouge", nominal_net_g=1000)
    rouge2 = make_filament(client, brand="Elegoo", model="PLA+", color_name="rouge", nominal_net_g=1000)
    noir = make_filament(client, color_name="Noir", nominal_net_g=1000)
    for f in (rouge, rouge2, noir):
        _spool(client, f)
    pla = _material_id(client)
    a = _alert(client, material_id=pla, color_name=" Rouge ", unit="neuves", threshold=3).json()
    # toutes marques, couleur sans tenir compte des majuscules
    assert (a["target_label"], a["color_name"], a["current"], a["triggered"]) == (
        "PLA Rouge (toutes marques)", "Rouge", 2, True)
    # la matière seule reste possible à côté ; même couleur une seconde fois : refusé
    assert _alert(client, material_id=pla, unit="neuves", threshold=3).json()["current"] == 3
    r = _alert(client, material_id=pla, color_name="ROUGE", unit="g", threshold=5)
    assert r.status_code == 409 and r.json()["detail"] == "Une alerte existe déjà pour PLA Rouge (toutes marques)"
    # couleur vide = toute la matière
    r = _alert(client, material_id=pla, color_name="", unit="g", threshold=5)
    assert r.status_code == 409 and r.json()["detail"] == "Une alerte existe déjà pour PLA (toutes marques)"
    # couleur seulement avec une matière
    r = _alert(client, filament_id=noir["id"], color_name="Noir", unit="g", threshold=5)
    assert r.status_code == 400 and r.json()["detail"] == "La couleur ne s'applique qu'à une matière"
    # tableau de bord : lien avec la couleur
    restock = client.get("/api/dashboard").json()["restock"]
    assert [x["color_name"] for x in restock] == ["Rouge"]
