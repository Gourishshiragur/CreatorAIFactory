from __future__ import annotations

from fastapi.testclient import TestClient

from app.database.models import ContentProject, DiscoveredResource, DiscoverySource
from app.database.session import SessionLocal
from app.main import app


def test_long_hindi_screenplay_plan_and_storyboard_no_422_or_500():
    client = TestClient(app)
    long_hi = (
        "दृश्य 1 — सुनसान प्लेटफॉर्म नंबर 0 पर रात के दो बजे ठंडी हवा और कोहरा घड़ी की टिक-टिक में घुल रहा था। "
        * 14  # > 1,200 characters!
    )
    payload = {
        "prompt": long_hi,
        "category": "horror",
        "character_name": "Detective Vera",
        "environment": "night_horror",
        "aspect_ratio": "16:9",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
    }
    r1 = client.post("/api/animation/plan-duration", json=payload)
    assert r1.status_code == 200, r1.text
    dp = r1.json()
    assert dp["ok"] is True
    assert dp["recommended_duration_sec"] >= 120
    assert dp["planned_scenes_count"] >= 6

    r2 = client.post("/api/animation/storyboard-3d", json=payload)
    assert r2.status_code == 200, r2.text
    sb = r2.json()
    assert sb["scene_count"] >= 6
    assert sum(s["duration_sec"] for s in sb["scenes"]) == sb["total_duration_sec"]


def test_uuid_endpoints_do_not_throw_http_500():
    client = TestClient(app)
    db = SessionLocal()
    src_id = None
    res_id = None
    try:
        r_src = client.post("/api/providers/sources", json={
            "source_type": "github_search",
            "target": "unit_test_dummy_query_xyz",
            "label": "Test Source",
        })
        assert r_src.status_code == 200, r_src.text
        src_id = r_src.json()["id"]

        r_res = client.post("/api/providers/discovered", json={
            "name": "Test Custom Provider",
            "adapter_type": "openai_compatible",
            "capabilities": ["llm"],
        })
        assert r_res.status_code == 200, r_res.text
        res_id = r_res.json()["id"]
        assert r_res.json()["verification_status"] == "pending_verification"
        assert r_res.json()["production_enabled"] is False
    finally:
        if src_id:
            db.query(DiscoverySource).filter(DiscoverySource.id == src_id).delete()
        if res_id:
            db.query(DiscoveredResource).filter(DiscoveredResource.id == res_id).delete()
        db.commit()
        db.close()


def test_create_hindi_horror_project_preserves_screenplay_and_blender_engine():
    client = TestClient(app)
    db = SessionLocal()
    pid = None
    try:
        sp = "दृश्य 1: रात का स्टेशन। आदमी ने कहा, \"मैं फिर यहीं क्यों आ गया?\""
        r = client.post("/api/projects", json={
            "title": "Horror End-to-End Test",
            "topic": "एक सुनसान स्टेशन पर काली ट्रेन।",
            "screenplay_text": sp,
            "category": "horror",
            "language": "hi",
            "format_profile": "youtube_long",
            "duration_mode": "ai_decide",
            "animation_mode": "blender_bpy",
            "auto_produce": False,
        })
        assert r.status_code == 200, r.text
        proj = r.json()["project"]
        pid = proj["id"]
        assert proj["animation_mode"] == "blender_bpy"
        assert proj["language"] == "hi"
        assert proj["screenplay_text"] == sp
        assert proj["duration_target_sec"] >= 120
    finally:
        if pid:
            db.query(ContentProject).filter(ContentProject.id == pid).delete()
            db.commit()
        db.close()
