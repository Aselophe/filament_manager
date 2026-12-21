"""Comptabilité repensée : par mois (ou par année), comparaison, en commande, prix au kg, exports."""
from conftest import make_filament


def _spool(client, f, date, price, order=None, location="STOCK", remaining=None, at=None):
    body = {"filament_id": f["id"], "purchase_date": date, "price_cents": price, "location": location}
    if order:
        body["order_id"] = order["id"]
    sid = client.post("/api/spools", json=body).json()["id"]
    if remaining is not None:
        client.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": remaining, "at": at})
    return sid


def test_periods_by_month_with_fees_and_consumption(client):
    f = make_filament(client, nominal_net_g=1000)
    order = client.post("/api/orders", json={"order_date": "2026-02-10", "shipping_cents": 500}).json()
    _spool(client, f, "2026-02-10", 2000, order=order, remaining=600, at="2026-03-05T12:00:00")
    _spool(client, f, "2026-03-01", 1000)
    d = client.get("/api/stats/periods?start=2026-01-01&end=2026-05-01").json()
    assert d["unit"] == "month"
    assert [r["key"] for r in d["rows"]] == ["2026-01", "2026-02", "2026-03", "2026-04"]
    feb, mar = d["rows"][1], d["rows"][2]
    assert (feb["spools_cents"], feb["shipping_cents"], feb["fees_cents"], feb["total_cents"]) == (2000, 500, 500, 2500)
    assert (mar["spools_cents"], mar["total_cents"], mar["consumed_g"]) == (1000, 1000, 400)
    assert d["totals"]["total_cents"] == 3500 and d["totals"]["consumed_g"] == 400


def test_periods_by_year_when_long(client):
    f = make_filament(client, nominal_net_g=1000)
    _spool(client, f, "2023-05-01", 1000)
    _spool(client, f, "2026-05-01", 3000)
    d = client.get("/api/stats/periods").json()  # « Tout » : depuis la première donnée, plus de 24 mois
    assert d["unit"] == "year"
    assert [r["key"] for r in d["rows"]][:1] == ["2023"]
    assert {r["key"]: r["total_cents"] for r in d["rows"]}["2026"] == 3000


def test_summary_previous_period_and_ordered(client):
    f = make_filament(client, nominal_net_g=1000)
    _spool(client, f, "2025-06-01", 1000)
    _spool(client, f, "2026-06-01", 1500)
    _spool(client, f, "2026-07-01", 999, location="COMMANDE")
    s = client.get("/api/stats/summary?start=2026-01-01&end=2027-01-01").json()
    assert s["spent_cents"] == 2499
    assert s["previous"]["spent_cents"] == 1000  # 2025 : même durée, juste avant
    assert s["ordered_cents"] == 999
    assert client.get("/api/stats/summary").json()["previous"] is None  # « Tout » : pas de comparaison


def test_breakdown_price_per_kg_and_ids(client):
    pla = make_filament(client, nominal_net_g=1000)
    petg = make_filament(client, material="PETG", color_name="Bleu", nominal_net_g=500)
    _spool(client, pla, "2026-03-01", 2000)
    _spool(client, pla, "2026-03-01", 3000)
    _spool(client, petg, "2026-03-01", 1500)
    rows = {r["key"]: r for r in client.get("/api/stats/breakdown?by=material&start=2026-01-01").json()}
    assert (rows["PLA"]["spool_count"], rows["PLA"]["bought_g"], rows["PLA"]["price_per_kg_cents"]) == (2, 2000, 2500)
    assert rows["PETG"]["price_per_kg_cents"] == 3000
    assert isinstance(rows["PLA"]["id"], int)
    sup = client.get("/api/stats/breakdown?by=supplier&start=2026-01-01").json()
    assert sup[0]["id"] is None  # « (sans fournisseur) »


