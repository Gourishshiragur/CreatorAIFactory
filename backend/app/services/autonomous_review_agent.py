"""CAIF Quality Assurance and Autonomous Review Agent (independent, zero-duplicate).

Reuses existing CAIF `AgentExecution`, `AuditLog`, `QualityReport`, `ProductionJob`,
`PublishingRecord`, and `QualityAssuranceService`. Never lets an agent approve its own work.
"""

from __future__ import annotations

import json
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import (
    AgentExecution,
    AuditLog,
    ContentProject,
    MediaAsset,
    ProductionJob,
    PublishingRecord,
    QualityReport,
)
from app.services.ffmpeg_service import FFmpegService
from app.services.qa_service import QualityAssuranceService

REVIEWER_AGENT_NAME = "caif_qa_autonomous_review_agent"

# Actions that execute autonomously when safety checks pass (zero manual approval friction!)
AUTO_APPROVED_ACTIONS = {
    "research_models",
    "isolated_venv_install",
    "run_tests",
    "fix_bug",
    "improve_agent",
    "update_docs",
    "generate_script",
    "generate_storyboard",
    "discover_free_resources",
    "retry_failed_job",
    "review_video",
    "git_commit_dev_branch",
    "deploy_staging",
}

# Actions that ALWAYS require explicit owner approval — NEVER bypassed!
OWNER_APPROVAL_REQUIRED_ACTIONS = {
    "spend_money",
    "enable_billing",
    "purchase_credits",
    "subscribe_service",
    "public_publish",
    "send_external_message",
    "delete_user_data",
    "delete_repo_or_branch",
    "change_account_security",
    "access_credentials",
    "irreversible_destructive",
}

SECURITY_DIFF_PATTERNS = [
    (r"(AIza|hf_|GOCSPX-|sk-)[0-9A-Za-z\-_]{18,}", "Hardcoded secret/API key detected in diff"),
    (r"\beval\s*\(", "Unsafe dynamic eval() detected"),
    (r"subprocess\.(run|Popen)\([^)]*shell\s*=\s*True", "Shell injection risk (shell=True)"),
    (r"curl\s+.*\|\s*(sh|bash)", "Unsafe piped remote script execution"),
    (r"git\s+push\s+.*(--force|-f)\b", "Forbidden force-push pattern"),
]


def classify_action_risk(
    action_type: str,
    details: dict[str, Any] | None = None,
    publishing_auto_authorized: bool = False,
) -> dict[str, Any]:
    """Central autonomy policy gate: auto-approve safe routine tasks, hard-block sensitive actions."""
    act = (action_type or "").strip().lower()
    info = details or {}

    # Always block money/billing even if mislabeled!
    if float(info.get("cost_inr") or 0) > 0 or info.get("enables_billing"):
        return {
            "action_type": act,
            "decision": "REQUIRES_OWNER_APPROVAL",
            "auto_execute": False,
            "reason": "Strict ₹0 policy: spending money or enabling billing requires explicit owner approval.",
        }

    if act == "public_publish" and not publishing_auto_authorized:
        return {
            "action_type": act,
            "decision": "REQUIRES_OWNER_APPROVAL",
            "auto_execute": False,
            "reason": "Public publishing requires explicit owner approval (or an explicit auto-publish policy).",
        }

    if act in OWNER_APPROVAL_REQUIRED_ACTIONS:
        return {
            "action_type": act,
            "decision": "REQUIRES_OWNER_APPROVAL",
            "auto_execute": False,
            "reason": f"Sensitive/irreversible action '{act}' always requires explicit owner approval.",
        }

    if act in AUTO_APPROVED_ACTIONS:
        return {
            "action_type": act,
            "decision": "AUTO_APPROVED",
            "auto_execute": True,
            "reason": f"Low-risk reversible task '{act}' is approved for autonomous execution.",
        }

    return {
        "action_type": act,
        "decision": "REQUIRES_OWNER_APPROVAL",
        "auto_execute": False,
        "reason": f"Unknown action '{act}' defaults to owner approval for safety.",
    }


