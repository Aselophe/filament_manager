"""Notes sur une impression (texte, évaluation de 1 à 10), et questions de fin : au plus trois, sans réponse = terminée."""
import sqlite3

import pytest

from app.db import SCHEMA_VERSION, connect
from ha_sensors import sensors
from test_prints import A2, finished, first_printer, follow, get, ha, history, prints, recent, remaining, settings, spool  # noqa: F401

pytest.importorskip("app.services.print_notes", reason="notes absentes de ce module")


@pytest.fixture
def auto(client, follow):  # noqa: F811
    settings(client, print_mode="auto")

    def run(name, status="finish", **more):
        follow(sensors("running", 50, 10, {A2: 10}, name=name))
        follow(sensors(status, 100 if status == "finish" else 50, 10, {A2: 10}, name=name, **more))
    return run


def put(client, print_id, **body):
    return client.put(f"/api/prints/{print_id}/note", json={"note": "", "score": None, **body})


def noted(client):
    p = history(client)["prints"][0]
    return p["note"], p["score"]


def test_note_and_score_are_optional_and_can_be_removed(client, auto):
    s = spool(client, "AMS1-2")
    auto("A")
    pid = recent(client)[0]["id"]
    assert noted(client) == (None, None)
    for body, expected in [({"note": "  un peu de fils \n", "score": 8}, ("un peu de fils", 8)), ({"score": 10}, (None, 10)),
                           ({"note": "propre"}, ("propre", None)), ({}, (None, None))]:
        assert put(client, pid, **body).status_code == 200
        assert noted(client) == expected
    assert remaining(client, s) == 990 and len(recent(client)) == 1  # noter n'est pas répondre


def test_bad_score_or_unknown_print_is_refused(client, auto):
    spool(client, "AMS1-2")
    auto("A")
    pid = recent(client)[0]["id"]
    for score in (0, 11, 7.5):
        assert put(client, pid, score=score).status_code == 400
    assert put(client, pid, note="x" * 2001).status_code == 400
    assert put(client, 999, score=5).status_code == 404


def test_note_follows_the_print_everywhere(client, auto):
    s = spool(client, "AMS1-2")
    auto("A")
    pid = recent(client)[0]["id"]
    put(client, pid, note="bien", score=9)
    assert (recent(client)[0]["note"], recent(client)[0]["score"]) == ("bien", 9)
    p, = get(client, f"/api/prints/by-spool/{s['id']}")["prints"]
    assert (p["note"], p["score"]) == ("bien", 9)
    client.post(f"/api/prints/{pid}/undo")
    assert (prints(client)[0]["note"], prints(client)[0]["score"]) == ("bien", 9)


def test_only_the_last_three_questions_stay_open(client, auto):
    spool(client, "AMS1-2")
    for name in "ABCDE":
        auto(name)
    assert [p["name"] for p in recent(client)] == ["E", "D", "C"]
    client.post(f"/api/prints/{recent(client)[0]['id']}/result", json={"result": "test"})
    assert [p["name"] for p in recent(client)] == ["D", "C"]  # fermées pour de bon : elles ne reviennent pas


def test_right_after_the_update_answering_does_not_bring_back_older_ones(client, auto):
    spool(client, "AMS1-2")
    for name in "ABCDE":
        auto(name)
    conn = connect(client.data_dir)
    conn.execute("DELETE FROM seen_prints")  # impressions d'avant : aucune n'avait été fermée
    conn.commit()
    conn.close()
    client.post(f"/api/prints/{recent(client)[0]['id']}/result", json={"result": "test"})
    assert [p["name"] for p in recent(client)] == ["D", "C"]


def test_a_print_not_removed_yet_never_disappears(client, auto):
    auto("Doute")  # aucune bobine notée
    spool(client, "AMS1-2")
    for name in "ABCD":
        auto(name)
    assert [p["name"] for p in prints(client)] == ["Doute"]
    assert [p["name"] for p in recent(client)] == ["D", "C", "B"]


def figures(client):
    return {k: v["count"] for k, v in history(client)["figures"].items() if v["count"]}


def test_without_an_answer_a_print_is_not_counted_as_successful(client, auto):
    s = spool(client, "AMS1-2")
    auto("A")
    pid = recent(client)[0]["id"]
    assert history(client)["prints"][0]["result"] == "sans_reponse" and figures(client) == {"sans_reponse": 1}
    assert get(client, "/api/stats/prints")["sans_reponse"]["grams"] == 10
    assert get(client, f"/api/prints/by-spool/{s['id']}")["prints"][0]["result"] == "sans_reponse"
    assert len(get(client, "/api/prints/history?result=sans_reponse")["prints"]) == 1
    assert get(client, "/api/prints/history?result=reussie")["prints"] == []
    assert client.post(f"/api/prints/{pid}/result", json={"result": "sans_reponse"}).status_code == 400
    client.post(f"/api/prints/{pid}/result", json={"result": "reussie"})
    assert figures(client) == {"reussie": 1}


def test_stopped_undone_or_noted_by_hand_have_a_result(client, auto):
    s = spool(client, "AMS1-2")
    auto("Arrêtée", "failed")
    assert figures(client) == {"ratee": 1}
    client.post("/api/prints", json={"name": "Main", "printer_id": None, "lines": [{"spool_id": s["id"], "grams": 5}]})
    auto("Annulée")
    pid = recent(client)[0]["id"]
    client.post(f"/api/prints/{pid}/undo")
    client.post(f"/api/prints/{pid}/apply", json={"lines": [{"spool_id": s["id"], "grams": 10}]})
    assert figures(client) == {"ratee": 1, "reussie": 2}


def test_backup_keeps_notes_and_missing_answers(client, auto):
    spool(client, "AMS1-2")
    auto("A")
    put(client, recent(client)[0]["id"], note="bien", score=9)
    archive = client.get("/api/backup").content
    put(client, recent(client)[0]["id"])
    assert client.post("/api/backup", files={"file": ("s.zip", archive, "application/zip")}).status_code == 200
    assert noted(client) == ("bien", 9) and figures(client) == {"sans_reponse": 1}


def test_migration_keeps_the_results_already_counted(client, auto):
    spool(client, "AMS1-2")
    auto("Avant")
    raw = sqlite3.connect(client.data_dir / "filaments.db")
    raw.executescript("DROP TABLE print_notes; DROP TABLE unanswered_prints; PRAGMA user_version = 18;")
    raw.close()
    conn = connect(client.data_dir)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    conn.close()
    assert figures(client) == {"reussie": 1}
