"""Bobine terminée : plus dans un lieu ; le filtre Lieu ne montre que les bobines présentes."""
from conftest import make_filament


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
