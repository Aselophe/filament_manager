"""Photo de la caméra à la fin d'une impression."""
import pytest

from conftest import ADDON_DIR

if not (ADDON_DIR / "app" / "services" / "print_photos.py").is_file():
    pytest.skip("module sans photo de fin d'impression", allow_module_level=True)

from app.services import print_pictures, prints as watcher  # noqa: E402
from ha_sensors import media, sensors  # noqa: E402
from test_prints import BLUE, CAMERA, RED, color_of, cover, drawing, follow, get, ha, history, opened, prints, settings, spool  # noqa: E402,F401  (fixtures)

GREY = (90, 90, 90)


def shoot(ha, color=GREY, size=(1920, 1080)):
    ha.files[CAMERA] = drawing(size, color, "RGB")


def asked(ha):
    return [a[0] for a in ha.asked].count(CAMERA)


def end(follow, status="finish", progress=100, name="Casque", **of):
    follow(sensors("running", 60, 40, name=name) + media(**of))
    follow(sensors(status, progress, 40, name=name) + media(**of))


@pytest.mark.parametrize("status,progress", [("finish", 100), ("failed", 60)])
def test_photo_is_taken_once_when_the_print_ends(client, ha, follow, status, progress):
    shoot(ha)
    end(follow, status, progress)
    p, = prints(client)
    r = client.get("/" + p["photo"])
    assert opened(r).size == (960, 540) and r.headers["content-type"] == "image/jpeg" and "max-age" in r.headers["cache-control"]
    follow(sensors(status, progress, 40, name="Casque") + media())
    assert asked(ha) == 1
    assert client.post(f"/api/prints/{p['id']}/ignore").status_code == 200
    assert history(client)["prints"][0]["photo"] == p["photo"]


def test_model_picture_and_photo_stay_apart(client, ha, follow):
    follow(sensors("running", 60, 40, name="Casque") + cover(ha, RED))
    shoot(ha, BLUE)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    p, = prints(client)
    assert color_of(client, p["picture"]) == RED
    r, g, b = color_of(client, p["photo"])
    assert b > 150 and r < 60


@pytest.mark.parametrize("first", [None, b"pas une image", drawing((640, 360), (2, 2, 2), "RGB")])
def test_photo_that_fails_is_tried_again(client, ha, follow, first):
    """Caméra muette, ou lumière éteinte : l'impression est enregistrée sans attendre, et la photo reprise au tour suivant."""
    if first:
        ha.files[CAMERA] = first
    end(follow)
    p, = prints(client)
    assert p["photo"] is None and client.get(f"/api/prints/{p['id']}/photo").status_code == 404
    shoot(ha)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    assert prints(client)[0]["photo"]


def test_no_photo_long_after_the_end(client, ha, follow, monkeypatch):
    """La pièce a peut-être été retirée."""
    end(follow)
    now = watcher.time.time()
    monkeypatch.setattr(watcher.time, "time", lambda: now + 200)
    shoot(ha)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    assert prints(client)[0]["photo"] is None and asked(ha) == 1


def test_no_photo_of_an_end_seen_after_a_gap(client, ha, follow, monkeypatch):
    shoot(ha)
    follow(sensors("running", 60, 40, name="Casque") + media())
    now = watcher.time.time()
    monkeypatch.setattr(watcher.time, "time", lambda: now + 200)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    assert prints(client)[0]["photo"] is None and asked(ha) == 0


def test_next_print_is_not_taken_for_the_one_before(client, ha, follow):
    end(follow)
    shoot(ha)
    follow(sensors("running", 5, 40, name="Vase") + media())
    assert prints(client)[0]["photo"] is None and asked(ha) == 1


def test_printer_without_camera(client, ha, follow):
    end(follow, camera="unavailable")
    assert prints(client)[0]["photo"] is None and asked(ha) == 0


