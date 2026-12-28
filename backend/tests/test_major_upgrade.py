from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import AcademyLesson, AcademyLessonProgress, Base
from app.providers.cloud_video import CloudVideoAdapter
from app.services.academy_curriculum import get_all_lessons, validate_lesson_dict
from app.services.academy_service import AcademyService
from app.services.hybrid_animation_router import HybridAnimationRouter


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_all_24_modules_have_valid_lessons_a_to_g_and_real_caif_refs():
    lessons = get_all_lessons()
    covered_mods = {l["module_number"] for l in lessons}
    assert covered_mods == set(range(1, 25)), f"Missing modules: {set(range(1, 25)) - covered_mods}"
    assert len(lessons) >= 32  # 24 modules with extra depth in Modules 1–4 & 8

    repo_root = Path(__file__).resolve().parents[2]
    for l in lessons:
        errs = validate_lesson_dict(l)
        assert errs == [], f"Lesson {l['slug']} invalid: {errs}"
        for ref in l.get("caif_source_refs") or []:
            assert (repo_root / ref["path"]).is_file(), f"Fabricated source ref in {l['slug']}: {ref['path']}"


def test_lesson_progression_quiz_validation_and_offline_tutor():
    db = _mem_db()
    svc = AcademyService()
    try:
        seeded = svc.seed_academy_if_empty(db)
        assert seeded["added_modules"] == 24
        assert seeded["added_lessons"] >= 32

        m1 = svc.list_module_lessons(db, 1)
        assert len(m1) == 3
        slug = m1[0]["slug"]

        # Opening a lesson must set ONLY in_progress (NEVER completed!)
        op = svc.mark_lesson_opened(db, slug)
        assert op["ok"] is True and op["status"] == "in_progress"

        # Public detail MUST strip answer_index before quiz submission
        det = svc.get_lesson_detail(db, slug)
        assert det is not None
        assert all("answer_index" not in q for q in det["lesson_g_assessment"]["mcqs"])
        assert all(s["verified_exists"] is True for s in det["caif_source_excerpts"])

        # Failing quiz -> revision_required
        bad = svc.submit_lesson_quiz(db, slug, {"0": 0, "1": 0, "2": 0})
        assert bad["ok"] is True and bad["passed"] is False and bad["status"] == "revision_required"

        # Passing quiz using actual DB answer keys -> assessment_passed
        row = db.query(AcademyLesson).filter(AcademyLesson.slug == slug).first()
        right_answers = {str(i): q["answer_index"] for i, q in enumerate(row.lesson_g_assessment["mcqs"])}
        good = svc.submit_lesson_quiz(db, slug, right_answers)
        assert good["ok"] is True and good["passed"] is True and good["score"] == 100.0
        assert good["status"] == "assessment_passed"

        # Progress persists in DB row
        pr = db.query(AcademyLessonProgress).filter(AcademyLessonProgress.lesson_slug == slug).first()
        assert pr is not None and pr.status == "assessment_passed" and pr.quiz_attempts == 2

        # Offline lesson-grounded AI Tutor works at every depth with ₹0 spend
        for lvl in ("beginner", "intermediate", "advanced", "architect"):
            t = svc.ask_lesson_tutor(db, slug, "Why does this exist and what are trade-offs?", level=lvl)
            assert t["ok"] is True and t["level"] == lvl and len(t["answer"]) > 60
    finally:
        db.close()