def _record_review_execution(
    db: Session,
    workspace_id: str,
    task_kind: str,
    author_agent: str,
    verdict: str,
    input_payload: dict[str, Any],
    output_payload: dict[str, Any],
    error_message: str = "",
    project_id: str | None = None,
) -> AgentExecution:
    now = datetime.now(timezone.utc)
    rec = AgentExecution(
        id=str(uuid.uuid4()),
        project_id=project_id,
        agent_number=31,
        agent_key=REVIEWER_AGENT_NAME,
        agent_name="CAIF Quality Assurance and Autonomous Review Agent",
        status="completed" if verdict == "PASS" else "failed",
        execution_mode="local_rule_engine",
        provider_used="independent_review",
        input_summary={"task_kind": task_kind, "author_agent": author_agent, **input_payload},
        output_summary={"verdict": verdict, **output_payload},
        error_message=error_message[:600],
        started_at=now,
        completed_at=now,
    )
    db.add(rec)
    db.add(
        AuditLog(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            actor=REVIEWER_AGENT_NAME,
            action=f"review.{task_kind}.{verdict.lower()}",
            entity_type="review",
            entity_id=rec.id,
            details={"author_agent": author_agent, "verdict": verdict, "findings": output_payload.get("findings", [])[:5]},
            created_at=now,
        )
    )
    db.commit()
    db.refresh(rec)
    return rec


def review_development_task(
    db: Session,
    workspace_id: str,
    task_title: str,
    author_agent: str,
    git_diff_text: str,
    test_exit_code: int,
    test_output: str = "",
    attempt_number: int = 1,
    max_retries: int = 3,
    api_contract_ok: bool = True,
    migration_safe: bool = True,
) -> dict[str, Any]:
    """Independent code/test/security review loop. Never lets an agent approve its own work!"""
    findings: list[str] = []

    if (author_agent or "").strip().lower() == REVIEWER_AGENT_NAME:
        findings.append("SELF-REVIEW BLOCKED: an agent cannot approve its own implementation.")

    if int(test_exit_code) != 0:
        findings.append(f"Automated tests failed (exit_code={test_exit_code}). Evidence: {test_output[-300:].strip()}")

    if not api_contract_ok:
        findings.append("API contract compatibility check failed.")
    if not migration_safe:
        findings.append("Database migration safety check failed.")

    for pat, msg in SECURITY_DIFF_PATTERNS:
        if re.search(pat, git_diff_text or "", re.IGNORECASE):
            findings.append(f"SECURITY: {msg}")

    passed = len(findings) == 0
    if passed:
        verdict = "PASS"
        next_action = "proceed_to_commit_and_staging"
    elif attempt_number >= max_retries:
        verdict = "ESCALATE"
        next_action = "escalate_to_owner_with_evidence"
    else:
        verdict = "REJECT"
        next_action = "return_to_author_agent_for_correction"

    output = {
        "task_title": task_title,
        "verdict": verdict,
        "passed": passed,
        "attempt_number": attempt_number,
        "max_retries": max_retries,
        "next_action": next_action,
        "findings": findings,
        "correction_brief": (
            "Fix every listed finding, re-run automated tests until exit_code=0, and resubmit for independent review."
            if not passed
            else "Independent review passed — eligible for approved dev-branch commit and staging deployment."
        ),
    }
    rec = _record_review_execution(
        db=db,
        workspace_id=workspace_id,
        task_kind="development",
        author_agent=author_agent,
        verdict=verdict,
        input_payload={"task_title": task_title, "attempt": attempt_number, "test_exit_code": test_exit_code},
        output_payload=output,
        error_message="; ".join(findings),
    )
    return {"review_id": rec.id, **output}


