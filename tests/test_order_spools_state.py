"""Fiche commande : état de chaque bobine (statut, sortie, emplacement, restant)."""
from conftest import make_filament


def test_order_spools_state(client):
    f = make_filament(client, nominal_net_g=1000)
    order = client.post("/api/orders", json={"order_date": "2026-12-01"}).json()

    def spool(**extra):
        return client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01",
                                                "order_id": order["id"], **extra}).json()["id"]
    neuve = spool(location="AMS1-2")
    entamee = spool()
    client.post(f"/api/spools/{entamee}/remaining", json={"mode": "net", "value": 450})
    vendue = spool()
    client.post(f"/api/spools/{vendue}/exit", json={"type": "vendue", "sale_price_cents": 500})
    rows = {s["id"]: s for s in client.get(f"/api/orders/{order['id']}").json()["spools"]}
    assert (rows[neuve]["status"], rows[neuve]["location"], rows[neuve]["percent"]) == ("neuve", "AMS1-2", 100)
    assert (rows[entamee]["status"], rows[entamee]["percent"], rows[entamee]["remaining_g"]) == ("entamee", 45, 450)
    assert (rows[vendue]["status"], rows[vendue]["exit_type"]) == ("sortie", "vendue")


def test_order_spools_dates(client):
    f = make_filament(client, nominal_net_g=1000)
    order = client.post("/api/orders", json={"order_date": "2026-12-01"}).json()
    sid = client.post("/api/spools", json={"filament_id": f["id"], "order_id": order["id"]}).json()["id"]
    client.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": 0, "at": "2026-12-12T10:00:00"})
    (s,) = client.get(f"/api/orders/{order['id']}").json()["spools"]
    assert (s["finished_at"], s["exit_at"]) == ("2026-12-12T10:00:00", None)
