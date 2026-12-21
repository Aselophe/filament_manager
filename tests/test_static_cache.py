"""Après une mise à jour, le navigateur ne doit pas mélanger d'anciens fichiers de l'interface
avec les nouveaux (l'application resterait bloquée sur « Chargement… »)."""


def test_interface_revalidated_on_each_load(client):
    for path in ("/", "/static/js/app.js", "/static/js/locations.js", "/static/style.css"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.headers.get("cache-control") == "no-cache", path


def test_api_not_affected(client):
    assert "cache-control" not in client.get("/api/health").headers
