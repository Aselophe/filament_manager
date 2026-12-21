"""Seuil bas retiré : ni drapeau « low » sur les bobines, ni liste sur le tableau de bord."""
from conftest import make_filament


def test_no_low_flag_nor_dashboard_list(client):
    f = make_filament(client, nominal_net_g=1000)
    s = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01"}).json()
    client.post(f"/api/spools/{s['id']}/remaining", json={"mode": "net", "value": 20})
    assert "low" not in client.get(f"/api/spools/{s['id']}").json()
    assert all("low" not in x for x in client.get("/api/spools").json())
    assert "low" not in client.get("/api/dashboard").json()


def test_old_clients_may_still_send_threshold(client):
    r = client.put("/api/settings", json={"low_threshold_g": 50})
    assert r.status_code == 200