def test_photo_follows_the_rules_of_pictures(client, ha, follow, monkeypatch):
    follow(sensors("running", 60, 40, name="Casque") + cover(ha, RED))
    shoot(ha)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    p, = prints(client)
    files = {f.name: f.stat().st_size for f in (client.data_dir / "prints").iterdir()}
    assert len(files) == 2
    images = get(client, "/api/prints/storage")["images"]
    assert images == {"count": 2, "bytes": sum(files.values()), "clearable": 0, "clearable_bytes": 0}  # à valider : gardées
    client.post(f"/api/prints/{p['id']}/ignore")
    assert client.delete("/api/prints/storage/pictures?confirmed=2").status_code == 200
    assert list((client.data_dir / "prints").iterdir()) == []
    assert history(client)["prints"][0]["photo"] is None


def test_photo_leaves_with_its_print(client, ha, follow, monkeypatch):
    shoot(ha)
    end(follow)
    client.post(f"/api/prints/{prints(client)[0]['id']}/ignore")
    print_pictures.restored(client.data_dir)  # les images sans impression ne sont alors pas supprimées
    later = print_pictures.date(2099, 1, 1)
    monkeypatch.setattr(print_pictures, "_today", lambda: later)
    assert client.put("/api/prints/storage", json={"history": "1", "confirmed": 10}).status_code == 200
    assert [f.name for f in (client.data_dir / "prints").iterdir()] == [print_pictures.RESTORED]


def test_trouble_with_the_photo_changes_nothing_else(client, ha, follow, monkeypatch):
    from app.services import print_photos
    monkeypatch.setattr(print_photos, "take", lambda *a: 1 / 0)
    shoot(ha)
    end(follow)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    assert len(prints(client)) == 1


def test_question_about_a_print_already_removed_shows_both(client, ha, follow):
    if not (ADDON_DIR / "app" / "static" / "js" / "print-done.js").is_file():
        pytest.skip("module sans retrait automatique d'office")
    spool(client, "AMS1-2")
    settings(client, print_mode="auto")
    follow(sensors("running", 60, 40, {"AMS 1 Tray 2": 40}, name="Casque") + cover(ha, RED))
    shoot(ha)
    follow(sensors("finish", 100, 40, {"AMS 1 Tray 2": 40}, name="Casque") + media())
    home = get(client, "/api/prints")
    assert home["pending"] == []
    p, = home["recent"]
    assert color_of(client, p["picture"]) == RED and p["photo"]


def test_photo_is_not_given_to_the_print_before(client, ha, follow):
    """« Casque » finit, puis « Vase » démarre et s'arrête aussitôt, entre deux lectures : le plateau n'est plus celui de « Casque »."""
    shoot(ha)
    follow(sensors("running", 95, 40, name="Casque") + media())
    follow(sensors("failed", 0, 10, name="Vase") + media())
    assert [(p["name"], p["photo"]) for p in prints(client)] == [("Casque", None)]


def test_backup_restored_while_the_camera_answers(client, ha, follow, monkeypatch):
    """Un autre passé reprend le même numéro : pas de photo pour lui, et le suivi effacé ne revient pas."""
    from app.db import connect
    follow(sensors("running", 60, 40, name="Casque") + media())

    def slow(entity):
        conn = connect(client.data_dir)
        conn.execute("UPDATE prints SET name = 'Ancienne', ended_at = '2026-01-01T10:00:00'")
        conn.commit()
        conn.close()
        (client.data_dir / watcher.STATE_FILE).unlink()
        return drawing((960, 540), GREY, "RGB")
    monkeypatch.setattr(print_pictures, "camera_still", slow)
    follow(sensors("finish", 100, 40, name="Casque") + media())
    assert prints(client)[0]["photo"] is None
    assert not (client.data_dir / watcher.STATE_FILE).exists()


def test_limit_counts_prints_not_files(tmp_path, monkeypatch):
    monkeypatch.setattr(print_pictures, "MOST", 2)
    found = [print_pictures.Picture(tmp_path / f"{r}{k}", 1, r, False, "2026-01-01", {1}) for r in range(3) for k in "ab"]
    assert [p.rank for p in print_pictures.kept(found, {1}, [], "auto")] == [0, 0, 1, 1]
