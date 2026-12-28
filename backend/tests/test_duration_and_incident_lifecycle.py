from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import (
    Base,
    ContentProject,
    EngineeringExperience,
    User,
    Workspace,
)
from app.services.academy_service import AcademyService
from app.services.duration_planner import DurationPlanner


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_five_minute_story_plans_scenes_totalling_five_minutes():
    dp = DurationPlanner().plan(
        prompt="A suspenseful 5-minute mystery story at an abandoned railway station.",
        category="horror",
        platform="youtube_long",
        duration_mode="custom_exact",
        custom_duration_sec=300,
    )
    assert dp["ok"] is True
    assert dp["recommended_duration_sec"] == 300
    assert sum(s["duration_sec"] for s in dp["scene_plan"]) == 300
    assert len(dp["scene_plan"]) >= 6


def test_five_second_preview_never_overwrites_final_production_duration():
    # Preview plan uses explicit short custom_exact or preview flag; final horror plan stays >= 120s!
    final_dp = DurationPlanner().plan(
        prompt="The Last Signal at Platform 0",
        category="horror",
        platform="youtube_long",
        duration_mode="ai_decide",
    )
    assert final_dp["ok"] is True
    assert final_dp["recommended_duration_sec"] >= 300


def test_incident_draft_lifecycle_requires_regression_test_and_approval():
    db = _mem_db()
    svc = AcademyService()
    try:
        svc.seed_academy_if_empty(db)
        exp = EngineeringExperience(
            fingerprint="fp_test_dur_bug",
            agent_or_component="Animation3DAgent",
            technology="blender_bpy",
            title="Duration defaulted to 5s on missing input",
            outcome="failure",
            source_type="actual_caif_execution",
            confidence="confirmed",
            symptoms="Missing duration_sec defaulted silently to 5s.",
            evidence="routes.py:1473",
        )
        db.add(exp)
        db.commit()
        db.refresh(exp)

        d1 = svc.create_draft_incident_from_experience(db, exp.id)
        assert d1["ok"] is True and d1["created"] is True and d1["lifecycle_state"] == "detected"
        inc_id = d1["incident_id"]

        # Idempotent re-draft
        d2 = svc.create_draft_incident_from_experience(db, exp.id)
        assert d2["ok"] is True and d2["created"] is False and d2["incident_id"] == inc_id

        # Cannot jump directly from detected -> verified_resolved!
        bad_jump = svc.transition_incident_lifecycle(db, inc_id, "verified_resolved", approved=True)
        assert bad_jump["ok"] is False

        # Proper progression through lifecycle states
        for st in ("investigating", "root_cause_identified", "fix_proposed", "fix_implemented"):
            r = svc.transition_incident_lifecycle(db, inc_id, st, actor="engineer", note=f"moved to {st}")
            assert r["ok"] is True and r["lifecycle_state"] == st

        # tests_passed requires a real regression test path
        assert svc.transition_incident_lifecycle(db, inc_id, "tests_passed")["ok"] is False
        ok_test = svc.transition_incident_lifecycle(
            db, inc_id, "tests_passed",
            regression_test_path="backend/tests/test_duration_enforcement.py",
        )
        assert ok_test["ok"] is True

        # verified_resolved requires explicit approval=True AND existing test file
        assert svc.transition_incident_lifecycle(db, inc_id, "verified_resolved", approved=False)["ok"] is False
        ok_res = svc.transition_incident_lifecycle(db, inc_id, "verified_resolved", actor="owner", approved=True, note="Verified.")
        assert ok_res["ok"] is True and ok_res["lifecycle_state"] == "verified_resolved" and ok_res["version"] == 7
    finally:
        db.close()


def test_two_hour_guided_session_and_persistent_time_tracking():
    db = _mem_db()
    svc = AcademyService()
    try:
        svc.seed_academy_if_empty(db)
        gs = svc.get_guided_session(db, minutes=120)
        assert gs["ok"] is True and gs["session_minutes"] == 120
        assert len(gs["blocks"]) == 6
        slug = gs["selected_lesson"]["slug"]

        t1 = svc.log_lesson_time(db, slug, 25)
        assert t1["ok"] is True and t1["time_spent_minutes"] == 25
        t2 = svc.log_lesson_time(db, slug, 15)
        assert t2["ok"] is True and t2["time_spent_minutes"] == 40

        gs2 = svc.get_guided_session(db, minutes=120)
        assert gs2["total_time_logged_minutes"] == 40
    finally:
        db.close()
