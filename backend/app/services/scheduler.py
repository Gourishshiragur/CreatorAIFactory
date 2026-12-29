from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import ContentProject, ProductionJob
from app.database.session import session_scope
from app.providers.hardware import check_resource_guard
from app.workflows.orchestrator import CAIFOrchestrator

logger = logging.getLogger(__name__)

WORKER_ID = f"caif-worker-{os.getpid()}"
HEAVY_JOB_TYPES = {"full_production", "render_2d", "render_3d"}


def recover_interrupted_jobs(db: Session) -> int:
    """Crash recovery: reset any jobs stuck in 'running' from an abrupt shutdown back to 'pending'."""
    stuck = db.query(ProductionJob).filter(ProductionJob.status == "running").all()
    for job in stuck:
        job.status = "pending"
        job.locked_by = None
        job.locked_at = None
        job.current_stage = "recovered_after_restart"
        job.next_run_at = datetime.now(timezone.utc)
    if stuck:
        db.commit()
    return len(stuck)


ACTIVE_JOB_STATUSES = ("pending", "running", "waiting_for_provider", "waiting_for_quota")


def enqueue_job(
    db: Session,
    workspace_id: str,
    job_type: str,
    payload: dict[str, Any],
    project_id: str | None = None,
    priority: int = 5,
    idempotency_key: str | None = None,
    scheduled_for: datetime | None = None,
) -> ProductionJob:
    if idempotency_key:
        existing = db.query(ProductionJob).filter(ProductionJob.idempotency_key == idempotency_key).first()
        if existing:
            return existing
    def _merge_latest_payload(existing_job: ProductionJob, new_payload: dict[str, Any]) -> bool:
        """Merge latest edited prompt/settings into an active job without creating a duplicate job ID."""
        from sqlalchemy.orm.attributes import flag_modified
        cur = dict(existing_job.payload or {})
        incoming = dict(new_payload or {})
        compare_keys = [k for k in incoming.keys() if not k.startswith("_")]
        changed = any(cur.get(k) != incoming.get(k) for k in compare_keys)
        if not changed:
            return False
        rev = int(cur.get("_edit_revision") or 1) + 1
        cur.update(incoming)
        cur["_edit_revision"] = rev
        existing_job.payload = cur
        flag_modified(existing_job, "payload")
        if existing_job.status in ("pending", "waiting_for_provider", "waiting_for_quota"):
            existing_job.current_stage = f"Updated with latest edits (rev {rev})"
        else:
            existing_job.current_stage = f"Latest edits saved (rev {rev}) — check before final render"
        db.commit()
        db.refresh(existing_job)
        logger.info("Updated active job %s in place with latest payload (rev %d).", existing_job.id, rev)
        return True

    # Prevent duplicate jobs when user double-clicks or submits the same project repeatedly
    if project_id:
        existing_active = (
            db.query(ProductionJob)
            .filter(
                ProductionJob.workspace_id == workspace_id,
                ProductionJob.project_id == project_id,
                ProductionJob.job_type == job_type,
                ProductionJob.status.in_(ACTIVE_JOB_STATUSES),
                ProductionJob.cancel_requested == False,
            )
            .order_by(ProductionJob.created_at.desc())
            .first()
        )
        if existing_active:
            _merge_latest_payload(existing_active, payload)
            logger.info("Reusing active job %s for project %s (prevented duplicate enqueue).", existing_active.id, project_id)
            return existing_active
    title_key = str((payload or {}).get("title") or "").strip().lower()
    if title_key and job_type == "full_production":
        active_same_type = (
            db.query(ProductionJob)
            .filter(
                ProductionJob.workspace_id == workspace_id,
                ProductionJob.job_type == job_type,
                ProductionJob.status.in_(ACTIVE_JOB_STATUSES),
                ProductionJob.cancel_requested == False,
            )
            .all()
        )
        for cand in active_same_type:
            ct = str((cand.payload or {}).get("title") or "").strip().lower()
            if ct == title_key:
                _merge_latest_payload(cand, payload)
                logger.info("Reusing active job %s matching title '%s' (prevented duplicate click).", cand.id, title_key)
                return cand
    job = ProductionJob(
        workspace_id=workspace_id,
        project_id=project_id,
        job_type=job_type,
        priority=max(1, min(10, priority)),
        status="pending",
        progress_pct=0,
        current_stage="queued",
        payload=payload,
        idempotency_key=idempotency_key,
        next_run_at=scheduled_for or datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    try:
        from app.services.academy_production_observer import observe_job_async
        observe_job_async(job.id, event_type="enqueued", stage_hint="queued")
    except Exception:
        pass
    return job


def _claim_next_job(db: Session) -> ProductionJob | None:
    now = datetime.now(timezone.utc)
    candidates = (
        db.query(ProductionJob)
        .filter(
            ProductionJob.status.in_(["pending", "waiting_for_quota"]),
            ProductionJob.cancel_requested == False,
            ProductionJob.next_run_at <= now,
        )
        .order_by(ProductionJob.priority.asc(), ProductionJob.created_at.asc())
        .limit(10)
        .all()
    )
    for job in candidates:
        if job.job_type in HEAVY_JOB_TYPES:
            ok, reason = check_resource_guard()
            if not ok:
                job.waiting_reason = reason
                job.current_stage = "waiting_for_resources"
                job.next_run_at = now + timedelta(seconds=30)
                db.commit()
                continue
        job.status = "running"
        job.locked_by = WORKER_ID
        job.locked_at = now
        job.started_at = job.started_at or now
        job.attempts += 1
        job.waiting_reason = ""
        db.commit()
        db.refresh(job)
        try:
            from app.services.academy_production_observer import observe_job_async
            observe_job_async(job.id, event_type="started", stage_hint="running")
        except Exception:
            pass
        return job
    return None


def execute_single_job_sync(job_id: str) -> None:
    orchestrator = CAIFOrchestrator()
    with session_scope() as db:
        job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
        if not job or job.cancel_requested:
            if job and job.cancel_requested:
                job.status = "cancelled"
                job.current_stage = "cancelled"
                db.commit()
            return

        def _prog(pct: int, stage: str) -> None:
            with session_scope() as pdb:
                pj = pdb.query(ProductionJob).filter(ProductionJob.id == job_id).first()
                if pj:
                    pj.progress_pct = pct
                    pj.current_stage = stage[:120]

        # Fast direct path for daily autonomous YouTube Shorts Trend Research Agent
        if job.job_type == "youtube_shorts_trend_research":
            from app.services.trends_service import TrendDiscoveryService
            per_ch = int((job.payload or {}).get("per_channel") or 5)
            rep = TrendDiscoveryService().run_youtube_shorts_research_cycle(db, job.workspace_id, per_channel=per_ch)
            job.result = {
                "candidates_total": rep.get("candidates_total", 0),
                "shorts_count": rep.get("shorts_count", 0),
                "emerging_count": rep.get("emerging_count", 0),
                "saved_new_db_rows": rep.get("saved_new_db_rows", 0),
                "checked_at": rep.get("checked_at", ""),
            }
            if rep.get("ok"):
                job.status = "completed"
                job.progress_pct = 100
                job.current_stage = "completed"
                job.error_message = ""
                job.completed_at = datetime.now(timezone.utc)
            else:
                job.status = "failed"
                job.current_stage = "failed:youtube_shorts_feeds"
                job.error_message = "; ".join(rep.get("feed_errors") or ["All feeds unavailable"])[:500]
            job.locked_by = None
            job.locked_at = None
            db.commit()
            try:
                from app.services.academy_production_observer import observe_job_async
                observe_job_async(job.id, event_type=job.status, stage_hint=job.current_stage)
            except Exception:
                pass
            return

        # Fast direct path for owner rejection -> analysis -> revision workflow (preserves originals!)
        if job.job_type == "owner_rejection_revision":
            from app.database.models import PublishingRecord
            payload = job.payload or {}
            rec_id = str(payload.get("record_id") or "")
            analysis = payload.get("analysis") or {}
            reason = str(payload.get("rejection_reason") or "")
            now_iso = datetime.now(timezone.utc).isoformat()
            rec = db.query(PublishingRecord).filter(PublishingRecord.id == rec_id).first() if rec_id else None
            if rec:
                meta = dict(rec.platform_response) if isinstance(rec.platform_response, dict) else {}
                hist = list(meta.get("review_history") or [])
                hist.append({
                    "event": "revision_planned",
                    "actor": "production_orchestrator",
                    "timestamp": now_iso,
                    "revision_job_id": job.id,
                    "detected_issues": analysis.get("detected_issues", []),
                    "targeted_agents": analysis.get("targeted_agents", []),
                    "revision_actions": analysis.get("revision_actions", []),
                    "original_preserved": True,
                })
                meta["review_history"] = hist
                rec.platform_response = meta
            job.result = {
                "record_id": rec_id,
                "original_asset_preserved": str(payload.get("preserve_original_asset_id") or ""),
                "detected_issues": analysis.get("detected_issues", []),
                "targeted_agents": analysis.get("targeted_agents", []),
                "revision_reason": reason,
                "note": "Revision brief created & originals preserved; awaiting scene re-render with updated parameters before returning to Owner Review.",
            }
            job.status = "completed"
            job.progress_pct = 100
            job.current_stage = "revision_brief_ready"
            job.completed_at = datetime.now(timezone.utc)
            job.locked_by = None
            job.locked_at = None
            db.commit()
            return

        # Fast direct path for daily autonomous YouTube Animation Shorts Research
        if job.job_type == "youtube_animation_trend_research":
            from app.services.trends_service import TrendDiscoveryService
            per_ch = int((job.payload or {}).get("per_channel") or 4)
            rep = TrendDiscoveryService().run_animation_shorts_research_cycle(db, job.workspace_id, per_channel=per_ch)
            job.result = {
                "candidates_total": rep.get("candidates_total", 0),
                "shorts_count": rep.get("shorts_count", 0),
                "emerging_count": rep.get("emerging_count", 0),
                "saved_new_db_rows": rep.get("saved_new_db_rows", 0),
                "checked_at": rep.get("checked_at", ""),
            }
            if rep.get("ok"):
                job.status = "completed"
                job.progress_pct = 100
                job.current_stage = "completed"
                job.error_message = ""
                job.completed_at = datetime.now(timezone.utc)
            else:
                job.status = "failed"
                job.current_stage = "failed:youtube_animation_feeds"
                job.error_message = "; ".join(rep.get("feed_errors") or ["All animation feeds unavailable"])[:500]
            job.locked_by = None
            job.locked_at = None
            db.commit()
            return

        res = orchestrator.run_workflow(
            db=db,
            workspace_id=job.workspace_id,
            job_type=job.job_type,
            payload=job.payload or {},
            job_id=job.id,
            project_id=job.project_id,
            initial_state=job.checkpoint_state or {},
            progress_cb=_prog,
        )

        # Persist resumable checkpoint state
        job.checkpoint_state = _json_safe(res.get("context_state", {}))
        job.result = {
            "engine": res.get("engine"),
            "completed_steps": res.get("completed_steps", []),
            "final_video_asset_id": res.get("context_state", {}).get("final_video_asset_id"),
            "qa_passed": res.get("context_state", {}).get("qa_passed"),
        }

        if job.cancel_requested:
            job.status = "cancelled"
            job.current_stage = "cancelled"
        elif res.get("ok"):
            job.status = "completed"
            job.progress_pct = 100
            job.current_stage = "completed"
            job.error_message = ""
            job.completed_at = datetime.now(timezone.utc)
        elif res.get("waiting_step"):
            job.status = "waiting_for_provider"
            job.blocked_provider = res.get("waiting_step", "")
            job.waiting_reason = res.get("waiting_reason", "Provider not eligible/available yet.")
            job.current_stage = f"waiting:{job.blocked_provider}"
            job.next_run_at = datetime.now(timezone.utc) + timedelta(minutes=15)
            if job.project_id:
                proj = db.query(ContentProject).filter(ContentProject.id == job.project_id).first()
                if proj:
                    proj.status = "waiting_for_provider"
        else:
            job.error_message = res.get("error", "Unknown workflow failure")[:1000]
            if job.attempts < job.max_attempts:
                backoff_sec = min(900, 15 * (2 ** job.attempts))
                job.status = "pending"
                job.current_stage = f"retry_scheduled ({job.attempts}/{job.max_attempts})"
                job.next_run_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_sec)
            else:
                job.status = "failed"
                job.current_stage = f"failed:{res.get('failed_step', 'unknown')}"
                if job.project_id:
                    proj = db.query(ContentProject).filter(ContentProject.id == job.project_id).first()
                    if proj:
                        proj.status = "failed"
        job.locked_by = None
        job.locked_at = None
        db.commit()
        try:
            from app.services.academy_production_observer import observe_job_async
            observe_job_async(job.id, event_type=job.status, stage_hint=job.current_stage)
        except Exception:
            pass


