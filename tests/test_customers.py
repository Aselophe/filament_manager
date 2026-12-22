"""Clients : liste, recherche, fiche avec ses ventes ; client d'une vente (sortie du stock « vendue »)."""
import sqlite3
from contextlib import closing

import pytest

from conftest import ADDON_DIR, make_filament


@pytest.fixture
def customers_api(client):
    if client.get("/api/customers").status_code == 404:
        pytest.skip("clients absents de ce module")
    return client


def test_customer_crud_and_search(customers_api):
    c = customers_api
    a = c.post("/api/customers", json={"first_name": " Jean ", "last_name": "Dupont", "email": "jean@exemple.ch",
                                        "phone": "+41 79 000 00 00", "address": "Rue du Lac 1\n1000 Lausanne"}).json()
    assert a["name"] == "Jean Dupont" and a["first_name"] == "Jean"
    c.post("/api/customers", json={"last_name": "Martin"})
    assert c.post("/api/customers", json={"email": "x@y.ch"}).status_code == 400  # ni nom ni prénom
    assert c.post("/api/customers", json={"last_name": "X", "email": "pas-un-mail"}).status_code == 400
    assert [x["name"] for x in c.get("/api/customers").json()] == ["Jean Dupont", "Martin"]
    assert [x["name"] for x in c.get("/api/customers?q=lausanne").json()] == ["Jean Dupont"]
    assert [x["name"] for x in c.get("/api/customers?q=mar").json()] == ["Martin"]
    assert c.put(f"/api/customers/{a['id']}", json={"first_name": "Jeanne", "last_name": "Dupont"}).json()["email"] is None


def test_sale_with_customer(customers_api):
    c = customers_api
    f = make_filament(c)
    cust = c.post("/api/customers", json={"first_name": "Léa", "last_name": "Rossi"}).json()
    sid = c.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "price_cents": 2000}).json()["id"]
    assert c.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": 1500,
                                                    "customer_id": 999}).status_code == 404
    s = c.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": 1500, "customer_id": cust["id"]}).json()
    assert s["sale_customer"]["name"] == "Léa Rossi"
    d = c.get(f"/api/customers/{cust['id']}").json()
    assert (d["sales_count"], d["sales_cents"], d["sales"][0]["spool_id"]) == (1, 1500, sid)
    assert c.get("/api/stats/exits").json()[-1]["customer"] == "Léa Rossi"
    assert c.get("/api/export/exits.csv").content.decode("utf-8-sig").splitlines()[1].endswith(";Léa Rossi")
    # supprimer le client garde la vente, sans client
    assert c.delete(f"/api/customers/{cust['id']}").status_code == 200
    s = c.get(f"/api/spools/{sid}").json()
    assert (s["exit_type"], s["sale_price_cents"], s["sale_customer"]) == ("vendue", 1500, None)
    # annuler la sortie efface aussi le client
    cust2 = c.post("/api/customers", json={"last_name": "B"}).json()
    c.put(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": 1500, "customer_id": cust2["id"]})
    c.delete(f"/api/spools/{sid}/exit")
    assert c.get(f"/api/customers/{cust2['id']}").json()["sales_count"] == 0


def test_customer_sales_purchase_price_and_profit(customers_api):
    """Fiche client : prix d'achat et bénéfice de chaque vente, le même que le « Résultat » de la compta."""
    c = customers_api
    f = make_filament(c)
    cust = c.post("/api/customers", json={"last_name": "Rossi"}).json()

    def sell(price, sale, remaining=None, order_id=None):
        sid = c.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "price_cents": price,
                                          "initial_net_g": 1000, "order_id": order_id}).json()["id"]
        if remaining is not None:
            assert c.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": remaining}).status_code == 200
        assert c.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": sale,
                                                        "customer_id": cust["id"]}).status_code == 200
        return sid

    order = c.post("/api/orders", json={"order_date": "2026-01-01", "shipping_cents": 300}).json()
    new, loss, started, unpriced = sell(2000, 2500), sell(2000, 1500), sell(2000, 1200, 500), sell(None, 1000)
    with_fees = sell(2000, 2500, order_id=order["id"])
    sales = {s["spool_id"]: s for s in c.get(f"/api/customers/{cust['id']}").json()["sales"]}
    if "profit_cents" not in sales[new]:
        assert ADDON_DIR.name != "filament_manager_beta"
        pytest.skip("bénéfice par client absent de ce module")
    got = {k: (s["purchase_price_cents"], s["exit_cost_cents"], s["profit_cents"]) for k, s in sales.items()}
    assert got[new] == (2000, 2000, 500)
    assert got[loss] == (2000, 2000, -500)
    assert got[started] == (2000, 1000, 200)  # à moitié utilisée : seul le restant vendu compte
    assert got[unpriced] == (None, 0, None)  # prix d'achat inconnu : pas de bénéfice inventé
    assert got[with_fees] == (2000, 2300, 200)  # frais de commande compris
    results = {x["spool_id"]: x["result_cents"] for x in c.get("/api/stats/exits").json()}
    assert all(results[k] == got[k][2] for k in (new, loss, started, with_fees))


