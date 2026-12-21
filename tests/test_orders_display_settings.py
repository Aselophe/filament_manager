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
    # un autre enregistrement (sans ces champs) ne les change pas
    client.put("/api/settings", json={"low_threshold_g": 80})
    s = client.get("/api/settings").json()
    assert (s["orders_grouping"], s["consumed_orders"]) == ("annee-mois-fournisseur", "masquer")


def test_invalid_values_refused(client):
    assert client.put("/api/settings", json={"low_threshold_g": 100, "orders_grouping": "mois"}).status_code == 400
    assert client.put("/api/settings", json={"low_threshold_g": 100, "consumed_orders": "rouge"}).status_code == 400


def test_old_threshold_field_ignored(client):
    r = client.put("/api/settings", json={"low_threshold_g": 42, "consumed_orders": "normal"})
    assert r.status_code == 200, r.text
    assert "low_threshold_g" not in client.get("/api/settings").json()


def test_home_print_info_setting(client):
    """Accueil : réglages d'impression dans les places d'AMS (tout, températures, rien) ; bêta seulement."""
    import pytest
    if "home_print_info" not in client.get("/api/settings").json():
        pytest.skip("réglage absent de ce module")
    assert client.get("/api/settings").json()["home_print_info"] == "tout"
    assert client.put("/api/settings", json={"home_print_info": "temperatures"}).json()["home_print_info"] == "temperatures"
    assert client.get("/api/settings").json()["home_print_info"] == "temperatures"
    assert client.put("/api/settings", json={"home_print_info": "autre"}).status_code == 400


def test_currency_setting_and_csv_headers(client):
    """Devise : CHF par défaut ; au choix (sans conversion) ; les en-têtes des exports CSV la suivent."""
    import pytest
    if "currency" not in client.get("/api/settings").json():
        pytest.skip("devise absente de ce module")
    assert client.get("/api/settings").json()["currency"] == "CHF"
    assert "Prix (CHF)" in client.get("/api/export/spools.csv").content.decode("utf-8-sig").splitlines()[0]
    assert client.put("/api/settings", json={"currency": "EUR"}).json()["currency"] == "EUR"
    header = client.get("/api/export/spools.csv").content.decode("utf-8-sig").splitlines()[0]
    assert "Prix (EUR)" in header and "(CHF)" not in header
    assert client.put("/api/settings", json={"currency": "XYZ"}).status_code == 400


def test_timezone_shown(client, monkeypatch):
    """Paramètres : fuseau horaire de Home Assistant (variable TZ), affiché en lecture seule."""
    import pytest
    if "timezone" not in client.get("/api/settings").json():
        pytest.skip("fuseau horaire absent de ce module")
    monkeypatch.setenv("TZ", "Europe/Zurich")
    assert client.get("/api/settings").json()["timezone"] == "Europe/Zurich"