def test_adaptive_compute_manager_thresholds_hysteresis_and_zero_cost(monkeypatch):
    router = HybridAnimationRouter()
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setattr(router.cfg, "hf_token", "")
    monkeypatch.setattr(router.cfg, "colab_video_api_url", "")

    assert router.classify_task_demand("sql_lab", "none", 5)["demand_class"] == "LIGHT"
    assert router.classify_task_demand("full_production", "2d_procedural", 20)["demand_class"] == "MEDIUM"
    assert router.classify_task_demand("full_production", "blender_bpy", 140)["demand_class"] == "HEAVY"

    # Low RAM pauses heavy local task safely (never freezes Windows, never activates paid!)
    low_ram = router.evaluate_adaptive_execution(
        job_type="full_production", animation_mode="blender_bpy", duration_sec=140,
        free_ram_mb_override=1500.0, free_disk_gb_override=100.0,
    )
    assert low_ram["execution_mode"] == "queue_waiting"
    assert low_ram["paused_for_safety"] is True
    assert low_ram["paid_service_activated"] is False
    assert "No paid service was activated" in low_ram["user_message"]

    # Hysteresis: when previously queue_waiting, 2400 MB (< 2800 MB resume threshold) stays paused!
    hyst = router.evaluate_adaptive_execution(
        job_type="full_production", animation_mode="blender_bpy", duration_sec=140,
        prev_mode="queue_waiting", free_ram_mb_override=2400.0, free_disk_gb_override=100.0,
    )
    assert hyst["execution_mode"] == "queue_waiting"

    # Concurrency guard blocks second simultaneous heavy render
    conc = router.evaluate_adaptive_execution(
        job_type="full_production", animation_mode="blender_bpy", duration_sec=140,
        active_heavy_jobs=1, free_ram_mb_override=8000.0, free_disk_gb_override=100.0,
    )
    assert conc["execution_mode"] == "queue_waiting" and conc["switch_reason"] == "heavy_concurrency_limit"

    # Low disk safety guard
    low_disk = router.evaluate_adaptive_execution(
        job_type="full_production", animation_mode="blender_bpy", duration_sec=140,
        free_ram_mb_override=8000.0, free_disk_gb_override=2.0,
    )
    assert low_disk["execution_mode"] == "queue_waiting" and low_disk["switch_reason"] == "low_disk_headroom"


def test_claymation_continuity_planner_never_silently_downgrades(monkeypatch):
    adapter = CloudVideoAdapter()
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setattr("app.config.get_settings", lambda: type("S", (), {"hf_token": "", "colab_video_api_url": "", "hf_video_space_id": "Lightricks/ltx-video-distilled"})())

    plan = adapter.plan_claymation_production(
        prompt="A little clay boy walks through a rainy village at night and sees a glowing house.",
        strategy="auto", mood="mystery", duration_sec=16,
    )
    assert plan["ok"] is True
    assert plan["style_distinct_from_cartoon"] is True
    assert len(plan["character_continuity_bible"]) == 2
    assert len(plan["scenes"]) == 4
    assert "thumbprints" in plan["style_tokens"]
    assert "2d cartoon" in plan["negative_prompt"]
    # Refuses to silently substitute primitive Blender shapes when HF_TOKEN is missing!
    assert plan["selected_strategy"] == "queue_waiting_ai_claymation"
    assert plan["status"] == "authentication_required"

    # Explicit opt-in to local Blender claymation succeeds honestly
    opt = adapter.plan_claymation_production(prompt="Kids story", strategy="local_blender_claymation", mood="kids")
    assert opt["selected_strategy"] == "local_blender_claymation" and opt["status"] == "local_ready"


def test_enqueue_job_prevents_duplicates_on_repeated_clicks():
    from app.database.models import User, Workspace
    from app.services.scheduler import enqueue_job

    db = _mem_db()
    try:
        u = User(email="dup@local", display_name="Dup")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="WS", default_language="hi")
        db.add(ws)
        db.commit()

        j1 = enqueue_job(db, ws.id, "full_production", {"title": "Platform 0 Part 2", "category": "horror"})
        j2 = enqueue_job(db, ws.id, "full_production", {"title": "platform 0 part 2", "category": "horror"})
        j3 = enqueue_job(db, ws.id, "full_production", {"title": "Platform 0 Part 2", "category": "horror"}, project_id="proj-1")
        assert j1.id == j2.id == j3.id
    finally:
        db.close()
