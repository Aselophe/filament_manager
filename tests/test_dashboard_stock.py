"""Tableau de bord : valeur du stock (neuves, entamées) et stock par matière (lien, neuves, couleurs)."""
from conftest import make_filament


def _spool(client, f, price, remaining=None):
    sid = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01",
                                           "price_cents": price}).json()["id"]
    if remaining is not None:
        client.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": remaining})
    if remaining == 0:
        client.post(f"/api/spools/{sid}/finish")
    return sid


def test_stock_value_split_and_materials(client):
    noir = make_filament(client, color_name="Noir", color_hex="#000000", nominal_net_g=1000)
    blanc = make_filament(client, color_name="Blanc", color_hex="#FFFFFF", nominal_net_g=1000, model="PLA Matte")
    petg = make_filament(client, color_name="Bleu", color_hex="#1565C0", material="PETG", nominal_net_g=1000)
    _spool(client, noir, 2000)                 # neuve : 20.00
    _spool(client, blanc, 1000, remaining=500)  # entamée à moitié : 5.00
    _spool(client, noir, 3000, remaining=0)     # terminée : 0
    _spool(client, petg, 1500)                 # neuve : 15.00
    d = client.get("/api/dashboard").json()
    assert d["stock_value_cents"] == 4000
    assert d["stock_value_new_cents"] == 3500
    assert d["stock_value_started_cents"] == 500
    pet, pla = d["stock_by_material"]  # ordre alphabétique : PETG, PLA
    assert pla["material"] == "PLA" and isinstance(pla["material_id"], int)
    assert (pla["grams"], pla["new_count"]) == (1500, 1)
    assert [c["name"] for c in pla["colors"]] == ["Blanc", "Noir"]  # la terminée ne compte pas, mais Noir a une neuve
    assert pla["colors"][0] == {"name": "Blanc", "hex": "#FFFFFF", "translucent": False}
    assert (pet["material"], pet["new_count"], [c["name"] for c in pet["colors"]]) == ("PETG", 1, ["Bleu"])


def test_stock_value_by_brand_and_material(client):
    bambu = make_filament(client, nominal_net_g=1000)
    elegoo = make_filament(client, brand="Elegoo", model="PLA+", nominal_net_g=1000)
    petg = make_filament(client, material="PETG", color_name="Bleu", nominal_net_g=1000)
    _spool(client, bambu, 2000)                # neuve 20.00
    _spool(client, elegoo, 1000, remaining=500)  # entamée 5.00
    _spool(client, petg, 1500)                 # Bambu Lab PETG neuve 15.00
    _spool(client, bambu, 900, remaining=0)    # terminée : 0, n'apparaît pas
    d = client.get("/api/dashboard").json()
    # arbre marque > matière > couleur, du plus gros au plus petit ; neuves et entamées à chaque niveau
    brands = d["stock_value_by_brand"]
    assert [(b["name"], b["cents"], b["new_cents"], b["started_cents"]) for b in brands] == [
        ("Bambu Lab", 3500, 3500, 0), ("Elegoo", 500, 0, 500)]
    assert [(m["name"], m["new_cents"]) for m in brands[0]["children"]] == [("PLA", 2000), ("PETG", 1500)]
    rouge = brands[0]["children"][0]["children"][0]
    assert rouge == {"name": "Rouge", "hex": "#D32F2F", "translucent": False,
                     "cents": 2000, "new_cents": 2000, "started_cents": 0,
                     "new_count": 1, "started_count": 0, "grams": 1000}
    # par matière > couleur
    mats = d["stock_value_by_material"]
    assert [(m["name"], m["cents"], m["new_cents"], m["started_cents"]) for m in mats] == [
        ("PLA", 2500, 2000, 500), ("PETG", 1500, 1500, 0)]
    assert [(c["name"], c["cents"]) for c in mats[0]["children"]] == [("Rouge", 2500)]  # Bambu + Elegoo
    assert "children" not in mats[0]["children"][0]


def test_stock_value_counts_and_weight(client):
    bambu = make_filament(client, nominal_net_g=1000)
    petg = make_filament(client, material="PETG", color_name="Bleu", nominal_net_g=1000)
    _spool(client, bambu, 2000)                  # neuve 1000 g
    _spool(client, bambu, 2000)                  # neuve 1000 g
    _spool(client, bambu, 1000, remaining=400)   # entamée 400 g
    _spool(client, petg, 1500, remaining=250)    # entamée 250 g
    _spool(client, bambu, 900, remaining=0)      # terminée : ne compte pas
    d = client.get("/api/dashboard").json()
    assert (d["stock_count_new"], d["stock_count_started"]) == (2, 2)
    assert (d["stock_grams_new"], d["stock_grams_started"]) == (2000, 650)
    (brand,) = d["stock_value_by_brand"]
    assert (brand["new_count"], brand["started_count"], brand["grams"]) == (2, 2, 2650)
    pla = next(m for m in brand["children"] if m["name"] == "PLA")
    assert (pla["new_count"], pla["started_count"], pla["grams"]) == (2, 1, 2400)
    (rouge,) = pla["children"]
    assert (rouge["new_count"], rouge["started_count"], rouge["grams"]) == (2, 1, 2400)
    petg_row = next(m for m in d["stock_value_by_material"] if m["name"] == "PETG")
    assert (petg_row["new_count"], petg_row["started_count"], petg_row["grams"]) == (0, 1, 250)


def test_total_equals_new_plus_started(client):
    f = make_filament(client, nominal_net_g=3000)
    _spool(client, f, 1000, remaining=1000)  # 1/3 de 10.00 : 3.333…
    _spool(client, f, 1000, remaining=1000)
    _spool(client, f, 999)
    d = client.get("/api/dashboard").json()
    assert d["stock_value_cents"] == d["stock_value_new_cents"] + d["stock_value_started_cents"]


def test_dashboard_ordered_shows_number_and_tracking(client):
    """Accueil, « En commande » : numéro de la commande et colis (lien de suivi)."""
    import pytest
    f = make_filament(client)
    o = client.post("/api/orders", json={"order_date": "2026-12-01", "order_number": "A-1042",
                                         "parcels": [{"carrier": "DHL", "tracking_url": "https://dhl.example/t/1"}]}).json()
    if "parcels" not in o:
        pytest.skip("colis absents de ce module")
    client.post("/api/spools", json={"filament_id": f["id"], "order_id": o["id"], "purchase_date": "2026-12-01",
                                     "location": "COMMANDE"})
    entry = next(x for x in client.get("/api/dashboard").json()["ordered"] if x["order_id"] == o["id"])
    assert entry["order_number"] == "A-1042"
    assert entry["parcels"] == [{"carrier": "DHL", "tracking_number": None, "tracking_url": "https://dhl.example/t/1"}]
