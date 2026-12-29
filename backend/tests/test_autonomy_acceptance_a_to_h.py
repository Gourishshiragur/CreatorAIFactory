"""Actual Acceptance Tests A–H for Laptop-Independent CAIF + Independent Review Agent."""

import subprocess
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.database.models import AgentExecution, AuditLog, ContentProject, ProductionJob
from app.database.session import SessionLocal
from app.main import app
from app.services.autonomous_review_agent import (
    REVIEWER_AGENT_NAME,
    classify_action_risk,
    get_owner_control_summary,
    review_content_video,
    review_development_task,
)
from app.services.worker_protocol import (
    claim_next_eligible_job,
    complete_worker_job,
    list_workers_status,
    record_worker_heartbeat,
    set_worker_offline,
)


def _cleanup_ids(db, job_ids, review_ids):
    for jid in job_ids:
        for lg in db.query(AuditLog).filter(AuditLog.entity_id == jid).all():
            db.delete(lg)
        j = db.query(ProductionJob).filter(ProductionJob.id == jid).first()
        if j:
            db.delete(j)
    for rid in review_ids:
        a = db.query(AgentExecution).filter(AgentExecution.id == rid).first()
        if a:
            db.delete(a)
        for lg in db.query(AuditLog).filter(AuditLog.entity_id == rid).all():
            db.delete(lg)
    db.commit()


def test_a_and_b_worker_disconnect_cloud_continues_and_local_reconnects():
    db = SessionLocal()
    proj = db.query(ContentProject).first()
    assert proj is not None
    cloud_job_id = str(uuid.uuid4())
    local_job_id = str(uuid.uuid4())
    try:
        db.add(ProductionJob(
            id=cloud_job_id, workspace_id=proj.workspace_id, project_id=proj.id,
            job_type="research", priority=0, status="pending", payload={"execution_target": "cloud"},
        ))
        db.add(ProductionJob(
            id=local_job_id, workspace_id=proj.workspace_id, project_id=proj.id,
            job_type="local_ollama", priority=0, status="pending", payload={"execution_target": "local_only"},
        ))
        db.commit()

        # TEST A: Disconnect local laptop worker; cloud worker keeps working!
        record_worker_heartbeat("laptop-worker-test", worker_kind="local", capabilities=["ollama", "ffmpeg"])
        set_worker_offline("laptop-worker-test")
        record_worker_heartbeat("cloud-worker-test", worker_kind="cloud_control", capabilities=["research", "review"])

        st = list_workers_status()
        assert st["cloud_or_external_online"] is True

        c_claim = claim_next_eligible_job(db, worker_id="cloud-worker-test", worker_kind="cloud_control")
        assert c_claim["claimed"] is True
        assert c_claim["job"]["id"] == cloud_job_id  # local_only MUST be skipped!
        c_done = complete_worker_job(db, cloud_job_id, "cloud-worker-test", result={"ok": True})
        assert c_done["status"] == "completed"

        # Cloud worker must NOT steal local_only job
        c_claim2 = claim_next_eligible_job(db, worker_id="cloud-worker-test", worker_kind="cloud_control")
        assert not (c_claim2["claimed"] and c_claim2["job"]["id"] == local_job_id)

        # TEST B: Local laptop worker reconnects and retrieves its eligible work!
        record_worker_heartbeat("laptop-worker-test", worker_kind="local", capabilities=["ollama", "ffmpeg"])
        l_claim = claim_next_eligible_job(db, worker_id="laptop-worker-test", worker_kind="local")
        assert l_claim["claimed"] is True and l_claim["job"]["id"] == local_job_id
        l_done = complete_worker_job(db, local_job_id, "laptop-worker-test", result={"local_ok": True})
        assert l_done["status"] == "completed"
    finally:
        set_worker_offline("laptop-worker-test")
        set_worker_offline("cloud-worker-test")
        _cleanup_ids(db, [cloud_job_id, local_job_id], [])
        db.close()


