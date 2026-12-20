import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "filament_manager"))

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
