"""Hands-On Production Engineering Workbench for Architect Academy.

Allows learners to trace actual captured CAIF production data end-to-end, run real
read-only SQLite diagnostic queries, independently diagnose root causes before seeing
solutions, modify stage logic + write assertions in an isolated AST-guarded replay
sandbox, compare Before vs After execution, inspect performance bottlenecks, and export
safe code-review proposals — NEVER mutating live or active production jobs.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import math
import re
import statistics
import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.models import (
    AcademyEngineeringReplay,
    AcademyLessonProgress,
    AcademyProductionObservation,
    AgentExecution,
    AnalyticsRecord,
    ContentProject,
    MediaAsset,
    ProductionJob,
    PublishingRecord,
    QualityReport,
    SimulationAttempt,
)
from app.services.academy_production_observer import _redact, observe_job_sync

# Safe read-only table allowlist for live diagnostic SQL (never exposes secrets/credentials/tokens!)
_ALLOWED_SQL_TABLES = (
    "production_jobs",
    "content_projects",
    "agent_executions",
    "media_assets",
    "quality_reports",
    "publishing_records",
    "analytics_records",
    "content_ideas",
    "academy_production_observations",
)
_FORBIDDEN_SQL = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|ATTACH|DETACH|REPLACE|VACUUM|REINDEX|PRAGMA|EXPLAIN|SAVEPOINT|BEGIN|COMMIT|ROLLBACK|LOAD_EXTENSION|CREDENTIALS|PROVIDER_CREDENTIALS|USERS|OAUTH|SECRETS)\b",
    re.I,
)
_FORBIDDEN_AST_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "input", "breakpoint",
    "globals", "locals", "vars", "getattr", "setattr", "delattr", "dir",
    "os", "sys", "subprocess", "socket", "shutil", "pathlib", "urllib", "requests",
}


def _safe_sql_check(query: str) -> tuple[bool, str]:
    q = (query or "").strip().rstrip(";")
    if not q:
        return False, "SQL query is empty."
    if ";" in q:
        return False, "Only a single read-only SELECT statement is permitted."
    first_tok = q.split()[0].upper()
    if first_tok not in ("SELECT", "WITH"):
        return False, "Only read-only SELECT or WITH queries are permitted against live CAIF tables."
    if _FORBIDDEN_SQL.search(q):
        return False, "Forbidden statement or protected table referenced in read-only diagnostic sandbox."
    # Ensure every referenced FROM/JOIN table is in the explicit non-secret allowlist
    refs = re.findall(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", q, re.I)
    for tbl in refs:
        tl = tbl.lower()
        # Permit CTE aliases defined in the query itself
        if tl not in _ALLOWED_SQL_TABLES and not re.search(rf"\bWITH\b.*\b{re.escape(tbl)}\s+AS\s*\(", q, re.I | re.S):
            if not re.search(rf",\s*{re.escape(tbl)}\s+AS\s*\(", q, re.I):
                return False, f"Table '{tbl}' is not in the read-only Academy allowlist: {', '.join(_ALLOWED_SQL_TABLES)}."
    return True, q


def run_live_diagnostic_sql(db: Session, query: str) -> dict[str, Any]:
    """Run a strict read-only SELECT diagnostic query against CAIF SQLite with redaction & 50-row cap."""
    ok, res = _safe_sql_check(query)
    if not ok:
        return {"ok": False, "error": res}
    t0 = time.perf_counter()
    try:
        cursor = db.execute(text(res))
        cols = list(cursor.keys())
        raw_rows = cursor.fetchmany(50)
        rows = []
        for r in raw_rows:
            d = dict(zip(cols, r))
            red = _redact(d)
            rows.append([red.get(c) if red.get(c) is None else str(red.get(c))[:220] for c in cols])
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "mode": "READ_ONLY_LIVE_SQLITE",
            "columns": cols,
            "rows": rows,
            "row_count": len(rows),
            "elapsed_ms": ms,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300]}


def _build_replay_templates(job: ProductionJob, qa_row: QualityReport | None, focus_stage: str) -> dict[str, Any]:
    """Build realistic stage-specific starter fix + assertion test + hidden root-cause rubric."""
    err_l = f"{job.error_message} {job.waiting_reason} {focus_stage}".lower()
    qa_defects = (qa_row.defects or []) if qa_row else []
    qa_defect_str = " ".join(str(x) for x in qa_defects).lower()

    if "duration" in qa_defect_str or (qa_row and not qa_row.passed and "below required minimum" in qa_defect_str):
        return {
            "focus_stage": "duration_planning",
            "problem_brief": f"QA rejected job {job.id[:8]} with score {qa_row.overall_score}: {qa_defects[0]}. Fix `plan_scene_durations(scenes, min_total_sec)` so the video meets minimum duration without silent truncation.",
            "baseline_defect": str(qa_defects[0]),
            "rubric_keywords": ["duration", "minimum", "scene", "pad", "extend", "target", "qa", "assert"],
            "suggested_root_cause": "The planner allowed total rendered duration (8.0s) to fall below the project's minimum policy (180.0s), triggering a QA failure after rendering finished instead of validating shift-left during duration_planning.",
            "suggested_fix_notes": "Enforce `min_total_sec` inside `plan_scene_durations` BEFORE media rendering starts, scaling or extending scene durations deterministically and validating sum >= min_total_sec.",
            "starter_code": (
                "def plan_scene_durations(scenes, min_total_sec=180.0):\n"
                "    # TODO: Fix! Current code leaves total duration below min_total_sec.\n"
                "    return [float(s.get('duration_sec', 4.0)) for s in scenes]\n"
            ),
            "starter_tests": (
                "scenes = [{'id': 1, 'duration_sec': 4.0}, {'id': 2, 'duration_sec': 4.0}]\n"
                "planned = plan_scene_durations(scenes, min_total_sec=180.0)\n"
                "assert len(planned) == len(scenes), 'Scene count must stay unchanged'\n"
                "assert sum(planned) >= 180.0, f'Expected >= 180.0s, got {sum(planned):.1f}s'\n"
                "assert all(d > 0 for d in planned), 'Every scene must have positive duration'\n"
                "print('PASS: planned total =', round(sum(planned), 2), 'sec')\n"
            ),
            "sample_solution_hint": "Compute total = sum(raw); if total < min_total_sec: scale factor = min_total_sec / max(total, 1.0) and return [round(d * factor, 2) for d in raw].",
        }

    if "timeout" in err_l or "blender" in err_l or "animation_3d" in err_l:
        return {
            "focus_stage": "animation_3d",
            "problem_brief": f"Job {job.id[:8]} failed at `animation_3d`: {str(job.error_message)[:180]}. Fix `build_render_plan(shots, per_shot_timeout_s)` so a single heavy shot never times out the entire 300s Blender job.",
            "baseline_defect": str(job.error_message or "Blender subprocess timed out after 300 seconds")[:240],
            "rubric_keywords": ["timeout", "chunk", "shot", "split", "checkpoint", "retry", "samples", "eevee", "hardware"],
            "suggested_root_cause": "All 3D shots were rendered inside one monolithic 300s headless Blender subprocess on integrated Intel UHD graphics with no per-shot chunking or checkpoint resume, causing repeated full-job timeouts (3/3 attempts).",
            "suggested_fix_notes": "Split rendering into bounded per-shot chunks with adaptive sample caps and resume completed shots from manifest instead of re-rendering from frame 1.",
            "starter_code": (
                "def build_render_plan(shots, per_shot_timeout_s=90, max_batch_shots=2):\n"
                "    # TODO: Fix! Current code puts all shots into ONE risky batch with huge timeout risk.\n"
                "    return [{'shots': shots, 'timeout_s': 300, 'resume_enabled': False}]\n"
            ),
            "starter_tests": (
                "shots = ['s1', 's2', 's3', 's4', 's5']\n"
                "batches = build_render_plan(shots, per_shot_timeout_s=90, max_batch_shots=2)\n"
                "assert len(batches) >= 3, f'Expected chunked batches (>=3), got {len(batches)}'\n"
                "assert all(len(b['shots']) <= 2 for b in batches), 'Batch too large for CPU budget'\n"
                "assert all(b['timeout_s'] <= 90 for b in batches), 'Per-batch timeout must stay <= 90s'\n"
                "assert all(b['resume_enabled'] is True for b in batches), 'Resume checkpointing must be enabled'\n"
                "print('PASS: chunked into', len(batches), 'resumable batches')\n"
            ),
            "sample_solution_hint": "Slice shots in steps of max_batch_shots and attach {'shots': chunk, 'timeout_s': per_shot_timeout_s, 'resume_enabled': True}.",
        }

    if job.status == "waiting_for_provider" or "quota" in err_l or "waiting" in err_l:
        return {
            "focus_stage": job.blocked_provider or "ai_video_gen",
            "problem_brief": f"Job {job.id[:8]} paused cleanly in `waiting_for_provider` ({str(job.waiting_reason)[:160]}). Implement `decide_retry_action(attempts, quota_exhausted, allow_downgrade)` enforcing ₹0 honesty (no silent cartoon downgrade) and bounded exponential backoff.",
            "baseline_defect": str(job.waiting_reason or "Waiting for free provider/quota window")[:240],
            "rubric_keywords": ["quota", "backoff", "waiting", "downgrade", "preserve", "clip", "retry", "checkpoint"],
            "suggested_root_cause": "External free GPU/API capacity was unavailable or quota-limited. CAIF intentionally avoided silently substituting paid APIs or primitive cartoons, placing the job in waiting_for_provider.",
            "suggested_fix_notes": "Keep completed clips, return status='waiting_for_provider' with capped exponential backoff (<= 900s), and refuse silent downgrade unless owner explicitly permits it.",
            "starter_code": (
                "def decide_retry_action(attempts, quota_exhausted, allow_downgrade=False):\n"
                "    # TODO: Fix! Current code blindly retries immediately and downgrades quality.\n"
                "    return {'status': 'fallback_cartoon', 'backoff_sec': 0, 'preserve_clips': False}\n"
            ),
            "starter_tests": (
                "d1 = decide_retry_action(attempts=1, quota_exhausted=True, allow_downgrade=False)\n"
                "assert d1['status'] == 'waiting_for_provider', f'Bad status: {d1}'\n"
                "assert d1['preserve_clips'] is True, 'Must preserve already-generated clips'\n"
                "assert 15 <= d1['backoff_sec'] <= 900, f'Backoff out of safe bounds: {d1[\"backoff_sec\"]}'\n"
                "d2 = decide_retry_action(attempts=5, quota_exhausted=True, allow_downgrade=False)\n"
                "assert d2['backoff_sec'] <= 900 and d2['backoff_sec'] >= d1['backoff_sec']\n"
                "print('PASS: backoff =', d1['backoff_sec'], '->', d2['backoff_sec'])\n"
            ),
            "sample_solution_hint": "backoff = min(900, 15 * (2 ** max(1, attempts))); return {'status': 'waiting_for_provider', 'backoff_sec': backoff, 'preserve_clips': True}.",
        }

    return {
        "focus_stage": focus_stage or "queue_enqueue",
        "problem_brief": f"Audit job {job.id[:8]} payload handling. Fix `normalize_job_request(payload)` so duplicate whitespace/casing never creates duplicate jobs and missing/invalid durations get safe validated defaults.",
        "baseline_defect": "Payload deduplication & duration clamping need deterministic validation before enqueue.",
        "rubric_keywords": ["idempotency", "normalize", "hash", "duplicate", "validate", "schema", "duration", "clamp"],
        "suggested_root_cause": "Loose dict keys and case/whitespace differences in titles can bypass simple string matching and create duplicate jobs or out-of-range durations.",
        "suggested_fix_notes": "Trim/lowercase title for canonical idempotency key, strip control whitespace, and clamp duration_target_sec within [15, 1800].",
        "starter_code": (
            "def normalize_job_request(payload):\n"
            "    # TODO: Fix! Current code leaves dirty whitespace & unclamped duration.\n"
            "    return {'idempotency_key': payload.get('title', ''), 'duration_target_sec': payload.get('duration_target_sec', 0)}\n"
        ),
        "starter_tests": (
            "a = normalize_job_request({'title': '  My  Video ', 'duration_target_sec': -10})\n"
            "b = normalize_job_request({'title': 'my video', 'duration_target_sec': 5000})\n"
            "assert a['idempotency_key'] == b['idempotency_key'], 'Normalized keys must match'\n"
            "assert a['duration_target_sec'] >= 15, 'Negative duration must clamp to >= 15'\n"
            "assert b['duration_target_sec'] <= 1800, 'Excessive duration must clamp to <= 1800'\n"
            "print('PASS: canonical key =', a['idempotency_key'])\n"
        ),
        "sample_solution_hint": "norm = ' '.join(str(payload.get('title', '')).lower().split()); dur = max(15, min(1800, int(payload.get('duration_target_sec') or 60))).",
    }


def _validate_ast_safe(code: str) -> tuple[bool, str]:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, f"Syntax error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return False, "Imports are blocked inside the isolated Academy replay sandbox."
        if isinstance(node, ast.Attribute) and str(node.attr).startswith("__"):
            return False, f"Blocked dunder attribute '{node.attr}'."
        if isinstance(node, ast.Name) and node.id in _FORBIDDEN_AST_NAMES:
            return False, f"Blocked identifier '{node.id}' in replay sandbox."
    return True, ""


def _exec_replay_sandbox(custom_code: str, test_code: str, payload: dict[str, Any]) -> dict[str, Any]:
    combined = f"{custom_code}\n\n# --- LEARNER TESTS ---\n{test_code}"
    ok_ast, err_ast = _validate_ast_safe(combined)
    if not ok_ast:
        return {"ok": False, "tests_passed": False, "error": err_ast, "stdout": "", "elapsed_ms": 0.0}

    safe_builtins = {
        "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict,
        "enumerate": enumerate, "float": float, "int": int, "len": len,
        "list": list, "max": max, "min": min, "print": print, "range": range,
        "round": round, "set": set, "sorted": sorted, "str": str, "sum": sum,
        "tuple": tuple, "zip": zip, "AssertionError": AssertionError,
        "ValueError": ValueError, "TypeError": TypeError,
    }
    env: dict[str, Any] = {
        "__builtins__": safe_builtins,
        "captured_payload": _redact(payload),
        "math": math,
        "re": re,
        "json": json,
        "statistics": statistics,
    }
    buf = io.StringIO()
    t0 = time.perf_counter()
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(combined, "<caif_isolated_replay>", "exec"), env, env)
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "tests_passed": True,
            "execution_mode": "ISOLATED_REPLAY_SANDBOX",
            "stdout": buf.getvalue()[:3000],
            "error": "",
            "elapsed_ms": ms,
        }
    except AssertionError as exc:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "tests_passed": False,
            "execution_mode": "ISOLATED_REPLAY_SANDBOX",
            "stdout": buf.getvalue()[:3000],
            "error": f"AssertionError: {exc}",
            "elapsed_ms": ms,
        }
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "tests_passed": False,
            "execution_mode": "ISOLATED_REPLAY_SANDBOX",
            "stdout": buf.getvalue()[:3000],
            "error": f"{type(exc).__name__}: {exc}"[:400],
            "elapsed_ms": ms,
        }


def get_job_workbench_data(db: Session, job_id: str) -> dict[str, Any] | None:
    """Return full end-to-end data trace, live read-only SQL diagnostics, bottlenecks & replay history."""
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        return None
    obs = db.query(AcademyProductionObservation).filter(AcademyProductionObservation.job_id == job.id).first()
    if not obs:
        observe_job_sync(db, job.id, event_type="workbench_sync")
        obs = db.query(AcademyProductionObservation).filter(AcademyProductionObservation.job_id == job.id).first()

    execs = db.query(AgentExecution).filter(AgentExecution.job_id == job.id).order_by(AgentExecution.started_at.asc()).all()
    total_ms = sum(max(0, int(e.duration_ms or 0)) for e in execs) or 1
    bottlenecks = sorted(
        [
            {
                "stage_key": e.agent_key,
                "agent_name": e.agent_name,
                "status": e.status,
                "provider_used": e.provider_used,
                "duration_ms": int(e.duration_ms or 0),
                "pct_of_total": round((int(e.duration_ms or 0) / total_ms) * 100.0, 1),
                "retry_count": int(e.retry_count or 0),
                "error": _redact(e.error_message or ""),
            }
            for e in execs
        ],
        key=lambda x: x["duration_ms"],
        reverse=True,
    )

    proj = db.query(ContentProject).filter(ContentProject.id == job.project_id).first() if job.project_id else None
    assets = db.query(MediaAsset).filter(MediaAsset.job_id == job.id).all()
    if not assets and job.project_id:
        assets = db.query(MediaAsset).filter(MediaAsset.project_id == job.project_id).limit(12).all()
    qa_row = db.query(QualityReport).filter(QualityReport.project_id == job.project_id).order_by(QualityReport.created_at.desc()).first() if job.project_id else None
    pub_row = db.query(PublishingRecord).filter(PublishingRecord.project_id == job.project_id).order_by(PublishingRecord.created_at.desc()).first() if job.project_id else None
    analytics_cnt = db.query(AnalyticsRecord).filter(AnalyticsRecord.project_id == job.project_id).count() if job.project_id else 0

    # Full Source -> Transform -> Storage -> QA -> Delivery -> Analytics trace
    data_lineage = [
        {"hop": "1. Source Request", "store": "production_jobs.payload", "record_count": 1, "snapshot": _redact(job.payload or {})},
        {"hop": "2. Project Entity", "store": "content_projects", "record_count": 1 if proj else 0, "snapshot": _redact({"id": proj.id, "title": proj.title, "category": proj.category, "status": proj.status, "animation_mode": proj.animation_mode}) if proj else {}},
        {"hop": "3. Agent Transforms", "store": "agent_executions", "record_count": len(execs), "snapshot": {"completed": sum(1 for e in execs if e.status == "completed"), "failed": sum(1 for e in execs if e.status == "failed"), "total_duration_ms": total_ms}},
        {"hop": "4. Media Outputs", "store": "media_assets", "record_count": len(assets), "snapshot": [{"type": a.asset_type, "role": a.asset_role, "bytes": a.size_bytes, "provider": a.provider} for a in assets[:8]]},
        {"hop": "5. Quality Gate", "store": "quality_reports", "record_count": 1 if qa_row else 0, "snapshot": {"score": qa_row.overall_score, "passed": qa_row.passed, "defects": qa_row.defects} if qa_row else {}},
        {"hop": "6. Delivery Stage", "store": "publishing_records", "record_count": 1 if pub_row else 0, "snapshot": {"approval": pub_row.approval_status, "publish": pub_row.publish_status, "privacy": pub_row.privacy_status} if pub_row else {}},
        {"hop": "7. Feedback Loop", "store": "analytics_records", "record_count": analytics_cnt, "snapshot": {"note": "0 rows until live YouTube OAuth upload completes" if analytics_cnt == 0 else "live metrics collected"}},
    ]

    # Exact executable read-only SQLite diagnostic presets scoped to this real job
    sql_presets = [
        {
            "title": "Slowest Stages & Retries (This Job)",
            "sql": f"SELECT agent_key, status, provider_used, duration_ms, retry_count, error_message\nFROM agent_executions\nWHERE job_id = '{job.id}'\nORDER BY duration_ms DESC",
        },
        {
            "title": "Job Assets & Sizes",
            "sql": f"SELECT asset_type, asset_role, provider, duration_sec, size_bytes, file_path\nFROM media_assets\nWHERE project_id = '{job.project_id or ''}'\nORDER BY created_at DESC",
        },
        {
            "title": "Quality Reports (This Project)",
            "sql": f"SELECT overall_score, passed, copyright_passed, safety_passed, revision_stage, defects\nFROM quality_reports\nWHERE project_id = '{job.project_id or ''}'\nORDER BY created_at DESC",
        },
        {
            "title": "Cross-Job Failure Frequency",
            "sql": "SELECT job_type, status, current_stage, COUNT(*) AS job_cnt\nFROM production_jobs\nGROUP BY 1, 2, 3\nORDER BY job_cnt DESC",
        },
    ]

    replays = (
        db.query(AcademyEngineeringReplay)
        .filter(AcademyEngineeringReplay.source_job_id == job.id)
        .order_by(AcademyEngineeringReplay.updated_at.desc())
        .limit(10)
        .all()
    )
    replay_list = [_serialize_replay(r) for r in replays]

    return {
        "ok": True,
        "read_only_live": True,
        "eligible_for_replay": job.status != "running",
        "job": {
            "id": job.id,
            "title": (obs.title if obs else job.job_type),
            "job_type": job.job_type,
            "status": job.status,
            "current_stage": job.current_stage,
            "attempts": job.attempts,
            "max_attempts": job.max_attempts,
            "error_message": _redact(job.error_message or ""),
            "waiting_reason": _redact(job.waiting_reason or ""),
        },
        "data_lineage": data_lineage,
        "bottlenecks": bottlenecks[:15],
        "sql_presets": sql_presets,
        "allowed_sql_tables": list(_ALLOWED_SQL_TABLES),
        "replays": replay_list,
    }


def _serialize_replay(r: AcademyEngineeringReplay) -> dict[str, Any]:
    snap = r.baseline_snapshot or {}
    return {
        "id": r.id,
        "source_job_id": r.source_job_id,
        "source_job_status": r.source_job_status,
        "focus_stage": r.focus_stage,
        "execution_mode": "ISOLATED_REPLAY_SANDBOX",
        "problem_brief": snap.get("problem_brief", ""),
        "baseline_defect": snap.get("baseline_defect", ""),
        "diagnosis_submitted": r.diagnosis_submitted,
        "learner_diagnosis": r.learner_diagnosis,
        "diagnosis_score": r.diagnosis_score,
        "solution_revealed": r.solution_revealed,
        # Strictly hide suggested root cause & fix notes until learner submits independent diagnosis!
        "suggested_root_cause": snap.get("suggested_root_cause", "") if r.solution_revealed else "",
        "suggested_fix_notes": snap.get("suggested_fix_notes", "") if r.solution_revealed else "",
        "sample_solution_hint": snap.get("sample_solution_hint", "") if r.diagnosis_submitted else "",
        "custom_code": r.custom_code,
        "test_code": r.test_code,
        "last_replay_result": r.last_replay_result or {},
        "replay_count": r.replay_count,
        "updated_at": str(r.updated_at or "")[:19],
    }


def create_isolated_replay(db: Session, job_id: str, focus_stage: str = "") -> dict[str, Any]:
    """Snapshot a real non-running CAIF job into an isolated replay workspace."""
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        return {"ok": False, "status_code": 404, "error": "Production job not found."}
    if job.status == "running":
        return {"ok": False, "status_code": 409, "error": "Safety block: NEVER experiment directly on an active running production job."}

    qa_row = db.query(QualityReport).filter(QualityReport.project_id == job.project_id).order_by(QualityReport.created_at.desc()).first() if job.project_id else None
    tpl = _build_replay_templates(job, qa_row, focus_stage)

    row = AcademyEngineeringReplay(
        source_job_id=job.id,
        source_job_status=job.status,
        focus_stage=tpl["focus_stage"],
        baseline_snapshot={
            "problem_brief": tpl["problem_brief"],
            "baseline_defect": tpl["baseline_defect"],
            "baseline_status": job.status,
            "baseline_attempts": job.attempts,
            "rubric_keywords": tpl["rubric_keywords"],
            "suggested_root_cause": tpl["suggested_root_cause"],
            "suggested_fix_notes": tpl["suggested_fix_notes"],
            "sample_solution_hint": tpl["sample_solution_hint"],
            "payload": _redact(job.payload or {}),
        },
        custom_code=tpl["starter_code"],
        test_code=tpl["starter_tests"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "replay": _serialize_replay(row)}


def submit_independent_diagnosis(db: Session, replay_id: str, diagnosis_text: str, reveal_solution: bool = True) -> dict[str, Any]:
    row = db.query(AcademyEngineeringReplay).filter(AcademyEngineeringReplay.id == replay_id).first()
    if not row:
        return {"ok": False, "error": "Replay workspace not found."}
    txt = (diagnosis_text or "").strip()
    if len(txt) < 20:
        return {"ok": False, "error": "Write your own root-cause diagnosis first (at least 20 characters) before unlocking the suggested solution."}
    snap = row.baseline_snapshot or {}
    kws = snap.get("rubric_keywords") or []
    low = txt.lower()
    hits = [k for k in kws if k in low]
    score = round(min(100.0, ((len(hits) / max(1, len(kws))) * 80.0) + min(20.0, (len(txt.split()) / 40.0) * 20.0)), 1)

    row.diagnosis_submitted = True
    row.learner_diagnosis = txt[:4000]
    row.diagnosis_score = score
    if reveal_solution:
        row.solution_revealed = True
    db.commit()
    db.refresh(row)

    # Record honest evidence into SimulationAttempt
    db.add(SimulationAttempt(
        attempt_type="engineering_diagnosis",
        target_key=f"{row.source_job_id[:8]}:{row.focus_stage}",
        domain="ops",
        hypothesis=txt[:2000],
        evaluation_score=score,
        feedback={"replay_id": row.id, "concepts_hit": hits},
    ))
    db.commit()
    return {"ok": True, "replay": _serialize_replay(row), "concepts_hit": hits}


def execute_isolated_replay(db: Session, replay_id: str, custom_code: str, test_code: str) -> dict[str, Any]:
    row = db.query(AcademyEngineeringReplay).filter(AcademyEngineeringReplay.id == replay_id).first()
    if not row:
        return {"ok": False, "error": "Replay workspace not found."}
    snap = row.baseline_snapshot or {}
    res = _exec_replay_sandbox(custom_code, test_code, snap.get("payload") or {})

    comparison = {
        "before_live_baseline": {
            "mode": "CAPTURED_PRODUCTION_BASELINE",
            "status": snap.get("baseline_status", "unknown"),
            "defect": snap.get("baseline_defect", ""),
            "attempts": snap.get("baseline_attempts", 1),
        },
        "after_isolated_replay": {
            "mode": "ISOLATED_REPLAY_SANDBOX",
            "tests_passed": bool(res.get("tests_passed")),
            "elapsed_ms": res.get("elapsed_ms", 0.0),
            "stdout": res.get("stdout", ""),
            "error": res.get("error", ""),
        },
        "live_production_mutated": False,
    }
    row.custom_code = custom_code[:12000]
    row.test_code = test_code[:8000]
    row.last_replay_result = comparison
    row.replay_count += 1
    db.commit()
    db.refresh(row)

    # Score fix + test evidence honestly (only when tests actually execute and pass!)
    test_lines = sum(1 for ln in (test_code or "").splitlines() if "assert " in ln)
    fix_score = 100.0 if res.get("tests_passed") else (35.0 if res.get("ok") else 10.0)
    db.add(SimulationAttempt(
        attempt_type="engineering_fix_replay",
        target_key=f"{row.source_job_id[:8]}:{row.focus_stage}",
        domain="ops",
        level2_engineering=f"assertions={test_lines}, tests_passed={res.get('tests_passed')}",
        evaluation_score=fix_score,
        feedback={"replay_id": row.id, "tests_passed": bool(res.get("tests_passed")), "assertions_count": test_lines},
    ))
    db.commit()
    return {"ok": True, "replay": _serialize_replay(row), "comparison": comparison}


def export_fix_proposal(db: Session, replay_id: str) -> dict[str, Any]:
    row = db.query(AcademyEngineeringReplay).filter(AcademyEngineeringReplay.id == replay_id).first()
    if not row:
        return {"ok": False, "error": "Replay workspace not found."}
    passed = bool((row.last_replay_result or {}).get("after_isolated_replay", {}).get("tests_passed"))
    return {
        "ok": True,
        "ready_for_pr_review": passed and row.diagnosis_submitted,
        "auto_deployed": False,
        "workflow": "Isolated Replay -> Automated Assertions -> Git Branch -> Full Pytest Suite -> Owner Review -> Deploy",
        "source_job_id": row.source_job_id,
        "focus_stage": row.focus_stage,
        "diagnosis_score": row.diagnosis_score,
        "tests_passed": passed,
        "proposed_code": row.custom_code,
        "proposed_tests": row.test_code,
        "checklist": [
            f"[{'x' if row.diagnosis_submitted else ' '}] Independent root-cause diagnosis recorded",
            f"[{'x' if passed else ' '}] Isolated replay assertions passed",
            "[ ] Apply cleanly to target module on a feature branch (never directly on running jobs)",
            "[ ] Run full backend pytest suite + frontend build + live regression check",
            "[ ] Owner approves merge & deployment",
        ],
    }


def get_engineering_evaluation(db: Session) -> dict[str, Any]:
    """Honest 9-axis practical engineering evaluation — NEVER awards mastery for reading alone."""
    attempts = db.query(SimulationAttempt).all()
    lesson_progs = db.query(AcademyLessonProgress).all()
    replays = db.query(AcademyEngineeringReplay).all()

    def _avg(rows: list[Any]) -> float:
        return round(sum(float(r.evaluation_score) for r in rows) / len(rows), 1) if rows else 0.0

    quizzes = [lp for lp in lesson_progs if lp.status == "assessment_passed"]
    labs = [lp for lp in lesson_progs if lp.lab_validated]
    diag = [a for a in attempts if a.attempt_type == "engineering_diagnosis"]
    fixes = [a for a in attempts if a.attempt_type == "engineering_fix_replay"]
    passing_fixes = [f for f in fixes if (f.feedback or {}).get("tests_passed") is True]
    test_auth = [f for f in fixes if int((f.feedback or {}).get("assertions_count") or 0) >= 2 and (f.feedback or {}).get("tests_passed") is True]
    inc_sims = [a for a in attempts if a.attempt_type == "incident_simulation"]
    designs = [a for a in attempts if a.attempt_type == "design_challenge"]
    interviews = [a for a in attempts if a.attempt_type == "interview_practice"]

    axes = [
        {"skill": "1. Explain the Architecture", "evidence": f"{len(interviews)} interview(s), {len(designs)} design(s)", "score": _avg(interviews + designs)},
        {"skill": "2. Trace Data Movement", "evidence": f"{len(replays)} job replay(s) created", "score": min(100.0, len(replays) * 35.0)},
        {"skill": "3. Understand Code", "evidence": f"{len(quizzes)} lesson quiz(zes) passed", "score": min(100.0, len(quizzes) * 20.0)},
        {"skill": "4. Identify Root Causes", "evidence": f"{len(diag)} independent diagnosis(es)", "score": _avg(diag)},
        {"skill": "5. Debug Failures", "evidence": f"{len(inc_sims)} incident sim(s) solved", "score": _avg(inc_sims)},
        {"skill": "6. Implement Fixes", "evidence": f"{len(passing_fixes)}/{len(fixes)} passing replay fix(es)", "score": _avg(fixes)},
        {"skill": "7. Write Tests", "evidence": f"{len(test_auth)} fix(es) with 2+ passing assertions", "score": min(100.0, len(test_auth) * 50.0)},
        {"skill": "8. Improve Performance", "evidence": f"{len(labs)} validated lab(s) + bottleneck traces", "score": min(100.0, len(labs) * 25.0)},
        {"skill": "9. Defend Architecture Decisions", "evidence": f"{len(designs)} Socratic workshop review(s)", "score": _avg(designs)},
    ]
    return {
        "ok": True,
        "honest_policy": "Scores come ONLY from executed SQL/Python labs, independent diagnoses, passing replay fixes/tests, graded interviews, and design reviews — reading explanations alone scores 0%.",
        "axes": axes,
        "overall_readiness": round(sum(a["score"] for a in axes) / len(axes), 1),
    }
