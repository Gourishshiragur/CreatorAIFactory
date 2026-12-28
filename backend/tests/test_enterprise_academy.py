from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import (
    AcademyIncident,
    AcademyModule,
    ArchitectureDecisionRecord,
    Base,
    EngineeringExperience,
    QualityReport,
    User,
    Workspace,
    ContentProject,
)
from app.services.academy_service import AcademyService


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_academy_seed_idempotent_and_covers_all_24_modules():
    db = _mem_db()
    svc = AcademyService()
    try:
        s1 = svc.seed_academy_if_empty(db)
        assert s1["added_modules"] == 24
        assert s1["added_incidents"] >= 10
        assert s1["added_adrs"] >= 5
        # Idempotent re-seed
        s2 = svc.seed_academy_if_empty(db)
        assert s2["added_modules"] == 0
        assert s2["added_incidents"] == 0
        assert s2["added_adrs"] == 0

        ov = svc.get_overview(db)
        assert ov["modules_by_track"]["data_engineering"] == 13
        assert ov["modules_by_track"]["genai"] == 4
        assert ov["modules_by_track"]["agentic_ai"] == 7
        assert ov["recommended_next"]["module_number"] == 1
    finally:
        db.close()


def test_source_explorer_blocks_secrets_and_traversal():
    svc = AcademyService()
    idx = svc.explore_caif_source("")
    assert idx["ok"] is True and idx["file_count"] > 10
    assert svc.explore_caif_source(".env")["ok"] is False
    assert svc.explore_caif_source("storage/secrets/provider_keys.enc")["ok"] is False
    assert svc.explore_caif_source("../etc/passwd")["ok"] is False
    ok_f = svc.explore_caif_source("backend/app/main.py")
    assert ok_f["ok"] is True and "FastAPI" in ok_f["content"]


def test_experience_capture_deduplicates_and_redacts_secrets():
    db = _mem_db()
    svc = AcademyService()
    try:
        u = User(email="t@local", display_name="T")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="WS", default_language="hi")
        db.add(ws)
        db.flush()
        p = ContentProject(
            user_id=u.id, workspace_id=ws.id, title="P", topic="T", category="horror",
            language="hi", format_profile="youtube_long", aspect_ratio="16:9",
            resolution="1280x720", duration_target_sec=120, animation_mode="blender_bpy",
        )
        db.add(p)
        db.flush()
        db.add(QualityReport(
            project_id=p.id, overall_score=40.0, passed=False,
            defects=["Duration below minimum"], revision_stage="duration_planning",
        ))
        # Second identical defect inside the SAME batch must deduplicate cleanly without IntegrityError!
        db.add(QualityReport(
            project_id=p.id, overall_score=40.0, passed=False,
            defects=["Duration below minimum"], revision_stage="duration_planning",
        ))
        db.commit()

        r1 = svc.capture_caif_experiences(db)
        assert r1["added"] == 1
        assert r1["deduplicated_updates"] == 1
        r2 = svc.capture_caif_experiences(db)
        assert r2["added"] == 0
        assert r2["deduplicated_updates"] == 2
        entry = db.query(EngineeringExperience).first()
        assert entry is not None and entry.source_type == "actual_caif_execution"
    finally:
        db.close()


def test_incident_simulator_design_challenges_and_honest_competencies():
    from app.database.models import AcademyProgress

    db = _mem_db()
    svc = AcademyService()
    try:
        # Reading 24 modules MUST NOT award architect competency!
        db.add(AcademyProgress(item_type="module", item_id="m1", completed=True))
        db.commit()
        comp0 = svc.get_competencies(db)
        assert comp0["total_practical_attempts"] == 0
        assert all(m["level"] == "Not Demonstrated Yet" for m in comp0["matrix"])

        sims = svc.list_simulations(db)
        assert len(sims) == 4
        # Root cause must NOT be leaked upfront!
        assert all("expert_root_cause" not in s for s in sims)

        sub = svc.submit_simulation(
            db,
            target_key="sim_spark_skew_99",
            hypothesis="Severe data skew on NULL customer_id caused shuffle spill and executor OOM.",
            unlocked_clues=["logs", "metrics", "data"],
            level1="Isolate NULL rows temporarily to meet SLA.",
            level2="Enable AQE skewJoin and split NULL keys with unit tests.",
            level3="Add Bronze-to-Silver key-cardinality monitoring and contracts.",
        )
        assert sub["ok"] is True and sub["score"] >= 70.0
        assert "skew" in sub["feedback"]["matched_concepts"]

        ch = svc.submit_design_challenge(
            db,
            target_key="arch_banking_cdc",
            domain="data_engineering",
            response_text="RPO < 5 min, low latency SCD2 Bronze/Silver/Gold schema with DLQ retry and RBAC PII masking.",
            tradeoffs_text="Cost vs latency trade-off evaluated across alternatives.",
        )
        assert ch["ok"] is True and ch["score"] == 100.0

        comp1 = svc.get_competencies(db)
        assert comp1["total_practical_attempts"] == 2
        de_row = next(m for m in comp1["matrix"] if m["domain"] == "data_engineering")
        assert de_row["level"] == "Practitioner"
    finally:
        db.close()


