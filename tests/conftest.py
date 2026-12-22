import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Module testé : le normal par défaut, la bêta avec ADDON=filament_manager_beta.
ADDON_DIR = Path(__file__).resolve().parent.parent / os.environ.get("ADDON", "filament_manager")
sys.path.insert(0, str(ADDON_DIR))
# corrections essayées dans la bêta, pas encore dans le module normal : tests ignorés sur celui-ci
beta_only = pytest.mark.skipif(not ADDON_DIR.name.endswith("_beta"), reason="correction pas encore dans le module normal")

from app.main import create_app  # noqa: E402


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        c.data_dir = tmp_path
        yield c


def make_filament(client, color_name="Rouge", color_hex="#D32F2F", brand="Bambu Lab",
                  model="PLA Basic", material="PLA", **extra):
    brands = {b["name"]: b["id"] for b in client.get("/api/brands").json()}
    if brand not in brands:
        brands[brand] = client.post("/api/brands", json={"name": brand}).json()["id"]
    mats = {m["name"]: m["id"] for m in client.get("/api/materials").json()}
    body = {"brand_id": brands[brand], "model": model, "material_id": mats[material],
            "color_name": color_name, "color_hex": color_hex, **extra}
    r = client.post("/api/filaments", json=body)
    assert r.status_code == 200, r.text
    return r.json()
