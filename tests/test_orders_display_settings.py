"""Réglages d'affichage de la liste des commandes."""
import os

import pytest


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
    if "home_print_info" not in client.get("/api/settings").json():
        pytest.skip("réglage absent de ce module")
    assert client.get("/api/settings").json()["home_print_info"] == "tout"
    assert client.put("/api/settings", json={"home_print_info": "temperatures"}).json()["home_print_info"] == "temperatures"
    assert client.get("/api/settings").json()["home_print_info"] == "temperatures"
    assert client.put("/api/settings", json={"home_print_info": "autre"}).status_code == 400


def test_currency_setting_and_csv_headers(client):
    """Devise : CHF par défaut ; au choix (sans conversion) ; les en-têtes des exports CSV la suivent."""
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
    if "timezone" not in client.get("/api/settings").json():
        pytest.skip("fuseau horaire absent de ce module")
    monkeypatch.setenv("TZ", "Europe/Zurich")
    assert client.get("/api/settings").json()["timezone"] == "Europe/Zurich"


def test_supplier_contact_and_order_tracking(client):
    """Fournisseur : site, téléphone, e-mail. Commande : lien et colis (transporteur, n° et lien de suivi)."""
    s = client.post("/api/suppliers", json={"name": "Boutique", "website": "www.boutique.ch",
                                            "phone": " +41 21 000 00 00 ", "email": "info@boutique.ch"}).json()
    if "website" not in s:
        pytest.skip("contacts absents de ce module")
    assert (s["website"], s["phone"], s["email"]) == ("https://www.boutique.ch", "+41 21 000 00 00", "info@boutique.ch")
    assert client.post("/api/suppliers", json={"name": "X", "email": "pas-un-mail"}).status_code == 400
    assert client.post("/api/suppliers", json={"name": "Y", "website": "ftp://x"}).status_code == 400
    o = client.post("/api/orders", json={"order_date": "2026-12-01", "supplier_id": s["id"],
                                         "order_url": "https://boutique.ch/commande/42",
                                         "parcels": [{"carrier": "La Poste", "tracking_number": "99.00.123",
                                                      "tracking_url": "https://service.post.ch/x"},
                                                     {"carrier": "DHL", "tracking_number": "JD0001"},
                                                     {"carrier": " ", "tracking_number": ""}]}).json()
    assert o["order_url"] == "https://boutique.ch/commande/42"
    assert [(p["carrier"], p["tracking_number"]) for p in o["parcels"]] == [("La Poste", "99.00.123"), ("DHL", "JD0001")]
    assert o["supplier_website"] == "https://www.boutique.ch" and o["supplier_email"] == "info@boutique.ch"
    # modification sans « parcels » : colis inchangés ; avec une liste : remplacés
    body = {k: o[k] for k in ("supplier_id", "order_date", "order_number", "shipping_cents", "customs_cents",
                              "taxes_cents", "other_cents", "note", "order_url")}
    assert len(client.put(f"/api/orders/{o['id']}", json=body).json()["parcels"]) == 2
    assert len(client.put(f"/api/orders/{o['id']}", json={**body, "parcels": [{"tracking_number": "A1"}]}).json()["parcels"]) == 1
    assert client.delete(f"/api/orders/{o['id']}").status_code == 200  # ses colis partent avec elle


def test_references_view_setting(client):
    """Références : liste simple au départ, groupes repliables si on le choisit."""
    if "beta" not in os.environ.get("ADDON", ""):
        pytest.skip("absent de ce module")
    assert client.get("/api/settings").json()["references_view"] == "liste"
    assert client.put("/api/settings", json={"references_view": "groupes"}).json()["references_view"] == "groupes"
    assert client.get("/api/settings").json()["references_view"] == "groupes"
    assert client.put("/api/settings", json={"references_view": "autre"}).status_code == 400
