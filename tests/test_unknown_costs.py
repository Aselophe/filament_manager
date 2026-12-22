"""Prix d'achat inconnu : ni bénéfice inventé sur une vente, ni prix au kg faussé."""
import pytest

from conftest import ADDON_DIR, make_filament


@pytest.fixture
def shop(client):
    if "sales_unknown_count" not in client.get("/api/stats/summary").json():
        assert ADDON_DIR.name != "filament_manager_beta"
        pytest.skip("ventes sans prix d'achat non distinguées dans ce module")
    f = make_filament(client)

    def add(price, sale=None, order_id=None):
        sid = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01", "price_cents": price,
                                               "initial_net_g": 1000, "order_id": order_id}).json()["id"]
        if sale is not None:
            r = client.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": sale})
            assert r.status_code == 200, r.text
        return sid
    return add


def test_sale_without_purchase_price_has_no_result(client, shop):
    known, unknown = shop(2000, 2500), shop(None, 1200)
    results = {x["spool_id"]: x["result_cents"] for x in client.get("/api/stats/exits").json()}
    assert results == {known: 500, unknown: None}
    s = client.get("/api/stats/summary").json()
    assert (s["sales_cents"], s["sales_result_cents"], s["sales_unknown_count"]) == (3700, 500, 1)


def test_only_unknown_sales_give_no_result(client, shop):
    shop(None, 1200)
    s = client.get("/api/stats/summary").json()
    assert (s["sales_cents"], s["sales_result_cents"], s["sales_unknown_count"]) == (1200, None, 1)


def test_no_sale_gives_zero_result(client, shop):
    s = client.get("/api/stats/summary").json()
    assert (s["sales_cents"], s["sales_result_cents"], s["sales_unknown_count"]) == (0, 0, 0)


def test_exits_csv_leaves_unknown_result_empty(client, shop):
    shop(None, 1200)
    header, row = client.get("/api/export/exits.csv").content.decode("utf-8-sig").splitlines()
    col = next(i for i, name in enumerate(header.split(";")) if "(CHF)" in name and name.startswith(("Résultat", "Bénéfice")))
    assert row.split(";")[col] == ""


def test_price_per_kg_ignores_fees_of_unpriced_spools(client, shop):
    order = client.post("/api/orders", json={"order_date": "2026-01-01", "shipping_cents": 1000}).json()
    shop(None, order_id=order["id"])  # porte tous les frais de sa commande, prix inconnu
    shop(3000)
    [row] = client.get("/api/stats/breakdown?by=brand").json()
    assert row["spent_cents"] == 4000
    assert (row["spool_count"], row["price_per_kg_cents"]) == (1, 3000)