def _json_safe(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in data.items():
        if k == "lipsync_envelope":
            continue  # Skip large per-frame array inside SQLite checkpoint JSON
        if isinstance(v, (str, int, float, bool, type(None), list, dict)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


def ensure_daily_youtube_shorts_job(db: Session, workspace_id: str | None = None) -> ProductionJob | None:
    """Guarantee at most one autonomous daily YouTube Shorts research job per UTC date."""
    from app.database.models import Workspace
    ws_id = workspace_id
    if not ws_id:
        ws = db.query(Workspace).first()
        if not ws:
            return None
        ws_id = ws.id
    day_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return enqueue_job(
        db=db,
        workspace_id=ws_id,
        job_type="youtube_shorts_trend_research",
        priority=4,
        payload={"per_channel": 5, "schedule": "daily", "day_utc": day_key},
        idempotency_key=f"daily_yt_shorts:{ws_id}:{day_key}",
    )


def ensure_daily_animation_shorts_job(db: Session, workspace_id: str | None = None) -> ProductionJob | None:
    """Guarantee at most one autonomous daily YouTube Animation Shorts research job per UTC date."""
    from app.database.models import Workspace
    ws_id = workspace_id
    if not ws_id:
        ws = db.query(Workspace).first()
        if not ws:
            return None
        ws_id = ws.id
    day_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return enqueue_job(
        db=db,
        workspace_id=ws_id,
        job_type="youtube_animation_trend_research",
        priority=4,
        payload={"per_channel": 4, "schedule": "daily", "day_utc": day_key},
        idempotency_key=f"daily_yt_animation:{ws_id}:{day_key}",
    )


class BackgroundScheduler:
    """Single-worker async loop suitable for low-RAM Windows laptops (concurrency=1)."""

    def __init__(self) -> None:
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        with session_scope() as db:
            recovered = recover_interrupted_jobs(db)
            if recovered:
                logger.info("Recovered %d interrupted job(s) after restart.", recovered)
            try:
                ensure_daily_youtube_shorts_job(db)
                ensure_daily_animation_shorts_job(db)
            except Exception as exc:
                logger.warning("Daily YouTube Shorts schedule check skipped: %s", exc)
        self._stop.clear()
        self._task = asyncio.create_task(self._loop(), name="caif-scheduler")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self._task.cancel()

    async def _loop(self) -> None:
        poll = get_settings().caif_worker_poll_seconds
        while not self._stop.is_set():
            job_id: str | None = None
            try:
                with session_scope() as db:
                    job = _claim_next_job(db)
                    if job:
                        job_id = job.id
                if job_id:
                    await asyncio.to_thread(execute_single_job_sync, job_id)
                else:
                    await asyncio.wait_for(self._stop.wait(), timeout=poll)
            except asyncio.TimeoutError:
                continue
            except Exception as exc:
                logger.exception("Scheduler loop error: %s", exc)
                await asyncio.sleep(poll)
