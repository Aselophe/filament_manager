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
