import io
import json
import zipfile

from conftest import make_filament


def test_import_archive_without_translucent(client):
    f = make_filament(client)
    data = client.get("/api/backup").content
    src = zipfile.ZipFile(io.BytesIO(data))
    payload = json.loads(src.read("backup.json"))
    for row in payload["tables"]["filaments"]:
        del row["translucent"]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name in src.namelist():
            if name != "backup.json":
                zf.writestr(name, src.read(name))
        zf.writestr("backup.json", json.dumps(payload))
    r = client.post("/api/backup", files={"file": ("a.zip", out.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/filaments/{f['id']}").json()["translucent"] is False


def test_import_archive_from_before_line_settings(client):
    """Sauvegarde d'avant les réglages par gamme (v7) : tables absentes, colonnes de débit absentes."""
    f = make_filament(client)
    n = client.post("/api/nozzles", json={"brand": "B", "type_id": 1, "diameter_mm": 0.4}).json()
    client.put(f"/api/filaments/{f['id']}/settings/{n['id']}", json={"nozzle_temp_c": 215})
    data = client.get("/api/backup").content
    src = zipfile.ZipFile(io.BytesIO(data))
    payload = json.loads(src.read("backup.json"))
    for t in ("line_specs", "filament_specs", "line_print_settings"):
        del payload["tables"][t]
    for row in payload["tables"]["print_settings"]:
        del row["flow_ratio"], row["max_volumetric_mm3_s"]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name in src.namelist():
            if name != "backup.json":
                zf.writestr(name, src.read(name))
        zf.writestr("backup.json", json.dumps(payload))
    r = client.post("/api/backup", files={"file": ("a.zip", out.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/filaments/{f['id']}/settings").json()[0]["nozzle_temp_c"] == 215