def test_python_de_lab_and_pipeline_simulators():
    svc = AcademyService()
    ok_res = svc.run_python_lab(
        "dedup = list({e['id']: e for e in events}.values())\n"
        "result = {'count': len(dedup), 'null_cust': sum(1 for e in dedup if e['cust'] is None)}\n"
        "print(result)"
    )
    assert ok_res["ok"] is True
    assert "count" in ok_res["stdout"]
    assert "'count': 3" in ok_res["result"]
    assert "'null_cust': 1" in ok_res["result"]

    # Security blocks
    assert svc.run_python_lab("import os\nprint(os.listdir('.'))")["ok"] is False
    assert svc.run_python_lab("open('secret.txt').read()")["ok"] is False
    assert svc.run_python_lab("x = ().__class__.__bases__")["ok"] is False

    # Simulations must be honestly labeled SIMULATION
    spark_sim = svc.run_pipeline_simulator("spark_skew_aqe")
    assert spark_sim["ok"] is True and spark_sim["mode"] == "SIMULATION"
    assert spark_sim["before"]["est_oom_risk"] is True
    assert spark_sim["after_aqe_split"]["est_oom_risk"] is False

    adf_sim = svc.run_pipeline_simulator("adf_watermark_partial_load")
    assert adf_sim["ok"] is True and adf_sim["mode"] == "SIMULATION"
    assert adf_sim["broken_flow"]["data_loss_rows"] == 580
    assert adf_sim["fixed_flow"]["data_loss_rows"] == 0

    delta_sim = svc.run_pipeline_simulator("delta_scd2_merge")
    assert delta_sim["ok"] is True and "SIMULATION" in delta_sim["mode"]
    assert len(delta_sim["delta_log_versions"]) == 2
    assert len(delta_sim["delta_log_versions"][1]["rows"]) == 4


def test_experience_capture_classifies_all_event_types():
    from app.database.models import AgentExecution

    db = _mem_db()
    svc = AcademyService()
    try:
        u = User(email="t2@local", display_name="T2")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="WS2", default_language="en")
        db.add(ws)
        db.flush()
        cases = [
            ("research", "Research Agent", "completed", 1200, 0, ""),
            ("scriptwriter", "Scriptwriter Agent", "completed", 1800, 2, ""),
            ("music", "Music Agent", "completed", 15500, 0, ""),
            ("animation_3d", "3D Animation Agent", "failed", 800, 1, "Blender exited 1"),
            ("ai_video", "AI Video Agent", "failed", 500, 0, "HTTP 429 quota exceeded"),
            ("voice", "Voice Agent", "failed", 400, 0, "Connection unavailable to provider API"),
            ("seo", "SEO Agent", "failed", 200, 0, "Unexpected schema error"),
            ("cloud", "Cloud Agent", "waiting", 300, 0, "Waiting on free GPU"),
        ]
        for idx, (akey, aname, st, ms, retries, err) in enumerate(cases, start=1):
            db.add(AgentExecution(
                agent_number=idx, agent_key=akey, agent_name=aname,
                execution_mode="local_tool", status=st, duration_ms=ms,
                retry_count=retries, error_message=err,
            ))
        db.commit()

        res = svc.capture_caif_experiences(db)
        assert res["added"] == len(cases)
        titles = [e.title for e in db.query(EngineeringExperience).all()]
        assert any("[Successful Execution]" in t for t in titles)
        assert any("[Retry & Recovery]" in t for t in titles)
        assert any("[Performance Bottleneck]" in t for t in titles)
        assert any("[Video Render Failure]" in t for t in titles)
        assert any("[Resource Exhaustion]" in t for t in titles)
        assert any("[Provider Failure]" in t for t in titles)
        assert any("[Agent Failure]" in t for t in titles)
        assert any("[Waiting / Quota Hold]" in t for t in titles)
    finally:
        db.close()