def measure_temporal_motion(video_path: Path, sample_count: int = 8) -> dict[str, Any]:
    """Measure real frame-to-frame pixel delta to catch static slideshows disguised as animation."""
    ffmpeg = get_settings().resolve_ffmpeg()
    if not ffmpeg or not video_path.is_file():
        return {"ok": False, "motion_score": 0.0, "classification": "UNKNOWN"}
    import numpy as np

    probe = FFmpegService().probe(video_path)
    dur = float(probe.get("duration_sec") or 0.0)
    if dur < 0.5:
        return {"ok": False, "motion_score": 0.0, "classification": "TOO_SHORT"}
    w, h = 160, 90
    frames: list[np.ndarray] = []
    for i in range(sample_count):
        ts = min(max(0.05, dur * (i + 0.5) / sample_count), max(0.05, dur - 0.1))
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(video_path),
             "-frames:v", "1", "-s", f"{w}x{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            capture_output=True,
            timeout=15,
        )
        if proc.returncode == 0 and len(proc.stdout) == w * h * 3:
            frames.append(np.frombuffer(proc.stdout, dtype=np.uint8).astype(np.float32))
    if len(frames) < 2:
        return {"ok": False, "motion_score": 0.0, "classification": "UNREADABLE"}
    deltas = [float(np.mean(np.abs(frames[i] - frames[i - 1]))) for i in range(1, len(frames))]
    avg_delta = sum(deltas) / len(deltas)
    # Also compute adjacent short-step delta (0.15s apart) to distinguish static holds from real animation
    t_mid = max(0.2, dur * 0.5)
    pair: list[np.ndarray] = []
    for dt in (0.0, 0.15):
        p2 = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", f"{t_mid + dt:.2f}", "-i", str(video_path),
             "-frames:v", "1", "-s", f"{w}x{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            capture_output=True,
            timeout=15,
        )
        if p2.returncode == 0 and len(p2.stdout) == w * h * 3:
            pair.append(np.frombuffer(p2.stdout, dtype=np.uint8).astype(np.float32))
    short_delta = float(np.mean(np.abs(pair[1] - pair[0]))) if len(pair) == 2 else 0.0

    if short_delta < 0.8 and avg_delta < 2.0:
        cls = "STATIC_SLIDESHOW_REJECTED"
    elif short_delta >= 2.2:
        cls = "GENUINE_TEMPORAL_MOTION"
    else:
        cls = "SUBTLE_MOTION"
    return {
        "ok": True,
        "frames_sampled": len(frames),
        "avg_scene_delta": round(avg_delta, 2),
        "short_step_015s_delta": round(short_delta, 2),
        "motion_score": round(min(100.0, short_delta * 10.0 + avg_delta * 1.5), 1),
        "classification": cls,
        "is_static_slideshow": cls == "STATIC_SLIDESHOW_REJECTED",
    }


def detect_black_frames(video_path: Path, min_black_sec: float = 1.5) -> dict[str, Any]:
    """Run real FFmpeg blackdetect filter to catch missing/black/corrupted scenes."""
    ffmpeg = get_settings().resolve_ffmpeg()
    if not ffmpeg or not video_path.is_file():
        return {"ok": False, "black_segments": [], "error": "FFmpeg or video missing."}
    try:
        proc = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-nostats",
                "-i", str(video_path),
                "-vf", f"blackdetect=d={min_black_sec}:pix_th=0.10",
                "-an", "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        segs = re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)", proc.stderr or "")
        parsed = [{"start": float(a), "end": float(b), "duration": float(c)} for a, b, c in segs]
        return {"ok": True, "black_segment_count": len(parsed), "black_segments": parsed}
    except Exception as exc:
        return {"ok": False, "black_segments": [], "error": str(exc)[:180]}


def review_content_video(
    db: Session,
    project_id: str,
    video_path: str | None = None,
    author_agent: str = "production_pipeline",
) -> dict[str, Any]:
    """Independent end-to-end content QA (duration, resolution, fps, audio sync, black frames, corruption)."""
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj:
        return {"ok": False, "error": "Project not found."}

    target_path: Path | None = Path(video_path) if video_path else None
    if target_path is None and proj.final_video_asset_id:
        asset = db.query(MediaAsset).filter(MediaAsset.id == proj.final_video_asset_id).first()
        if asset and asset.file_path:
            target_path = Path(asset.file_path)

    if not target_path or not target_path.is_file():
        verdict = "REJECT"
        out = {"passed": False, "verdict": verdict, "findings": ["Video file missing — cannot approve incomplete output."], "next_action": "return_for_regeneration"}
        rec = _record_review_execution(db, proj.workspace_id, "content_video", author_agent, verdict, {"project_id": proj.id}, out, out["findings"][0])
        return {"ok": True, "review_id": rec.id, **out}

    assets = db.query(MediaAsset).filter(MediaAsset.project_id == proj.id).all()
    qa = QualityAssuranceService().inspect_project_video(
        project=proj,
        video_path=target_path,
        assets=assets,
        min_duration_sec=float(proj.duration_target_sec or 180) * 0.85,
    )
    bf = detect_black_frames(target_path, min_black_sec=2.5)
    motion = measure_temporal_motion(target_path)
    findings = list(qa.get("defects") or [])
    if bf.get("ok") and bf.get("black_segment_count", 0) > 2:
        findings.append(f"Detected {bf['black_segment_count']} extended black segments (>2.5s).")
    if motion.get("ok") and motion.get("is_static_slideshow"):
        findings.append("STATIC SLIDESHOW DETECTED: temporal motion score too low for real animation/video.")

    passed = bool(qa.get("passed")) and len(findings) == 0
    verdict = "PASS" if passed else "REJECT"
    probe = qa.get("checks", {}).get("probe") or {}
    out = {
        "project_id": proj.id,
        "video_path": str(target_path),
        "overall_score": qa.get("overall_score", 0.0),
        "verdict": verdict,
        "passed": passed,
        "duration_sec": probe.get("duration_sec", 0.0),
        "requested_duration_sec": proj.duration_target_sec,
        "resolution": f"{probe.get('width', 0)}x{probe.get('height', 0)}",
        "black_frames": bf,
        "temporal_motion": motion,
        "findings": findings,
        "next_action": "ready_for_owner_publish_approval" if passed else "return_for_correction",
    }
    rec = _record_review_execution(
        db=db,
        workspace_id=proj.workspace_id,
        task_kind="content_video",
        author_agent=author_agent,
        verdict=verdict,
        input_payload={"project_id": proj.id, "video": target_path.name},
        output_payload=out,
        error_message="; ".join(findings),
        project_id=proj.id,
    )
    return {"ok": True, "review_id": rec.id, **out}


