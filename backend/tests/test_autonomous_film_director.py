from pathlib import Path

from fastapi.testclient import TestClient

from app.database.models import CharacterProfile, ContentProject, ProductionJob
from app.database.session import SessionLocal
from app.main import app
from app.services.autonomous_film_director import (
    check_antigravity_independence,
    parse_film_request,
    run_autonomous_film_director,
)


def test_parse_film_request_genres_languages_and_durations():
    p = parse_film_request(
        "Create a 5-minute realistic cinematic Hindi horror film about a passenger on an isolated road who discovers a ghost is riding behind him."
    )
    assert p["genre"] == "horror"
    assert p["language"] == "hi"
    assert p["requested_duration_sec"] == 300
    assert p["camera_system"] == "sony_venice"
    assert p["music_mood"] == "horror"

    k = parse_film_request("Make a 2-minute kids nursery rhyme song in English")
    assert k["genre"] == "kids_animated_songs" and k["requires_real_singing"] is True and k["requested_duration_sec"] == 120

    de = parse_film_request("Create a 4-minute Kannada Data Engineering tutorial about PySpark")
    assert de["genre"] == "data_engineering" and de["language"] == "kn" and de["requested_duration_sec"] == 240


def test_antigravity_independence_report():
    r = check_antigravity_independence()
    assert r["caif_depends_on_antigravity"] is False
    assert r["external_ui_automation_allowed"] is False


def test_end_to_end_autonomous_director_no_slideshow_substitution():
    db = SessionLocal()
    created_pid = None
    created_job_id = None
    try:
        res = run_autonomous_film_director(
            db,
            prompt="Create a 5-minute realistic cinematic Hindi horror film about a passenger on an isolated road who discovers a ghost is riding behind him.",
            title="__Test 217 Autonomous Director__",
            enable_network_research=False,
            allow_local_fallback=False,
        )
        assert res["ok"] is True
        created_pid = res["project_id"]
        created_job_id = res["compute_job"]["job_id"]
        assert res["planned_total_duration_sec"] >= 280
        assert res["shot_count"] >= 35
        assert Path(res["production_bible_path"]).is_file()
        assert Path(res["shot_plan_path"]).is_file()
        assert res["antigravity_connector"]["caif_depends_on_antigravity"] is False

        # Re-running with same project_id prevents duplicate job!
        res2 = run_autonomous_film_director(
            db,
            prompt="Create a 5-minute realistic cinematic Hindi horror film about a passenger on an isolated road who discovers a ghost is riding behind him.",
            title="__Test 217 Autonomous Director__",
            project_id=created_pid,
            enable_network_research=False,
            allow_local_fallback=False,
        )
        assert res2["compute_job"]["duplicate_prevented"] is True
        assert res2["compute_job"]["job_id"] == created_job_id
    finally:
        db.rollback()
        if created_job_id:
            j = db.query(ProductionJob).filter(ProductionJob.id == created_job_id).first()
            if j:
                db.delete(j)
            db.flush()
        if created_pid:
            for j in db.query(ProductionJob).filter(ProductionJob.project_id == created_pid).all():
                db.delete(j)
            for c in db.query(CharacterProfile).filter(CharacterProfile.project_id == created_pid).all():
                db.delete(c)
            db.flush()
            p = db.query(ContentProject).filter(ContentProject.id == created_pid).first()
            if p:
                db.delete(p)
        db.commit()
        db.close()


def test_film_studio_api_endpoints():
    client = TestClient(app)
    a = client.get("/api/film-studio/antigravity-status")
    assert a.status_code == 200 and a.json()["caif_depends_on_antigravity"] is False