def test_customer_page_with_missing_sale_price(customers_api):
    """Prix de vente vide dans une ancienne base : la fiche s'ouvre, sans bénéfice."""
    c = customers_api
    f = make_filament(c)
    cust = c.post("/api/customers", json={"last_name": "Rossi"}).json()
    sid = c.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "price_cents": 2000}).json()["id"]
    c.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": 1500, "customer_id": cust["id"]})
    with closing(sqlite3.connect(c.data_dir / "filaments.db")) as raw, raw:
        raw.execute("UPDATE spools SET sale_price_cents = NULL WHERE id = ?", (sid,))
    r = c.get(f"/api/customers/{cust['id']}")
    assert r.status_code == 200
    assert r.json()["sales"][0].get("profit_cents") is None


def test_customer_total_profit(customers_api):
    """Bénéfice total du client, dans la liste et sur sa fiche ; les ventes sans prix d'achat sont comptées à part."""
    c = customers_api
    f = make_filament(c)
    a, b, none = (c.post("/api/customers", json={"last_name": n}).json() for n in ("A", "B", "C"))
    if "profit_cents" not in none:
        assert ADDON_DIR.name != "filament_manager_beta"
        pytest.skip("bénéfice total absent de ce module")

    def sell(cust, price, sale):
        sid = c.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "price_cents": price}).json()["id"]
        c.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": sale, "customer_id": cust["id"]})

    for price, sale in ((2000, 2500), (2000, 1800), (None, 1000)):
        sell(a, price, sale)
    sell(b, None, 1000)
    expected = {a["id"]: (300, 1), b["id"]: (None, 1), none["id"]: (None, 0)}
    listed = {x["id"]: x for x in c.get("/api/customers").json()}
    for cid, want in expected.items():
        for x in (listed[cid], c.get(f"/api/customers/{cid}").json()):
            assert (x["profit_cents"], x["profit_unknown_count"]) == want
    assert (listed[a["id"]]["sales_count"], listed[a["id"]]["sales_cents"]) == (3, 5300)


def test_spool_page_profit(customers_api):
    """Fiche d'une bobine vendue : le même bénéfice que la fiche client et la compta ; None si le prix manque."""
    c = customers_api
    f = make_filament(c)
    got = []
    for price in (2000, None):
        sid = c.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "price_cents": price}).json()["id"]
        before = c.get(f"/api/spools/{sid}").json()
        if "sale_profit_cents" not in before:
            assert ADDON_DIR.name != "filament_manager_beta"
            pytest.skip("bénéfice sur la fiche bobine absent de ce module")
        assert before["sale_profit_cents"] is None
        c.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": 2500})
        got.append(c.get(f"/api/spools/{sid}").json()["sale_profit_cents"])
    assert got == [500, None]
