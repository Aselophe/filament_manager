"""Étiquettes à coller sur les bobines : image d'une étiquette, planche A4 en PDF (bêta)."""
import io

import pytest
from PIL import Image

from conftest import ADDON_DIR, make_filament

if not (ADDON_DIR / "app" / "services" / "labels.py").is_file():
    pytest.skip("module sans étiquettes", allow_module_level=True)

from app.services.labels import LABEL_PX, PER_PAGE, code_text  # noqa: E402


def _spool(client, **kw):
    f = make_filament(client, **kw)
    return client.post("/api/spools", json={"filament_id": f["id"], "purchase_date": "2026-12-01"}).json()


def test_code_read_by_the_scanner():
    assert code_text(12) == "filotheque:bobine:12"


def test_label_png(client):
    s = _spool(client, color_name="Vert émeraude à paillettes très très long nom de couleur", model="PLA Œuvre")
    r = client.get(f"/api/spools/{s['id']}/label.png")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/png"
    assert f"bobine-{s['id']}.png" in r.headers["content-disposition"]
    image = Image.open(io.BytesIO(r.content)).convert("L")
    assert image.size == LABEL_PX
    # rien ne touche les bords : le texte trop long est coupé avec « … »
    w, h = image.size
    assert all(image.getpixel((x, y)) > 200 for x in (3, w - 4) for y in range(h))
    assert client.get("/api/spools/999/label.png").status_code == 404


def test_labels_pdf_pages(client):
    s = _spool(client)
    ids = [s["id"]] + [client.post("/api/spools", json={
        "filament_id": s["filament_id"], "purchase_date": "2026-12-01"}).json()["id"] for _ in range(PER_PAGE)]
    r = client.get(f"/api/labels.pdf?ids={','.join(map(str, ids))}")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert r.content.count(b"/Type /Page\n") == 2 or b"/Count 2" in r.content


@pytest.mark.parametrize("ids", ["", "abc", "1,", "999"])
def test_labels_pdf_refuses_bad_lists(client, ids):
    _spool(client)
    assert client.get(f"/api/labels.pdf?ids={ids}").status_code in (400, 404)


@pytest.mark.parametrize("number", [7, 1234, 987654321])
def test_number_is_never_cut(number):
    from app.services.labels import fitted_font
    text = f"n° {number}"
    assert fitted_font(text, 54, 190).getlength(text) <= 190


def test_material_kept_when_the_model_only_looks_like_it():
    from app.services.labels import kind_text
    assert kind_text("PCTG", "PC") == "PCTG PC"
    assert kind_text("PLA Basic", "PLA") == "PLA Basic"