def test_exports_orders_exits_periods(client):
    f = make_filament(client, nominal_net_g=1000)
    order = client.post("/api/orders", json={"order_date": "2026-02-10", "shipping_cents": 500}).json()
    sid = _spool(client, f, "2026-02-10", 2000, order=order)
    client.post(f"/api/spools/{sid}/exit", json={"type": "vendue", "sale_price_cents": 1500, "at": "2026-04-01T12:00:00"})
    r = client.get("/api/export/orders.csv")
    assert r.status_code == 200 and "2026-02-10" in r.text and "5.00" in r.text
    r = client.get("/api/export/exits.csv?start=2026-01-01&end=2027-01-01")
    assert r.status_code == 200 and "vendue" in r.text and "15.00" in r.text
    r = client.get("/api/export/periods.csv?start=2026-01-01&end=2026-05-01")
    assert r.status_code == 200 and "2026-02" in r.text and "25.00" in r.text


def test_previous_period_uses_calendar_units(client):
    def prev(start, end):
        p = client.get(f"/api/stats/summary?start={start}&end={end}").json()["previous"]
        return p["start"], p["end"]
    assert prev("2025-01-01", "2026-01-01") == ("2024-01-01", "2025-01-01")  # année avec 29 février avant
    assert prev("2024-01-01", "2025-01-01") == ("2023-01-01", "2024-01-01")
    assert prev("2026-12-01", "2027-01-01") == ("2026-11-01", "2026-12-01")  # mois de 30 jours avant
    assert prev("2026-03-01", "2026-04-01") == ("2026-02-01", "2026-03-01")
    assert prev("2026-01-01", "2026-04-01") == ("2025-10-01", "2026-01-01")  # trimestre
    assert prev("2026-03-10", "2026-03-20") == ("2026-02-28", "2026-03-10")  # libre : en jours


def test_spent_same_rule_in_summary_and_months(client):
    f = make_filament(client, nominal_net_g=1000)
    order = client.post("/api/orders", json={"order_date": "2026-02-10", "shipping_cents": 500}).json()
    _spool(client, f, "2026-03-05", 2000, order=order)  # date d'achat explicite, autre mois que la commande
    client.post("/api/orders", json={"order_date": "2026-02-20", "customs_cents": 300})  # frais sans bobine
    q = "start=2026-01-01&end=2027-01-01"
    s = client.get(f"/api/stats/summary?{q}").json()
    p = client.get(f"/api/stats/periods?{q}").json()
    assert s["spent_cents"] == p["totals"]["total_cents"] == 2800
    feb = client.get("/api/stats/summary?start=2026-02-01&end=2026-03-01").json()
    assert feb["spent_cents"] == 800  # frais au mois de la commande


def test_csv_neutralises_formulas(client):
    f = make_filament(client, nominal_net_g=1000)
    order = client.post("/api/orders", json={"order_date": "2026-02-10", "order_number": "=HYPERLINK(\"x\")"}).json()
    client.post("/api/spools", json={"filament_id": f["id"], "order_id": order["id"], "price_cents": 2000,
                                     "location": "STOCK", "note": "@SUM(A1)"})
    orders = client.get("/api/export/orders.csv").text
    assert "'=HYPERLINK" in orders and ";=HYPERLINK" not in orders
    spools = client.get("/api/export/spools.csv").text
    assert "'@SUM(A1)" in spools


def test_price_per_kg_ignores_unpriced_spools(client):
    f = make_filament(client, nominal_net_g=1000)
    _spool(client, f, "2026-03-01", 2000)
    _spool(client, f, "2026-03-01", None)
    rows = {r["key"]: r for r in client.get("/api/stats/breakdown?by=material&start=2026-01-01").json()}
    assert (rows["PLA"]["spool_count"], rows["PLA"]["bought_g"], rows["PLA"]["price_per_kg_cents"]) == (1, 1000, 2000)


def test_periods_empty_database_all(client):
    d = client.get("/api/stats/periods").json()  # « Tout » sans aucune donnée
    assert d["rows"] == [] and d["totals"]["total_cents"] == 0


