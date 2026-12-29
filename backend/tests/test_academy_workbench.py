from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import (
    AcademyLessonProgress,
    AgentExecution,
    Base,
    ContentProject,
    MediaAsset,
    ProductionJob,
    QualityReport,
    User,
    Workspace,
)
from app.services.academy_workbench import (
    create_isolated_replay,
    execute_isolated_replay,
    export_fix_proposal,
    get_engineering_evaluation,
    get_job_workbench_data,
    run_live_diagnostic_sql,
    submit_independent_diagnosis,
)


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _seed_jobs(db):
    u = User(email="eng@caif.local", display_name="Engineer")
    db.add(u)
    db.flush()
    ws = Workspace(user_id=u.id, name="Eng WS")
    db.add(ws)
    db.flush()
    proj = ContentProject(user_id=u.id, workspace_id=ws.id, title="Short Duration QA Fail", category="data_engineering", status="needs_revision")
    db.add(proj)
    db.flush()
    qa_job = ProductionJob(
        workspace_id=ws.id,
        project_id=proj.id,
        job_type="full_production",
        status="completed",
        attempts=1,
        payload={"title": "Short Duration QA Fail", "api_key": "SECRET_TEST_123"},
    )
    active_job = ProductionJob(
        workspace_id=ws.id,
        project_id=proj.id,
        job_type="full_production",
        status="running",
        attempts=1,
    )
    db.add_all([qa_job, active_job])
    db.flush()
    db.add(AgentExecution(
        job_id=qa_job.id, project_id=proj.id, agent_number=1, agent_key="voice_tts",
        agent_name="Voice TTS", status="completed", provider_used="local", duration_ms=1200,
    ))
    db.add(MediaAsset(
        workspace_id=ws.id, project_id=proj.id, job_id=qa_job.id, asset_role="final",
        asset_type="video", file_path="media/videos/x.mp4", duration_sec=8.0, size_bytes=50000, provider="caif_2d_animator",
    ))
    db.add(QualityReport(
        project_id=proj.id, overall_score=70.0, passed=False,
        defects=["Video duration (8.0s) is below required minimum (180.0s)."],
        revision_stage="duration_planning",
    ))
    db.commit()
    return qa_job, active_job


def test_readonly_sql_guards_and_secret_redaction():
    db = _mem_db()
    try:
        qa_job, _ = _seed_jobs(db)
        ok = run_live_diagnostic_sql(db, f"SELECT id, payload FROM production_jobs WHERE id = '{qa_job.id}'")
        assert ok["ok"] is True and ok["row_count"] == 1

        # Destructive / multi-statement / secret tables hard-blocked
        assert run_live_diagnostic_sql(db, "DROP TABLE production_jobs")["ok"] is False
        assert run_live_diagnostic_sql(db, "DELETE FROM production_jobs")["ok"] is False
        assert run_live_diagnostic_sql(db, "PRAGMA table_info(production_jobs)")["ok"] is False
        assert run_live_diagnostic_sql(db, "SELECT * FROM users")["ok"] is False
        assert run_live_diagnostic_sql(db, "SELECT id FROM production_jobs; SELECT 1")["ok"] is False
    finally:
        db.close()


def test_replay_blocks_active_job_hides_solution_and_isolates_fix():
    db = _mem_db()
    try:
        qa_job, active_job = _seed_jobs(db)

        # Safety guard: NEVER replay active running job!
        blocked = create_isolated_replay(db, active_job.id)
        assert blocked["ok"] is False and blocked["status_code"] == 409

        wb = get_job_workbench_data(db, qa_job.id)
        assert wb is not None and wb["eligible_for_replay"] is True
        assert len(wb["data_lineage"]) == 7
        assert wb["bottlenecks"][0]["stage_key"] == "voice_tts"
        assert wb["data_lineage"][0]["snapshot"]["api_key"] == "[REDACTED]"

        # Before diagnosis: reference root cause & fix notes MUST stay hidden!
        cr = create_isolated_replay(db, qa_job.id)
        assert cr["ok"] is True
        rep = cr["replay"]
        assert rep["focus_stage"] == "duration_planning"
        assert rep["solution_revealed"] is False
        assert rep["suggested_root_cause"] == ""

        # Too-short diagnosis rejected
        short = submit_independent_diagnosis(db, rep["id"], "too short")
        assert short["ok"] is False

        # Valid independent diagnosis unlocks reference solution
        diag = submit_independent_diagnosis(
            db, rep["id"],
            "The minimum duration policy of 180s was not enforced in duration_planning before rendering scenes, so QA caught it too late.",
            reveal_solution=True,
        )
        assert diag["ok"] is True and diag["replay"]["solution_revealed"] is True
        assert len(diag["replay"]["suggested_root_cause"]) > 20

        # AST sandbox blocks imports / dunders / os
        bad_exec = execute_isolated_replay(db, rep["id"], "import os\nos.system('echo hi')", "assert True")
        assert bad_exec["comparison"]["after_isolated_replay"]["tests_passed"] is False

        # Starter buggy code fails learner assertions
        fail_exec = execute_isolated_replay(db, rep["id"], rep["custom_code"], rep["test_code"])
        assert fail_exec["ok"] is True and fail_exec["comparison"]["after_isolated_replay"]["tests_passed"] is False

        # Real fix passes assertions AND never mutates live ProductionJob
        fixed_code = (
            "def plan_scene_durations(scenes, min_total_sec=180.0):\n"
            "    raw = [float(s.get('duration_sec', 4.0)) for s in scenes]\n"
            "    tot = sum(raw)\n"
            "    if tot < min_total_sec:\n"
            "        factor = min_total_sec / max(tot, 1.0)\n"
            "        return [round(d * factor, 2) for d in raw]\n"
            "    return raw\n"
        )
        pass_exec = execute_isolated_replay(db, rep["id"], fixed_code, rep["test_code"])
        assert pass_exec["ok"] is True and pass_exec["comparison"]["after_isolated_replay"]["tests_passed"] is True
        assert pass_exec["comparison"]["live_production_mutated"] is False
        db.refresh(qa_job)
        assert qa_job.status == "completed"

        # Proposal export never auto-deploys
        prop = export_fix_proposal(db, rep["id"])
        assert prop["ok"] is True and prop["auto_deployed"] is False and prop["ready_for_pr_review"] is True

        # 9-axis practical evaluation reflects genuine executed evidence
        ev = get_engineering_evaluation(db)
        assert len(ev["axes"]) == 9
        fix_ax = next(a for a in ev["axes"] if "Implement Fixes" in a["skill"])
        assert fix_ax["score"] > 0
        # Opening a lesson alone does NOT raise Understand Code
        db.add(AcademyLessonProgress(lesson_slug="m01-l01", module_number=1, status="in_progress"))
        db.commit()
        ev2 = get_engineering_evaluation(db)
        code_ax = next(a for a in ev2["axes"] if "Understand Code" in a["skill"])
        assert code_ax["score"] == 0.0
    finally:
        db.close()