def test_c_and_d_review_rejects_failure_then_passes_fix():
    db = SessionLocal()
    proj = db.query(ContentProject).first()
    assert proj is not None
    rids = []
    try:
        # TEST C1: Deliberate test failure -> REJECT
        rej = review_development_task(
            db, proj.workspace_id, "Add retry guard", author_agent="developer_agent",
            git_diff_text="+ def retry(): return True", test_exit_code=1, test_output="AssertionError: expected False",
            attempt_number=1, max_retries=3,
        )
        rids.append(rej["review_id"])
        assert rej["verdict"] == "REJECT" and rej["passed"] is False
        assert any("exit_code=1" in f for f in rej["findings"])

        # TEST C2: Self-review attempt -> BLOCKED/ESCALATE at max retries
        self_rev = review_development_task(
            db, proj.workspace_id, "Self approve test", author_agent=REVIEWER_AGENT_NAME,
            git_diff_text="", test_exit_code=0, attempt_number=3, max_retries=3,
        )
        rids.append(self_rev["review_id"])
        assert self_rev["verdict"] == "ESCALATE"
        assert any("SELF-REVIEW BLOCKED" in f for f in self_rev["findings"])

        # TEST D: Corrected code with passing tests & clean diff -> PASS
        ok = review_development_task(
            db, proj.workspace_id, "Add retry guard", author_agent="developer_agent",
            git_diff_text="+ def retry(): return max_retries > 0", test_exit_code=0, test_output="1 passed",
            attempt_number=2, max_retries=3,
        )
        rids.append(ok["review_id"])
        assert ok["verdict"] == "PASS" and ok["passed"] is True
    finally:
        _cleanup_ids(db, [], rids)
        db.close()


def test_e_and_f_autonomy_policy_gates():
    # TEST E: Routine low-risk tasks auto-approve without manual review
    for act in ("research_models", "run_tests", "fix_bug", "generate_script", "generate_storyboard", "git_commit_dev_branch", "deploy_staging"):
        p = classify_action_risk(act)
        assert p["decision"] == "AUTO_APPROVED" and p["auto_execute"] is True

    # TEST F: Paid/billing/public-publish/destructive actions ALWAYS blocked
    for act in ("spend_money", "enable_billing", "purchase_credits", "public_publish", "delete_repo_or_branch", "access_credentials"):
        p = classify_action_risk(act)
        assert p["decision"] == "REQUIRES_OWNER_APPROVAL" and p["auto_execute"] is False

    # Even a mislabeled routine task with non-zero cost is HARD-BLOCKED!
    assert classify_action_risk("run_tests", details={"cost_inr": 50.0})["auto_execute"] is False
    assert classify_action_risk("fix_bug", details={"enables_billing": True})["auto_execute"] is False


def test_g_and_h_owner_control_api_and_git_rollback(tmp_path: Path):
    # TEST G: Persistent Owner Control Centre API + Content QA blackdetect on existing file if present
    client = TestClient(app)
    s = client.get("/api/owner-control/summary")
    assert s.status_code == 200 and s.json()["policy"]["zero_budget_enforced"] is True

    db = SessionLocal()
    try:
        proj = db.query(ContentProject).filter(ContentProject.title.like("%2D Emotional Film%")).first()
        if proj and proj.final_video_asset_id:
            cr = review_content_video(db, proj.id)
            assert cr["ok"] is True and cr["duration_sec"] >= 180
            _cleanup_ids(db, [], [cr["review_id"]])
    finally:
        db.close()

    # TEST H: Isolated Git commit + safe revert rollback (NEVER touches real repo!)
    repo = tmp_path / "iso_repo"
    repo.mkdir()
    def _g(*args: str):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

    _g("init", "-b", "dev")
    _g("config", "user.email", "caif-test@example.local")
    _g("config", "user.name", "CAIF Test")
    f = repo / "app.txt"
    f.write_text("v1\n", encoding="utf-8")
    _g("add", "app.txt")
    _g("commit", "-m", "initial")

    f.write_text("v2-bad\n", encoding="utf-8")
    _g("add", "app.txt")
    _g("commit", "-m", "bad staging deploy")
    assert f.read_text(encoding="utf-8").strip() == "v2-bad"

    # Safe non-destructive rollback via git revert
    _g("revert", "--no-edit", "HEAD")
    assert f.read_text(encoding="utf-8").strip() == "v1"