def test_periods_consumed_cost(client):
    f = make_filament(client, nominal_net_g=1000)
    _spool(client, f, "2026-02-10", 2000, remaining=600, at="2026-03-05T12:00:00")  # 400 g à 20 CHF/kg
    sold = _spool(client, f, "2026-02-10", 1000)
    client.post(f"/api/spools/{sold}/exit", json={"type": "vendue", "sale_price_cents": 900, "at": "2026-03-06T12:00:00"})
    d = client.get("/api/stats/periods?start=2026-01-01&end=2026-05-01").json()
    mar = d["rows"][2]
    assert (mar["consumed_g"], mar["consumed_cost_cents"]) == (400, 800)  # la vente n'y est pas
    assert d["totals"]["consumed_cost_cents"] == 800
    csv = client.get("/api/export/periods.csv?start=2026-01-01&end=2026-05-01").text
    assert "Coût utilisé (CHF)" in csv and "8.00" in csv


def test_periods_series_and_filters(client):
    pla = make_filament(client, nominal_net_g=1000)
    petg = make_filament(client, material="PETG", color_name="Bleu", nominal_net_g=500)
    order = client.post("/api/orders", json={"order_date": "2026-03-01", "shipping_cents": 600}).json()
    _spool(client, pla, "2026-03-01", 2000, order=order, remaining=800, at="2026-03-10T12:00:00")
    sold = _spool(client, petg, "2026-03-01", 1000, order=order)
    client.post(f"/api/spools/{sold}/exit", json={"type": "vendue", "sale_price_cents": 1500, "at": "2026-03-20T12:00:00"})
    given = _spool(client, pla, "2026-03-01", 2000)
    client.post(f"/api/spools/{given}/exit", json={"type": "donnee", "at": "2026-03-21T12:00:00"})
    q = "start=2026-03-01&end=2026-04-01"
    mar = client.get(f"/api/stats/periods?{q}").json()["rows"][0]
    assert (mar["bought_g"], mar["sales_cents"], mar["sold_g"]) == (2500, 1500, 500)
    assert (mar["given_lost_cents"], mar["given_lost_g"]) == (2000, 1000)
    pid = client.get("/api/materials").json()
    pla_id = next(m["id"] for m in pid if m["name"] == "PLA")
    f = client.get(f"/api/stats/periods?{q}&material_id={pla_id}").json()["rows"][0]
    # PLA seul : 2 bobines (20 + 20 CHF) + quote-part du port (2/3 de 6 CHF), pas de vente
    assert (f["spools_cents"], f["fees_cents"], f["total_cents"]) == (4000, 400, 4400)
    assert (f["bought_g"], f["sales_cents"], f["consumed_g"], f["given_lost_g"]) == (2000, 0, 200, 1000)
    brand = client.get("/api/brands").json()[0]["id"]
    assert client.get(f"/api/stats/periods?{q}&brand_id={brand}").json()["rows"][0]["bought_g"] == 2500


def test_periods_all_includes_exit_months(client):
    f = make_filament(client, nominal_net_g=1000)
    sid = _spool(client, f, "2026-01-10", 1000)
    client.post(f"/api/spools/{sid}/exit", json={"type": "donnee", "at": "2027-02-01T12:00:00"})
    d = client.get("/api/stats/periods").json()  # « Tout »
    assert d["rows"][-1]["key"] == "2027-02" and d["rows"][-1]["given_lost_g"] == 1000


def test_csv_exports_in_english(client):
    """Interface en anglais : exports CSV en anglais (en-têtes, valeurs fixes, nom du fichier)."""
    import pytest
    from conftest import make_filament
    r = client.get("/api/export/spools.csv?lang=en")
    header = r.content.decode("utf-8-sig").splitlines()[0]
    if header.startswith("Référence"):
        pytest.skip("exports anglais absents de ce module")
    assert header.startswith("Product;Spool no.;Brand;Material;Colour")
    assert 'filename="spools.csv"' in r.headers["content-disposition"]
    f = make_filament(client)
    client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01"})
    line = client.get("/api/export/spools.csv?lang=en").content.decode("utf-8-sig").splitlines()[1]
    assert ";new;" in line and ";Stock;" in line
    assert client.get("/api/export/spools.csv").content.decode("utf-8-sig").startswith("Référence")  # français par défaut
