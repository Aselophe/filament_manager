"""Réglages d'affichage de la liste des commandes."""


def test_defaults(client):
    s = client.get("/api/settings").json()
    assert s["orders_grouping"] == "annee-fournisseur-mois"
    assert s["consumed_orders"] == "gris"


def test_change_and_keep(client):
    r = client.put("/api/settings", json={"low_threshold_g": 100, "orders_grouping": "annee-mois-fournisseur",
                                          "consumed_orders": "masquer"})
    assert r.status_code == 200, r.text
    assert r.json()["orders_grouping"] == "annee-mois-fournisseur"
    # un autre enregistrement (carte Règles, sans ces champs) ne les change pas
    client.put("/api/settings", json={"low_threshold_g": 80})
    s = client.get("/api/settings").json()
    assert (s["orders_grouping"], s["consumed_orders"]) == ("annee-mois-fournisseur", "masquer")


def test_invalid_values_refused(client):
    assert client.put("/api/settings", json={"low_threshold_g": 100, "orders_grouping": "mois"}).status_code == 400
    assert client.put("/api/settings", json={"low_threshold_g": 100, "consumed_orders": "rouge"}).status_code == 400


def test_threshold_untouched_when_absent(client):
    client.put("/api/settings", json={"low_threshold_g": 42})
    r = client.put("/api/settings", json={"consumed_orders": "normal"})
    assert r.status_code == 200, r.text
    assert r.json()["low_threshold_g"] == 42
