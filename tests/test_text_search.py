"""Recherche : tous les mots, dans n'importe quel ordre, sans tenir compte des accents ni des majuscules."""
import importlib.util

import pytest

from conftest import ADDON_DIR, make_filament


@pytest.fixture(autouse=True)
def _needs_text_search():
    if importlib.util.find_spec("app.text_search") is None:
        assert ADDON_DIR.name != "filament_manager_beta"
        pytest.skip("recherche par mots absente de ce module")


@pytest.fixture
def stock(client):
    """Deux références ; la bobine 1 vient d'une commande, la bobine 2 est vendue à une cliente."""
    green = make_filament(client, "Vert forêt", "#0B6623", brand="Polymaker", model="PolyTerra")
    red = make_filament(client, "Rouge", brand="Bambu Lab", model="PLA Basic")
    supplier = client.post("/api/suppliers", json={"name": "Boutique Été"}).json()
    order = client.post("/api/orders", json={"order_date": "2026-01-01", "supplier_id": supplier["id"]}).json()
    a = client.post("/api/spools", json={"filament_id": green["id"], "order_id": order["id"], "price_cents": 2000,
                                         "note": "Pour l’étagère"}).json()["id"]
    b = client.post("/api/spools", json={"filament_id": red["id"], "purchase_date": "2026-01-01",
                                         "price_cents": 2000}).json()["id"]
    buyer = client.post("/api/customers", json={"first_name": "Zoé", "last_name": "Muller"}).json()
    client.post(f"/api/spools/{b}/exit", json={"type": "vendue", "sale_price_cents": 2500, "customer_id": buyer["id"]})
    return {"green": a, "red": b}


@pytest.mark.parametrize("q,expected", [
    ("polymaker vert", {"green"}),
    ("FORET polyterra", {"green"}),
    ("pla", {"green", "red"}),
    ("l'etagere", {"green"}),       # note, apostrophe droite ou courbe
    ("boutique ete", {"green"}),    # fournisseur de la commande
    ("zoe muller", {"red"}),        # client de la vente
    ("polymaker rouge", set()),
    ("  ", {"green", "red"}),
])
def test_spool_search(client, stock, q, expected):
    found = {s["id"] for s in client.get("/api/spools", params={"q": q, "status": "@all"}).json()}
    assert found == {stock[k] for k in expected}


@pytest.mark.parametrize("form", ["{}", "#{}", "n°{}", "n° {}"])
def test_spool_search_by_number(client, form):
    f = make_filament(client, "Noir", "#000000", model="Basic")
    ids = [client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01"}).json()["id"]
           for _ in range(12)]
    # le numéro exact : « 1 » ne ramène pas 10, 11 et 12
    assert [s["id"] for s in client.get("/api/spools", params={"q": form.format(ids[0])}).json()] == [ids[0]]


def test_filament_search(client, stock):
    assert [f["color_name"] for f in client.get("/api/filaments", params={"q": "foret polymaker"}).json()] == ["Vert forêt"]


def test_customer_search_ignores_accents(client, stock):
    assert [c["name"] for c in client.get("/api/customers", params={"q": "zoe"}).json()] == ["Zoé Muller"]


def test_search_number_variants(client, stock):
    for q in (f"nº {stock['green']}", f"#{stock['green']},", f"n° {stock['green']}"):
        assert [s["id"] for s in client.get("/api/spools", params={"q": q}).json()] == [stock["green"]], q
    assert client.get("/api/spools", params={"q": "#" + "9" * 5000}).status_code == 200


def test_dashboard_tells_when_no_spool_yet(client):
    assert client.get("/api/dashboard").json()["has_spools"] is False
    f = make_filament(client)
    assert client.get("/api/dashboard").json()["has_spools"] is False
    client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01"})
    assert client.get("/api/dashboard").json()["has_spools"] is True
