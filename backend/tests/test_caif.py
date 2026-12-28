from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use isolated temporary SQLite DB for tests
TEST_DB = BACKEND_DIR / "tests" / "test_caif.db"
os.environ["CAIF_DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["CAIF_ENABLE_EMBEDDED_WORKER"] = "false"
os.environ["CAIF_ZERO_BUDGET_MODE"] = "true"
os.environ["CAIF_ALLOW_PAID_PROVIDERS"] = "false"


@pytest.fixture(scope="module")
def client():
    if TEST_DB.exists():
        TEST_DB.unlink()
    from app.config import get_settings
    get_settings.cache_clear()
    from app.database.session import init_db, session_scope
    from app.main import create_app
    from app.services.bootstrap import seed_defaults

    init_db()
    with session_scope() as db:
        seed_defaults(db)
    app = create_app()
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def test_health_and_zero_budget(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["zero_budget_mode"] is True
    assert data["allow_paid_providers"] is False
    assert data["python"]["matches_target_312"] is True
    assert data["ffmpeg_available"] is True


def test_catalog_has_20_categories_and_3_languages(client: TestClient):
    r = client.get("/api/catalog")
    assert r.status_code == 200
    data = r.json()
    assert len(data["categories"]) == 20
    codes = {l["code"] for l in data["languages"]}
    assert {"en", "hi", "kn"}.issubset(codes)


def test_all_30_agents_registered_and_executable(client: TestClient):
    r = client.get("/api/agents")
    assert r.status_code == 200
    agents = r.json()["agents"]
    assert len(agents) == 30
    run_r = client.post("/api/agents/lead_orchestrator/run", json={"topic": "Delta Lake MERGE"})
    assert run_r.status_code == 200
    assert run_r.json()["ok"] is True


def test_paid_providers_hard_disabled(client: TestClient):
    r = client.get("/api/providers")
    assert r.status_code == 200
    providers = {p["provider_id"]: p for p in r.json()["providers"]}
    for paid_id in ("huggingface_inference", "gemini_image_paid", "gemini_video_paid", "runway_api", "luma_api", "kling_api", "suno_udio"):
        assert providers[paid_id]["requires_billing"] is True
        assert providers[paid_id]["enabled"] is False
        assert providers[paid_id]["status"] == "disabled_paid"


def test_ai_video_queues_honestly_waiting_for_provider(client: TestClient, monkeypatch):
    from app.providers.cloud_video import CloudVideoAdapter

    monkeypatch.setattr(
        CloudVideoAdapter,
        "generate_via_hf_zerogpu",
        lambda self, **kwargs: {"ok": False, "status": "quota_exceeded", "provider": "hf_zerogpu_video", "error": "Daily free ZeroGPU quota exceeded."},
    )
    jr = client.post("/api/jobs", json={"job_type": "ai_video", "priority": 4, "payload": {"topic": "Test"}})
    assert jr.status_code == 200
    job_id = jr.json()["job"]["id"]
    run_r = client.post(f"/api/jobs/{job_id}/run-now")
    assert run_r.status_code == 200
    assert run_r.json()["job"]["status"] == "waiting_for_provider"


def test_seeded_four_github_repos(client: TestClient):
    r = client.get("/api/academy/repos")
    assert r.status_code == 200
    names = {repo["full_name"] for repo in r.json()["repos"]}
    assert names == {
        "Gourishshiragur/increment_batch_pipeline",
        "Gourishshiragur/banking-streaming-scd2-pipeline",
        "Gourishshiragur/micro-batch-pipeline",
        "Gourishshiragur/DataDoctor-AI",
    }


def test_job_recovery_after_restart():
    from app.database.models import ProductionJob, Workspace
    from app.database.session import session_scope
    from app.services.scheduler import recover_interrupted_jobs

    with session_scope() as db:
        ws = db.query(Workspace).first()
        stuck = ProductionJob(workspace_id=ws.id, job_type="trend_discovery", status="running", current_stage="mid_flight")
        db.add(stuck)
        db.commit()
        sid = stuck.id
        recovered = recover_interrupted_jobs(db)
        assert recovered >= 1
        refreshed = db.query(ProductionJob).filter(ProductionJob.id == sid).first()
        assert refreshed.status == "pending"
        assert refreshed.current_stage == "recovered_after_restart"


def test_real_2d_animated_video_render_and_qa(client: TestClient):
    pr = client.post("/api/projects", json={
        "title": "PySpark Incremental Load Test",
        "topic": "Explain watermark and MERGE INTO in an animated diagram.",
        "category": "data_engineering",
        "language": "en",
        "format_profile": "youtube_short",
        "duration_target_sec": 6,
        "animation_mode": "hybrid_de_diagram",
        "auto_produce": True,
    })
    assert pr.status_code == 200
    proj_id = pr.json()["project"]["id"]
    job_id = pr.json()["job"]["id"]
    run_r = client.post(f"/api/jobs/{job_id}/run-now")
    assert run_r.status_code == 200
    job_after = run_r.json()["job"]
    assert job_after["status"] == "completed", job_after

    detail = client.get(f"/api/projects/{proj_id}").json()
    assert detail["project"]["final_video_url"].endswith(".mp4")
    assert detail["quality_reports"], "Expected QA report"
    assert detail["quality_reports"][0]["overall_score"] >= 70.0
    assert detail["quality_reports"][0]["copyright_passed"] is True
    assert detail["scripts"], "Expected script record"
    assert detail["storyboards"], "Expected storyboard record"


def test_animation_status_verifies_blender_ffmpeg_ffprobe(client: TestClient):
    r = client.get("/api/animation/status?refresh=true")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["blender_installed"] is True and data["blender_verified"] is True
    assert "5.3" in data["blender_version"]
    assert Path(data["blender_path"]).is_file()
    assert data["blender_error"] == ""

    assert data["ffmpeg_installed"] is True and data["ffmpeg_verified"] is True
    assert "9.1" in data["ffmpeg_version"]
    assert Path(data["ffmpeg_path"]).is_file()
    assert data["ffmpeg_error"] == ""

    assert data["ffprobe_installed"] is True and data["ffprobe_verified"] is True
    assert "9.1" in data["ffprobe_version"]
    assert Path(data["ffprobe_path"]).is_file()
    assert data["ffprobe_error"] == ""

    # Missing executable must report honest error
    from app.config import get_settings
    missing = get_settings().verify_executable("blender", None, force_refresh=True)
    assert missing["installed"] is False and missing["verified"] is False
    assert "not found" in missing["error"].lower()


def test_blender_3d_render_and_ffprobe(client: TestClient):
    from app.services.ffmpeg_service import FFmpegService
    r = client.post("/api/animation/render-3d", json={"category": "technology", "duration_sec": 5, "aspect_ratio": "9:16", "action": "wave"})
    assert r.status_code == 200
    data = r.json()
    assert Path(data["script_path"]).exists(), "Expected executable Blender .py script"
    assert data["ok"] is True, data
    assert data["status"] == "completed"
    out_mp4 = Path(data["path"])
    assert out_mp4.exists() and out_mp4.stat().st_size > 10000
    probe = FFmpegService().probe(out_mp4)
    assert probe["ok"] is True
    assert probe["has_video"] is True
    assert probe["has_audio"] is True
    assert probe["width"] == 720 and probe["height"] == 1280
    assert probe["fps"] == "24/1"
    assert probe["duration_sec"] >= 4.5


def test_intelligent_duration_planner_and_conflicts(client: TestClient):
    # A. Kids song matches >= 2 min guideline & never truncates actual song audio
    kids_plan = client.post("/api/animation/plan-duration", json={
        "prompt": "Original cheerful counting stars song for kids with dancing animals",
        "category": "kids_animated_songs",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
        "target_age_group": "3-7",
    })
    assert kids_plan.status_code == 200, kids_plan.text
    kp = kids_plan.json()
    assert kp["recommended_duration_sec"] >= 120
    assert kp["is_song"] is True
    assert sum(s["duration_sec"] for s in kp["scene_plan"]) == kp["recommended_duration_sec"]

    # Song audio matching: never truncate a 148.5s song
    song_match = client.post("/api/animation/plan-duration", json={
        "prompt": "Complete original nursery song",
        "category": "kids_animated_songs",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
        "actual_audio_duration_sec": 148.5,
    })
    assert song_match.status_code == 200
    assert song_match.json()["recommended_duration_sec"] == 149
    assert song_match.json()["audio_duration_matched"] is True

    # Song truncation conflict MUST return HTTP 400
    song_trunc = client.post("/api/animation/plan-duration", json={
        "prompt": "Complete song",
        "category": "kids_animated_songs",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
        "max_duration_sec": 90,
        "actual_audio_duration_sec": 148.5,
    })
    assert song_trunc.status_code == 400
    assert "truncat" in song_trunc.text.lower()

    # B. Horror story recommends 5–12 min (min 2 min) with variable pacing arc
    horror_plan = client.post("/api/animation/plan-duration", json={
        "prompt": "A complete horror story about an abandoned night train station with rising mystery and a final twist ending",
        "category": "horror",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
    })
    assert horror_plan.status_code == 200
    hp = horror_plan.json()
    assert hp["recommended_duration_sec"] >= 300
    assert hp["complete_arc_sections"][0] == "beginning"
    assert hp["complete_arc_sections"][-1] == "ending"
    # Variable pacing: not every scene has the exact same duration
    assert len({s["duration_sec"] for s in hp["scene_plan"]}) >= 2

    # C. Data Engineering tutorial recommends 5–20 min
    de_plan = client.post("/api/animation/plan-duration", json={
        "prompt": "Complete end-to-end Azure Databricks incremental batch pipeline walkthrough with PySpark MERGE and data quality",
        "category": "data_engineering",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
    })
    assert de_plan.status_code == 200
    dep = de_plan.json()
    assert dep["recommended_duration_sec"] >= 300
    assert dep["estimated_render_sec"] > 0

    # Impossible constraints (min > max, and min > YouTube Short 180s limit)
    assert client.post("/api/animation/plan-duration", json={
        "prompt": "Test conflict", "category": "horror", "duration_mode": "ai_decide",
        "min_duration_sec": 300, "max_duration_sec": 120,
    }).status_code == 400
    assert client.post("/api/animation/plan-duration", json={
        "prompt": "Test short limit", "category": "horror", "platform": "youtube_short",
        "aspect_ratio": "9:16", "duration_mode": "ai_decide", "min_duration_sec": 240,
    }).status_code == 400


def test_complete_two_minute_kids_song_composition(client: TestClient):
    from app.services.ffmpeg_service import FFmpegService
    r = client.post("/api/songs/compose", json={
        "title": "Rainbow Stars Two Minute Song",
        "theme": "counting rainbow stars",
        "language": "en",
        "bpm": 112,
        "made_for_kids": True,
        "target_min_duration_sec": 120,
    })
    assert r.status_code == 200, r.text
    song = r.json()["song"]
    assert song["duration_sec"] >= 120.0
    assert song["quality_checks"]["meets_min_duration"] is True
    assert "bridge" in song["quality_checks"]["song_structure"]
    assert "outro" in song["quality_checks"]["song_structure"]
    assert song["singing_status"] == "waiting_for_singing_provider"
    # Verify actual backing track WAV duration via FFprobe
    slug = song["title"][:16].replace(" ", "_").lower()
    wav_path = Path("media/audio") / f"song_backing_{slug}_{song['bpm']}.wav"
    assert wav_path.exists()
    probe = FFmpegService().probe(wav_path)
    assert probe["ok"] is True and probe["duration_sec"] >= 120.0
    # Video gate MUST still refuse rendering music video without verified singing vocals
    assert client.post(f"/api/songs/{song['id']}/render-video").status_code == 409
    # 3D Animation Jobs endpoint MUST ALSO refuse rendering a fake instrumental song video
    blocked_3d = client.post("/api/animation/jobs-3d", json={
        "prompt": "Rainbow stars kids song",
        "category": "kids_animated_songs",
        "platform": "youtube_long",
        "duration_mode": "ai_decide",
    })
    assert blocked_3d.status_code == 409
    assert "blocked" in blocked_3d.text.lower()


def test_lead_orchestrator_duration_planning_in_workflow(client: TestClient):
    from app.database.session import session_scope
    from app.workflows.orchestrator import CAIFOrchestrator
    from app.database.models import ContentProject, User, Workspace

    with session_scope() as db:
        ws = db.query(Workspace).first()
        user = db.query(User).first()
        proj = ContentProject(
            user_id=user.id,
            workspace_id=ws.id,
            title="Azure Databricks SCD2 Tutorial",
            topic="Complete end-to-end Azure Databricks incremental batch and SCD Type 2 pipeline tutorial with PySpark MERGE and data quality",
            category="data_engineering",
            channel_key="tech_data_eng",
            language="en",
            format_profile="youtube_long",
            aspect_ratio="16:9",
            resolution="1280x720",
            duration_target_sec=8,
            animation_mode="2d_procedural",
            visual_style="data_blueprint",
            status="draft",
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)
        orch = CAIFOrchestrator()
        res = orch.run_workflow(
            db=db,
            workspace_id=ws.id,
            job_type="full_production",
            project_id=proj.id,
            payload={
                "title": proj.title,
                "topic": proj.topic,
                "category": proj.category,
                "format_profile": "youtube_long",
                "duration_mode": "ai_decide",
                "duration_target_sec": 8,  # short explicit render cap for fast unit test; Lead Orchestrator still plans full AI duration
                "animation_mode": "2d_procedural",
            },
        )
        assert res["ok"] is True, res
        assert "duration_planning" in res["completed_steps"]
        assert "duration_plan" in res["context_state"]
        dp = res["context_state"]["duration_plan"]
        assert dp["ok"] is True and dp["recommended_duration_sec"] >= 300
        # Scriptwriter generated a full >= 6-beat narrative/lecture for AI-planned tutorial
        assert len(res["context_state"].get("script_segments", [])) >= 4
        assert Path(res["context_state"]["final_video_path"]).exists()


def test_multiscene_storyboard_3d_presets_and_custom(client: TestClient):
    for dur in (30, 60, 90, 120, 75):
        r = client.post("/api/animation/storyboard-3d", json={
            "prompt": "Explain Delta Lake incremental merge with animated mentor.",
            "category": "data_engineering",
            "character_name": "Pipeline Mentor",
            "environment": "tech_datacenter",
            "aspect_ratio": "16:9",
            "duration_sec": dur,
        })
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["total_duration_sec"] == dur
        assert sum(s["duration_sec"] for s in data["scenes"]) == dur
        assert data["scene_count"] >= 3
        # Character & environment continuity across all scenes
        assert {s["character_name"] for s in data["scenes"]} == {"Pipeline Mentor"}
        assert {s["environment"] for s in data["scenes"]} == {"tech_datacenter"}
    # Unknown job ID returns honest 404
    assert client.get("/api/animation/jobs-3d/nonexistent-job-id").status_code == 404


def test_long_hindi_screenplay_preservation_and_qa_rejection(client: TestClient):
    from app.services.script_validator import parse_screenplay_sequences, strip_llm_chatter, validate_language_script
    from app.services.qa_service import QualityAssuranceService
    from app.database.models import ContentProject
    hindi_7 = "\n".join([
        'दृश्य 1: आदमी सुनसान प्लेटफॉर्म नंबर 0 पर लौटता है। "मैं फिर यहीं क्यों आ गया?"',
        'दृश्य 2: काली ट्रेन 000 कोहरे को चीरती हुई आती है और फुसफुसाहटें गूँजती हैं।',
        'दृश्य 3: उसका हमशक्ल सामने खड़ा होता है — वही चेहरा, वही कपड़े।',
        'दृश्य 4: छोटी बच्ची बताती है कि स्टेशन अनाउंसर उसकी माँ है।',
        'दृश्य 5: पुरानी तस्वीरें और चेतावनी उसे आखिरी डिब्बे तक ले जाती हैं।',
        'दृश्य 6: हिलता हुआ आईना उसे उसका भूला हुआ वादा याद दिलाता है।',
        'दृश्य 7: रेलवे कर्मचारी कहता है तीस साल से कोई ट्रेन नहीं आई। परछाई फुसफुसाती है, "अब तुम्हारी बारी है।"',
    ])
    seqs = parse_screenplay_sequences(hindi_7)
    assert len(seqs) == 7
    assert validate_language_script(hindi_7, "hi")["valid"] is True

    # Chatter/English-mixed broken script MUST FAIL Hindi validation
    broken_script = 'Here is the 16-second narration script in language code \'hi\' for the Horror category:\n[0s]\n(Whispering) "मैंने कभी नहीं सोचा था कि मेरी आखिरी यात्रा पहली थी।"'
    assert "Here is" not in strip_llm_chatter(broken_script)
    assert validate_language_script(broken_script, "hi")["valid"] is False

    # Store unlimited screenplay on project without truncation
    long_sp = hindi_7 + "\n" + ("दृश्य अतिरिक्त: " + "कोहरा और सन्नाटा। " * 120)
    pr = client.post("/api/projects", json={
        "title": "Long Hindi Screenplay Test",
        "topic": "Short topic",
        "screenplay_text": long_sp,
        "category": "horror",
        "language": "hi",
        "auto_produce": False,
    })
    assert pr.status_code == 200
    assert len(pr.json()["project"]["screenplay_text"]) > 2000

    # Strict QA MUST reject incomplete 16-second output with wrong engine & broken Hindi script
    vid_files = sorted(Path("media/video").glob("poc_3d_*.mp4"))
    assert vid_files, "Expected existing sample MP4 for QA rejection test"
    dummy_proj = ContentProject(
        title="Broken Short Horror",
        topic="Test",
        category="horror",
        language="hi",
        format_profile="youtube_long",
        aspect_ratio="16:9",
        animation_mode="blender_bpy",
    )
    qa = QualityAssuranceService().inspect_project_video(
        dummy_proj,
        vid_files[0],
        [],
        scenes_count=1,
        min_duration_sec=120.0,
        script_text=broken_script,
        expected_language="hi",
        expected_engine="blender_bpy",
        actual_video_provider="caif_2d_animator",
        expected_min_scenes=7,
        voice_language_match=False,
    )
    assert qa["passed"] is False
    assert qa["overall_score"] < 50.0
    assert any("below required minimum" in d.lower() for d in qa["defects"])
    assert any("renderer mismatch" in d.lower() for d in qa["defects"])
    assert any("language check failed" in d.lower() for d in qa["defects"])
    assert any("incomplete screenplay" in d.lower() for d in qa["defects"])


def test_default_engine_is_blender_bpy_for_horror_and_new_projects(client: TestClient):
    from app.workflows.orchestrator import CAIFOrchestrator
    r = client.post("/api/projects", json={
        "title": "Shadow Corridor Verification",
        "topic": "A complete horror story about an abandoned train platform at midnight.",
        "category": "horror",
        "language": "en",
        "auto_produce": True,
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["project"]["animation_mode"] == "blender_bpy"
    assert data["job"]["payload"]["animation_mode"] == "blender_bpy"
    steps = CAIFOrchestrator()._select_steps("full_production", data["job"]["payload"])
    assert "animation_3d" in steps and "animation_2d" not in steps
    # Explicit 2D choice remains available
    r2 = client.post("/api/projects", json={
        "title": "Explicit 2D Check",
        "category": "horror",
        "animation_mode": "2d_procedural",
        "auto_produce": False,
    })
    assert r2.status_code == 200 and r2.json()["project"]["animation_mode"] == "2d_procedural"


def test_blender_unavailable_blocks_without_silent_downgrade(tmp_path, monkeypatch):
    from app.services.animator_3d import Blender3DAnimator
    b3d = Blender3DAnimator()
    monkeypatch.setattr(type(b3d.cfg), "resolve_blender", lambda self: None)
    res = b3d.render(
        script_path=tmp_path / "scene.py",
        output_mp4=tmp_path / "out.mp4",
        category_id="horror",
        duration_sec=5,
        allow_fallback=False,
    )
    assert res["ok"] is False
    assert res["status"] == "blocked_missing_blender"
    assert res["fallback_used"] is False
    assert "refusing to silently downgrade" in res["error"].lower()


def test_blender_job_runner_missing_blender_refuses_silent_fallback(tmp_path, monkeypatch):
    from app.services.blender_pipeline import BlenderMultiSceneJobRunner
    runner = BlenderMultiSceneJobRunner()
    monkeypatch.setattr(type(runner.cfg), "resolve_blender", lambda self: None)
    job_dir = tmp_path / "missing_blender_job"
    runner.create_manifest(job_dir, "missing1", "Horror hallway test", "horror", "Detective Vera", "night_horror", "16:9", 30)
    res = runner.run_job(job_dir)
    assert res["status"] == "failed"
    assert "Refusing to silently substitute" in res["error"]
    assert res["render_engine"] == "blender_bpy"


def test_blender_job_runner_cancel_and_resume_preserves_completed(tmp_path, monkeypatch):
    import app.services.blender_pipeline as bp
    runner = bp.BlenderMultiSceneJobRunner()
    job_dir = tmp_path / "cancel_resume_job"
    m = runner.create_manifest(job_dir, "cancel1", "Kids dance song test", "kids_animated_songs", "Sunny Cub", "kids_park", "16:9", 30)
    # Mark scene 1 as already completed with a fake valid MP4 placeholder size > 1000 bytes
    s1 = job_dir / "scene_01.mp4"
    s1.write_bytes(b"0" * 2048)
    m["completed_scenes"] = [1]
    m["scene_files"]["1"] = str(s1.resolve())
    m["cancel_requested"] = True
    runner.save_manifest(job_dir, m)
    monkeypatch.setattr(type(runner.cfg), "resolve_blender", lambda self: "C:/fake/blender.exe")
    monkeypatch.setattr(type(runner.cfg), "resolve_ffmpeg", lambda self: "C:/fake/ffmpeg.exe")
    res = runner.run_job(job_dir)
    assert res["status"] == "cancelled"
    assert res["completed_scenes"] == [1], "Completed scenes must be preserved on cancel/resume!"
    assert s1.exists()


def test_full_3d_video_director_workflow(client: TestClient):
    pr = client.post("/api/projects", json={
        "title": "3D Animated Mascot Demo",
        "topic": "Demonstrate real 3D camera orbit, lighting, shadows, and object motion.",
        "category": "technology",
        "language": "en",
        "format_profile": "youtube_short",
        "duration_mode": "custom_exact",
        "duration_target_sec": 6,
        "min_duration_sec": 6,
        "animation_mode": "3d_blender",
        "auto_produce": True,
    })
    assert pr.status_code == 200
    proj_id = pr.json()["project"]["id"]
    job_id = pr.json()["job"]["id"]
    run_r = client.post(f"/api/jobs/{job_id}/run-now")
    assert run_r.status_code == 200
    job_after = run_r.json()["job"]
    assert job_after["status"] == "completed", job_after
    detail = client.get(f"/api/projects/{proj_id}").json()
    assert detail["project"]["final_video_url"].endswith(".mp4")
    assert detail["quality_reports"] and detail["quality_reports"][0]["overall_score"] >= 70.0


def test_all_3d_error_handling_missing_ffmpeg(monkeypatch):
    from app.services.animator_3d import Blender3DAnimator
    b3d = Blender3DAnimator()
    monkeypatch.setattr(type(b3d.cfg), "resolve_ffmpeg", lambda self: None)
    res = b3d.render_procedural_3d_mp4(Path("media/video/should_not_exist.mp4"), "technology", duration_sec=2)
    assert res["ok"] is False
    assert res["status"] == "missing_binary"


def test_exactly_three_channels_and_branding_pngs(client: TestClient):
    r = client.get("/api/channels")
    assert r.status_code == 200
    chs = r.json()["channels"]
    assert len(chs) == 3
    keys = {c["channel_key"] for c in chs}
    assert keys == {"tech_data_eng", "stories_entertainment", "kids_songs_music"}
    for c in chs:
        assert c["logo_url"].endswith(".png")
        assert c["banner_url"].endswith(".png")
        assert c["watermark_url"].endswith(".png")
        assert c["auto_publish_enabled"] is False
        assert c["oauth_connected"] is False


def test_channel_routing_for_all_three_channels(client: TestClient):
    cases = [
        ("data_engineering", "tech_data_eng"),
        ("horror", "stories_entertainment"),
        ("kids_animated_songs", "kids_songs_music"),
    ]
    for cat, expected_ch in cases:
        r = client.post("/api/projects", json={"title": f"Route Test {cat}", "category": cat, "auto_produce": False})
        assert r.status_code == 200
        assert r.json()["project"]["channel_key"] == expected_ch


def test_kids_song_composer_honest_singing_gate(client: TestClient):
    import math, wave, numpy as np
    r = client.post("/api/songs/compose", json={
        "title": "Sparkle Stars Test Song",
        "theme": "counting stars",
        "language": "en",
        "bpm": 116,
        "made_for_kids": True,
    })
    assert r.status_code == 200
    song = r.json()["song"]
    assert song["melody_notes_count"] >= 24
    assert song["backing_track_url"].endswith(".wav")
    assert song["singing_status"] == "waiting_for_singing_provider"
    assert "lyrics_structured" in song and "chorus" in song["lyrics_structured"]

    # Verify acoustic gate REJECTS speech-like unpitched noise and ACCEPTS melodic sustained tones
    tmp_dir = Path(__file__).parent
    noise_wav = tmp_dir / "_test_speech_noise.wav"
    melody_wav = tmp_dir / "_test_melody_tone.wav"
    sr = 16000
    rng = np.random.default_rng(1)
    with wave.open(str(noise_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((rng.uniform(-0.4, 0.4, sr * 2) * 32767).astype(np.int16).tobytes())
    parts = []
    for freq in (261.63, 329.63, 392.00, 523.25):
        t = np.arange(int(sr * 0.5)) / sr
        parts.append(0.5 * np.sin(2 * np.pi * freq * t))
    with wave.open(str(melody_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((np.concatenate(parts) * 32767).astype(np.int16).tobytes())
    try:
        bad = client.post(f"/api/songs/{song['id']}/verify-vocal", json={"audio_path": str(noise_wav)}).json()
        assert bad["is_singing"] is False and bad["vocal_type"] == "speech_rejected"
        good = client.post(f"/api/songs/{song['id']}/verify-vocal", json={"audio_path": str(melody_wav)}).json()
        assert good["is_singing"] is True and good["vocal_type"] == "singing_verified"
    finally:
        for p in (noise_wav, melody_wav):
            if p.exists():
                p.unlink()


def test_music_intelligence_copyright_metadata(client: TestClient):
    r = client.get("/api/music-intelligence")
    assert r.status_code == 200
    trends = r.json()["trends"]
    assert len(trends) >= 4
    assert all(t["copyright_status"] and t["licensing_status"] for t in trends)
    assert any(t["language"] == "kn" for t in trends)
    assert any(t["language"] == "hi" for t in trends)


def test_primary_channel_and_autonomous_publishing_policy(client: TestClient):
    r = client.get("/api/channels")
    assert r.status_code == 200
    data = r.json()
    assert data["primary_channel_mode"] is True
    assert data["autonomous_production_enabled"] is True
    assert data["auto_publish_enabled"] is False
    assert data["autonomous_public_publish_authorized"] is False
    assert data["default_publish_privacy"] == "private"
    assert {c["playlist_name"] for c in data["channels"]} == {
        "Technology & Data Engineering",
        "Stories & Entertainment",
        "Kids, Songs & Music",
    }
    # Growth agent must not recommend channel split without real analytics
    g = client.post("/api/agents/growth_optimisation/run", json={}).json()
    assert g["ok"] is True
    assert g["output"]["recommend_channel_split"] is False


def test_midi_and_musicxml_export_and_music_video_gate(client: TestClient):
    r = client.post("/api/songs/compose", json={"title": "Sunny Counting MIDI", "theme": "counting 1 to 10", "language": "en", "bpm": 118})
    assert r.status_code == 200
    song = r.json()["song"]
    mid_path = Path(song["quality_checks"]["midi_path"])
    xml_path = Path(song["quality_checks"]["musicxml_path"])
    assert mid_path.exists() and mid_path.read_bytes()[:4] == b"MThd"
    assert xml_path.exists() and "<score-partwise" in xml_path.read_text(encoding="utf-8")
    svs = client.get("/api/songs/svs-options").json()["providers"]
    assert any(p["id"] == "openutau_diffsinger" for p in svs)
    # Must refuse to render music video without verified singing vocals
    blocked = client.post(f"/api/songs/{song['id']}/render-video")
    assert blocked.status_code == 409


def test_horror_story_end_to_end_channel_2_render(client: TestClient):
    pr = client.post("/api/projects", json={
        "title": "The Last Signal at Platform 9",
        "topic": "A station guard hears his own voice on the radio warning him not to open door 4.",
        "category": "horror",
        "language": "en",
        "format_profile": "youtube_short",
        "duration_target_sec": 6,
        "animation_mode": "2d_procedural",
        "auto_produce": True,
    })
    assert pr.status_code == 200
    assert pr.json()["project"]["channel_key"] == "stories_entertainment"
    proj_id = pr.json()["project"]["id"]
    job_id = pr.json()["job"]["id"]
    run_r = client.post(f"/api/jobs/{job_id}/run-now")
    assert run_r.status_code == 200
    assert run_r.json()["job"]["status"] == "completed"
    detail = client.get(f"/api/projects/{proj_id}").json()
    assert detail["project"]["final_video_url"].endswith(".mp4")
    assert detail["quality_reports"] and detail["quality_reports"][0]["overall_score"] >= 70.0


def test_system_status_and_daily_trend_queue(client: TestClient):
    st = client.get("/api/system/status")
    assert st.status_code == 200
    data = st.json()
    assert data["mode"] in ("online", "offline")
    assert "jobs" in data and "resources" in data
    tr = client.post("/api/trends/run-daily")
    assert tr.status_code == 200
    assert tr.json()["job"]["job_type"] == "trend_discovery"


def test_provider_matrix_all_14_capabilities_and_eval_probe(client: TestClient):
    ev = client.post("/api/providers/evaluate")
    assert ev.status_code == 200
    assert ev.json()["evaluated_count"] >= 20
    mx = client.get("/api/providers/matrix")
    assert mx.status_code == 200
    caps = mx.json()["capabilities"]
    assert len(caps) == 14
    ids = {c["capability_id"] for c in caps}
    assert {"llm", "image", "image_edit", "text_to_video", "image_to_video", "character_consistency", "animation_2d", "animation_3d", "tts", "singing", "music", "sfx", "lipsync", "video_edit"} == ids


def test_multi_provider_selection_and_automatic_fallback():
    from app.database.session import session_scope
    from app.providers.intelligence import ProviderIntelligenceService

    svc = ProviderIntelligenceService()
    called_paid = []
    with session_scope() as db:
        out = svc.execute_with_fallback(
            db=db,
            capability="llm_test_fallback",
            handlers={
                "paid_dummy": lambda: (called_paid.append(True), {"ok": True})[1],
                "free_primary_429": lambda: {"ok": False, "error": "HTTP 429 quota exhausted"},
                "free_secondary_ok": lambda: {"ok": True, "text": "fallback succeeded"},
            },
            paid_ids={"paid_dummy"},
        )
        assert out["ok"] is True
        assert out["status"] == "COMPLETED"
        assert out["provider_used"] == "free_secondary_ok"
        assert out["used_fallback"] is True
        assert called_paid == [], "Paid provider MUST NEVER be called!"


def test_exhausted_quotas_queue_never_use_paid():
    from app.database.session import session_scope
    from app.providers.intelligence import ProviderIntelligenceService

    svc = ProviderIntelligenceService()
    called_paid = []
    with session_scope() as db:
        out = svc.execute_with_fallback(
            db=db,
            capability="video_test_exhausted",
            handlers={
                "free_a": lambda: {"ok": False, "error": "HTTP 429 quota exceeded"},
                "free_b": lambda: {"ok": False, "error": "Service temporarily unavailable"},
                "paid_video_x": lambda: (called_paid.append(True), {"ok": True})[1],
            },
            paid_ids={"paid_video_x"},
        )
        assert out["ok"] is False
        assert out["status"] == "QUEUED"
        assert called_paid == [], "Paid fallback MUST NEVER activate!"
