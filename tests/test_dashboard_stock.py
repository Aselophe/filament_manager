"""Tableau de bord : valeur du stock (neuves, entamées) et stock par matière (lien, neuves, couleurs)."""
from conftest import make_filament


def _spool(client, f, price, remaining=None):
    sid = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-01-01",
                                           "price_cents": price}).json()["id"]
    if remaining is not None:
        client.post(f"/api/spools/{sid}/remaining", json={"mode": "net", "value": remaining})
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
    # du plus gros au plus petit
    assert d["stock_value_by_brand"] == [{"name": "Bambu Lab", "cents": 3500}, {"name": "Elegoo", "cents": 500}]
    assert d["stock_value_by_material"] == [{"name": "PLA", "cents": 2500}, {"name": "PETG", "cents": 1500}]