def get_owner_control_summary(db: Session) -> dict[str, Any]:
    """Unified Owner Control Centre snapshot reusing existing CAIF tables."""
    from app.services.worker_protocol import list_workers_status

    reviews = (
        db.query(AgentExecution)
        .filter(AgentExecution.agent_key == REVIEWER_AGENT_NAME)
        .order_by(AgentExecution.started_at.desc())
        .limit(25)
        .all()
    )
    running_agents = db.query(AgentExecution).filter(AgentExecution.status == "running").count()
    auto_completed = sum(1 for r in reviews if (r.output_summary or {}).get("verdict") == "PASS")
    rejected = sum(1 for r in reviews if (r.output_summary or {}).get("verdict") == "REJECT")
    escalated = sum(1 for r in reviews if (r.output_summary or {}).get("verdict") == "ESCALATE")

    awaiting_resources = db.query(ProductionJob).filter(ProductionJob.status.in_(["waiting_for_provider", "waiting_for_quota"])).count()
    pending_pub_approvals = (
        db.query(PublishingRecord)
        .filter(PublishingRecord.approval_status == "pending_approval")
        .count()
    )
    pending_job_approvals = db.query(ProductionJob).filter(ProductionJob.status == "waiting_for_approval").count()

    security_alerts = (
        db.query(AuditLog)
        .filter(AuditLog.action.like("%reject%") | AuditLog.action.like("%security%"))
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    qreports = db.query(QualityReport).order_by(QualityReport.created_at.desc()).limit(10).all()

    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "reviewer_agent": REVIEWER_AGENT_NAME,
        "counts": {
            "running_autonomous_agents": running_agents,
            "tasks_auto_approved_passed": auto_completed,
            "tasks_awaiting_resources": awaiting_resources,
            "tasks_rejected_by_review": rejected,
            "tasks_escalated_for_correction": escalated,
            "tasks_requiring_owner_approval": pending_pub_approvals + pending_job_approvals,
            "security_alerts": len(security_alerts),
        },
        "workers": list_workers_status(),
        "recent_reviews": [
            {
                "id": r.id,
                "task_kind": (r.input_summary or {}).get("task_kind", ""),
                "author_agent": (r.input_summary or {}).get("author_agent", ""),
                "verdict": (r.output_summary or {}).get("verdict", ""),
                "findings": (r.output_summary or {}).get("findings", []),
                "next_action": (r.output_summary or {}).get("next_action", ""),
                "started_at": r.started_at.isoformat() if r.started_at else "",
            }
            for r in reviews
        ],
        "quality_scores": [
            {
                "project_id": q.project_id,
                "overall_score": q.overall_score,
                "passed": q.passed,
                "revision_stage": q.revision_stage,
                "defects": q.defects,
            }
            for q in qreports
        ],
        "policy": {
            "auto_approved_count": len(AUTO_APPROVED_ACTIONS),
            "owner_approval_required_count": len(OWNER_APPROVAL_REQUIRED_ACTIONS),
            "zero_budget_enforced": True,
            "public_publish_requires_approval": True,
        },
    }
