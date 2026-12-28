from __future__ import annotations

from unittest.mock import patch

from app.services.hybrid_animation_router import HybridAnimationRouter


def test_benchmark_covers_all_10_workloads_and_zero_budget():
    router = HybridAnimationRouter()
    bench = router.benchmark_local_workloads(run_probe=False)
    names = {w["workload"] for w in bench["workloads"]}
    expected = {
        "2d_animation", "3d_character_animation", "blender_rendering",
        "character_rigging", "facial_animation", "lip_sync",
        "image_generation", "video_generation", "voice_synthesis", "music_and_sfx",
    }
    assert expected.issubset(names)
    assert bench["budget_policy"]["budget_inr"] == 0.0
    assert bench["budget_policy"]["actual_cost_inr"] == 0.0
    assert bench["budget_policy"]["paid_providers_blocked"] is True


def test_router_never_silently_downgrades_horror_to_mannequins():
    router = HybridAnimationRouter()
    with patch("app.services.hybrid_animation_router.get_secret", return_value=""), patch.dict("os.environ", {"HF_TOKEN": "", "COLAB_VIDEO_API_URL": ""}):
        decision = router.route(category_id="horror", duration_sec=140, explicit_preference="auto", live_probe=False)
    assert decision["route_tier"] == "E_queue_waiting"
    assert decision["status"] == "authentication_required"
    assert decision["allow_silent_mannequin_downgrade"] is False
    assert decision["estimated_cost_inr"] == 0.0
    assert "mannequin" in decision["reason"].lower()


def test_router_selects_free_cloud_gpu_when_hf_token_configured():
    router = HybridAnimationRouter()

    def _fake_secret(field: str):
        return "hf_fake_token_for_unit_test" if field == "hf_token" else ""

    with patch("app.services.hybrid_animation_router.get_secret", side_effect=_fake_secret), patch.dict("os.environ", {"COLAB_VIDEO_API_URL": ""}):
        decision = router.route(category_id="horror", duration_sec=140, explicit_preference="auto", live_probe=False)
    assert decision["route_tier"] == "C_free_cloud_gpu"
    assert decision["status"] == "free_cloud_available"
    assert decision["selected_provider"] == "hf_zerogpu_video"
    assert decision["estimated_cost_inr"] == 0.0


def test_router_selects_local_2d_for_data_engineering_and_blender_for_kids():
    router = HybridAnimationRouter()
    de = router.route(category_id="data_engineering", duration_sec=300, live_probe=False)
    assert de["route_tier"] == "A_local_2d"
    assert de["status"] == "local_ready"

    kids = router.route(category_id="kids_animated_songs", duration_sec=150, live_probe=False)
    assert kids["route_tier"] in ("B_local_blender_3d", "A_local_2d")
    assert kids["requires_singing"] is True
    assert kids["estimated_cost_inr"] == 0.0


def test_orchestrator_queues_realistic_horror_instead_of_mannequin_downgrade():
    from app.database.session import SessionLocal
    from app.workflows.orchestrator import CAIFOrchestrator

    db = SessionLocal()
    orch = CAIFOrchestrator()
    # Skip earlier heavy steps so we test animation_auto directly
    completed = [
        "lead_orchestrator", "provider_intelligence", "research", "fact_check",
        "content_strategist", "scriptwriter_lyrics", "duration_planning",
        "storyboard", "character_design", "voice_tts", "music", "sound_design",
    ]
    try:
        with patch("app.services.hybrid_animation_router.get_secret", return_value=""), patch.dict(
            "os.environ", {"HF_TOKEN": "", "COLAB_VIDEO_API_URL": ""}
        ):
            out = orch.run_workflow(
                db=db,
                workspace_id="test",
                job_type="full_production",
                payload={"category": "horror", "animation_mode": "auto_best_quality", "duration_target_sec": 140},
                initial_state={"_completed_steps": completed, "planned_duration_sec": 140},
            )
        assert out["ok"] is False
        assert out["waiting_step"] == "animation_auto"
        assert "mannequin" in out["waiting_reason"].lower()
        assert out["context_state"]["hybrid_route"]["route_tier"] == "E_queue_waiting"
    finally:
        db.close()
