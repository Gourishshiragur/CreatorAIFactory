from __future__ import annotations

import time

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import (
    AcademyProductionObservation,
    AgentExecution,
    Base,
    ContentProject,
    MediaAsset,
    ProductionJob,
    PublishingRecord,
    QualityReport,
    User,
    Workspace,
)
from app.services.academy_architect_extension import (
    INDUSTRY_DOCS_CATALOG,
    INTERVIEW_QUESTIONS,
    MENTOR_ROLES,
    ask_architect_mentor,
)
from app.services.academy_production_observer import (
    PRODUCTION_STAGE_MAP,
    _redact,
    get_production_observation_detail,
    list_production_observations,
    list_real_production_incidents,
    observe_job_sync,
)


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_secret_redaction_and_all_mapped_stage_snippets_verify_on_disk():
    raw = {
        "api_key": "AIzaSySecret1234567890",
        "token": "hf_abc123def456ghi789",
        "safe_note": "Using Bearer abcdef1234567890token inside header",
        "title": "Test Video",
    }
    red = _redact(raw)
    assert red["api_key"] == "[REDACTED]"
    assert red["token"] == "[REDACTED]"
    assert "abcdef1234567890token" not in red["safe_note"]
    assert red["title"] == "Test Video"

    # Every mapped stage must resolve to a real existing file + valid 3-level engineering explanation
    from app.services.academy_production_observer import _extract_code_snippet
    for sk, sdef in PRODUCTION_STAGE_MAP.items():
        snip = _extract_code_snippet(sdef["file"], sdef["symbol"], max_lines=8)
        assert snip["verified"] is True, f"Stage {sk} failed snippet check: {sdef['file']} :: {sdef['symbol']}"
        assert snip["start_line"] >= 1
        assert all(sdef["three_levels"].get(lvl) for lvl in ("developer", "senior_engineer", "solution_architect"))


def test_observe_job_is_readonly_and_links_assets_qa_publish_and_incidents():
    db = _mem_db()
    try:
        u = User(email="owner@caif.local", display_name="Owner")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="Test WS")
        db.add(ws)
        db.flush()
        proj = ContentProject(
            user_id=u.id,
            workspace_id=ws.id,
            title="Banking SCD2 Explainer",
            category="data_engineering",
            status="ready_to_publish",
        )
        db.add(proj)
        db.flush()
        job = ProductionJob(
            workspace_id=ws.id,
            project_id=proj.id,
            job_type="full_production",
            status="completed",
            progress_pct=100,
            current_stage="completed",
            attempts=1,
            payload={"title": "Banking SCD2 Explainer", "api_key": "SHOULD_BE_REDACTED"},
            result={"engine": "langgraph", "completed_steps": ["lead_orchestrator", "voice_tts", "quality_assurance"]},
        )
        db.add(job)
        db.flush()
        db.add(AgentExecution(
            job_id=job.id,
            project_id=proj.id,
            agent_number=1,
            agent_key="lead_orchestrator",
            agent_name="Lead Orchestrator",
            status="completed",
            execution_mode="local_tool",
            provider_used="local",
            input_summary={"topic": "SCD2"},
            output_summary={"ok": True},
            duration_ms=42,
        ))
        db.add(MediaAsset(
            workspace_id=ws.id,
            project_id=proj.id,
            job_id=job.id,
            asset_role="final",
            asset_type="video",
            file_path="media/videos/scd2.mp4",
            duration_sec=60.0,
            size_bytes=102400,
            provider="local_ffmpeg",
        ))
        db.add(QualityReport(project_id=proj.id, overall_score=95.0, passed=True, defects=[]))
        db.add(PublishingRecord(
            workspace_id=ws.id,
            project_id=proj.id,
            platform="youtube",
            content_hash="abc123",
            approval_status="pending_approval",
            publish_status="staged",
        ))
        # Also add a real failed job for incident derivation
        fjob = ProductionJob(
            workspace_id=ws.id,
            project_id=proj.id,
            job_type="full_production",
            status="failed",
            current_stage="failed:animation_3d",
            error_message="Blender exited after 300s timeout",
            attempts=3,
            max_attempts=3,
        )
        db.add(fjob)
        db.commit()

        before_status = job.status
        res = observe_job_sync(db, job.id, event_type="completed")
        assert res and res["ok"] is True
        db.refresh(job)
        assert job.status == before_status  # observer MUST NOT mutate ProductionJob

        listing = list_production_observations(db)
        assert listing["ok"] is True and listing["counts"]["total"] == 2

        detail = get_production_observation_detail(db, job.id)
        assert detail is not None and detail["read_only"] is True
        assert detail["linked_assets"][0]["provider_used"] == "local_ffmpeg"
        assert detail["qa_summary"]["overall_score"] == 95.0
        assert detail["publishing_summary"]["approval_status"] == "pending_approval"
        enqueue_stage = next(s for s in detail["stages"] if s["stage_key"] == "queue_enqueue")
        assert enqueue_stage["execution"]["input_summary"]["payload"]["api_key"] == "[REDACTED]"
        assert enqueue_stage["code_ref"]["verified"] is True
        assert len(enqueue_stage["three_levels"]["solution_architect"]) > 20

        # Real failed job becomes an evidence-backed incident
        incs = list_real_production_incidents(db)
        assert incs["total"] == 1
        assert incs["incidents"][0]["job_id"] == fjob.id
        assert "timeout" in incs["incidents"][0]["error"]
    finally:
        db.close()


def test_upgraded_mentor_roles_docs_and_interviews():
    assert len(MENTOR_ROLES) == 11
    assert len(INTERVIEW_QUESTIONS) == 10
    doc_topics = " ".join(d["topic"] for d in INDUSTRY_DOCS_CATALOG)
    for req in ("Kafka", "Python", "PostgreSQL", "LangGraph", "Azure", "Databricks"):
        assert req in doc_topics

    db = _mem_db()
    try:
        db.add(AcademyProductionObservation(job_id="fail1234-test", job_type="full_production", status="failed", title="Failed test"))
        db.commit()
        ans = ask_architect_mentor(db, "agentic_ai_mentor", "How does checkpointing work?", "LangGraph")
        assert ans["ok"] is True and "fail1234" in ans["answer"]
    finally:
        db.close()


def test_enqueue_job_triggers_nonblocking_observation_hook(monkeypatch):
    from app.services import academy_production_observer as obs_mod
    from app.services.scheduler import enqueue_job

    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(obs_mod, "observe_job_async", lambda jid, event_type="update", stage_hint="": calls.append((jid, event_type)))

    db = _mem_db()
    try:
        u = User(email="hook@caif.local", display_name="Hook Owner")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="Hook WS")
        db.add(ws)
        db.flush()
        job = enqueue_job(db, ws.id, "full_production", {"title": "Auto Hook Video"})
        assert calls == [(job.id, "enqueued")]
    finally:
        db.close()
