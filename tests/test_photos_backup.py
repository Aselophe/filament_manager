"""Photos : envoi (réduite), sauvegarde puis restauration avec la photo, suppression."""
import io

from PIL import Image

from conftest import make_filament


def _jpeg(w=2400, h=1800):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (200, 30, 30)).save(buf, "JPEG")
    return buf.getvalue()


def test_photo_upload_backup_restore_roundtrip(client):
    f = make_filament(client)
    s = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01"}).json()
    r = client.post(f"/api/spools/{s['id']}/photos", files={"file": ("p.jpg", _jpeg(), "image/jpeg")})
    assert r.status_code == 200, r.text
    (photo,) = client.get(f"/api/spools/{s['id']}/photos").json()
    original = client.get(f"/api/photos/{photo['id']}")
    assert original.status_code == 200
    assert max(Image.open(io.BytesIO(original.content)).size) <= 1600  # réduite par le serveur
    archive = client.get("/api/backup").content
    client.delete(f"/api/photos/{photo['id']}")
    assert client.get(f"/api/spools/{s['id']}/photos").json() == []
    r = client.post("/api/backup", files={"file": ("b.zip", archive, "application/zip")})
    assert r.status_code == 200, r.text
    (back,) = client.get(f"/api/spools/{s['id']}/photos").json()
    assert client.get(f"/api/photos/{back['id']}").content == original.content


def test_photo_refused_when_not_an_image(client):
    f = make_filament(client)
    s = client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01"}).json()
    r = client.post(f"/api/spools/{s['id']}/photos", files={"file": ("p.jpg", b"pas une image", "image/jpeg")})
    assert r.status_code == 400
