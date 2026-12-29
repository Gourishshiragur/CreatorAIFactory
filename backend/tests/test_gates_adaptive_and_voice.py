"""Tests for Requirement-Matching Gate, Universal Adaptive Strategy & 7-Emotion Voice Engine."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.database.models import AuditLog
from app.database.session import SessionLocal
from app.main import app
from app.services.audio_engine import AudioEngine
from app.services.duration_planner import DurationPlanner
from app.services.qa_service import QualityAssuranceService


def test_requirement_gate_blocks_father_son_slideshow_and_robotic_tts():
    qa = QualityAssuranceService()
    # Simulating the rejected father-and-son film proposal: slideshow + robotic voice + no sample
    res = qa.evaluate_requirement_matching_gate(
        user_request="Create a realistic emotional Hindi film of a father and his autistic son",
        requested_style="photorealistic_cinema",
        requested_duration_sec=240,
        requested_aspect="16:9",
        proposed_engine="2d_procedural",
        proposed_voice_engine="windows_sapi5",
        proposed_has_real_motion=False,
        proposed_is_slideshow=True,
        proposed_sample_verified=False,
        proposed_voice_sample_verified=False,
        language="hi",
        owner_approved_plan=False,
    )
    assert res["gate_passed"] is False
    assert res["can_start_full_production"] is False
    assert len(res["critical_failures"]) >= 3
    assert abs(sum(res["weights"].values()) - 1.0) < 1e-6

    # Passing path requires real motion, matching style, verified voice & visual samples, AND owner approval
    ok_res = qa.evaluate_requirement_matching_gate(
        user_request="Create a stylized 3D Hindi emotional Short of father and son",
        requested_style="stylised_3d",
        requested_duration_sec=30,
        proposed_engine="blender_bpy",
        proposed_voice_engine="gemini_free_tts",
        proposed_has_real_motion=True,
        proposed_is_slideshow=False,
        proposed_has_lip_sync=True,
        proposed_has_character_consistency=True,
        proposed_sample_verified=True,
        proposed_voice_sample_verified=True,
        proposed_music_verified=True,
        language="hi",
        owner_approved_plan=True,
    )
    assert ok_res["gate_passed"] is True
    assert ok_res["can_start_full_production"] is True
    assert ok_res["total_score"] >= 90.0


def test_universal_adaptive_strategy_all_four_categories_and_resume():
    dp = DurationPlanner()
    # 1. Short video -> Option A direct complete
    short_p = dp.plan_adaptive_production_strategy("Quick Hook", "horror", requested_duration_sec=4, model_max_clip_sec=4.0)
    assert short_p["strategy"] == "OPTION_A_DIRECT_COMPLETE"
    assert short_p["planned_scenes_count"] == 1

    # 2. Longer horror story -> Option B multi-scene + resume tracking
    horror_p = dp.plan_adaptive_production_strategy(
        "The Passenger at 2:17 AM", "horror", requested_duration_sec=60, model_max_clip_sec=4.0, completed_scene_indices=[1, 2, 3],
        character_ids=["rider_01", "ghost_01"], voice_identity="Charon",
    )
    assert horror_p["strategy"] == "OPTION_B_MULTI_SCENE_CONNECTED"
    assert horror_p["planned_scenes_count"] == 15
    assert horror_p["completed_scenes_count"] == 3
    assert horror_p["remaining_scenes_count"] == 12
    assert horror_p["next_resume_scene_index"] == 4
    assert horror_p["is_complete_film"] is False

    # 3. Kids animation story
    kids_p = dp.plan_adaptive_production_strategy("Count Firefly Stars", "kids_animated_stories", requested_duration_sec=40, model_max_clip_sec=5.0)
    assert kids_p["planned_scenes_count"] == 8

    # 4. Educational video
    edu_p = dp.plan_adaptive_production_strategy("SCD Type 2 Explained", "data_engineering", requested_duration_sec=120, model_max_clip_sec=10.0)
    assert edu_p["planned_scenes_count"] == 12


def test_seven_emotion_baritone_profiles_and_api_endpoints():
    ae = AudioEngine()
    for emo in ("horror", "whisper", "thriller", "emotional", "powerful_narration", "happy", "sad", "action"):
        assert emo in ae.EMOTIONAL_VOICE_PROFILES
        flt = ae.build_emotion_mastering_chain(emo)
        assert "loudnorm" in flt

    client = TestClient(app)
    g = client.post("/api/production/requirement-gate", json={
        "user_request": "realistic emotional Hindi film",
        "proposed_engine": "2d_procedural",
        "proposed_voice_engine": "windows_sapi5",
        "proposed_is_slideshow": True,
    })
    assert g.status_code == 200 and g.json()["gate_passed"] is False

    s = client.post("/api/production/adaptive-strategy", json={
        "title": "60s Horror",
        "category": "horror",
        "requested_duration_sec": 60,
        "model_max_clip_sec": 4.0,
    })
    assert s.status_code == 200 and s.json()["planned_scenes_count"] == 15


def test_father_autism_2d_cleanup_verified_and_audited():
    assert not Path(r"D:\projects\CreatorAIFactory\media\videos\father_autism_2d_hindi.mp4").exists()
    db = SessionLocal()
    try:
        log = db.query(AuditLog).filter(AuditLog.action == "cleanup_rejected_production", AuditLog.entity_id == "8d7968a3-8f53-448e-a1fb-006c11862563").first()
        assert log is not None
    finally:
        db.close()
