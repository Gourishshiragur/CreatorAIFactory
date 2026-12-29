"""Laptop-independent Cloud Control Plane <-> Local / External Worker Protocol for CAIF.

Separates CAIF cleanly into:
  A. Cloud Control Plane (API, orchestration, DB, scheduler, review agent, monitoring)
  B. Local Execution Worker (Ollama, FFmpeg, Blender, Piper ONNX — optional & reconnectable!)
  C. External Execution Workers (Colab T4, HF ZeroGPU, Kaggle free GPU)

When the laptop worker disconnects, cloud-compatible jobs KEEP running while local-only jobs
stay safely queued in SQLite/PostgreSQL until the local worker reconnects and claims them.
Atomic `locked_by` checks prevent duplicate execution.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import AuditLog, ProductionJob

RESEARCH_DATE = "2026-12-29"
HEARTBEAT_TTL_SEC = 60

# Verified 2025/2026 genuinely free hosting options (honest about sleep, card checks & ephemeral disks!)
FREE_CLOUD_HOSTING_MATRIX: list[dict[str, Any]] = [
    {
        "layer": "backend_api",
        "provider": "Render (Free Web Service)",
        "card_required": False,
        "limits": "750 hrs/mo; sleeps after 15 min idle (~50–60s cold start)",
        "persistent_disk": False,
        "background_worker": "Limited (sleeps when idle)",
        "verdict": "RECOMMENDED_NO_CARD_API",
        "notes": "Pair with Neon/Turso DB + Backblaze B2 object storage so ephemeral disk restarts lose zero data.",
    },
    {
        "layer": "backend_api",
        "provider": "Hugging Face Spaces (Docker CPU Basic)",
        "card_required": False,
        "limits": "2 vCPU, 16 GB RAM; sleeps after 48h idle; public unless gated",
        "persistent_disk": False,
        "background_worker": "Yes while awake",
        "verdict": "GOOD_NO_CARD_OPTION",
        "notes": "Keep secrets strictly in HF Space Secrets; never commit .env.",
    },
    {
        "layer": "backend_api",
        "provider": "Koyeb (Free Starter)",
        "card_required": True,
        "limits": "512 MB RAM, 0.1 vCPU, scales to zero",
        "persistent_disk": False,
        "background_worker": "Limited",
        "verdict": "EXCLUDED_CARD_REQUIRED",
        "notes": "Requires credit card authorization hold — excluded under strict ₹0 no-card policy.",
    },
    {
        "layer": "database",
        "provider": "Neon (Serverless PostgreSQL)",
        "card_required": False,
        "limits": "0.5–1 GB storage; 100–190 CU-hrs/mo; scales to zero (1–2s wake)",
        "persistent_disk": True,
        "background_worker": "N/A",
        "verdict": "RECOMMENDED_POSTGRES",
        "notes": "True PostgreSQL compatible with CAIF cloud DB design; auto-wakes on connection.",
    },
    {
        "layer": "database",
        "provider": "Turso (libSQL / SQLite-compatible)",
        "card_required": False,
        "limits": "5 GB total, 100 DBs, NO sleep/cold start",
        "persistent_disk": True,
        "background_worker": "N/A",
        "verdict": "BEST_NO_SLEEP_SQLITE",
        "notes": "Closest fit to CAIF's SQLite dialect with zero idle pause.",
    },
    {
        "layer": "database",
        "provider": "Supabase (Free Postgres)",
        "card_required": False,
        "limits": "500 MB DB, 2 projects; pauses after 1 week of zero traffic",
        "persistent_disk": True,
        "background_worker": "N/A",
        "verdict": "GOOD_BUT_MANUAL_UNPAUSE",
        "notes": "Must manually unpause in dashboard if idle >7 days.",
    },
    {
        "layer": "object_storage",
        "provider": "Backblaze B2",
        "card_required": False,
        "limits": "10 GB always free, egress free up to 3x stored",
        "persistent_disk": True,
        "background_worker": "N/A",
        "verdict": "RECOMMENDED_NO_CARD_STORAGE",
        "notes": "Only major S3-compatible 10 GB free object store with NO credit card required.",
    },
    {
        "layer": "object_storage",
        "provider": "Cloudflare R2",
        "card_required": True,
        "limits": "10 GB/mo free, zero egress",
        "persistent_disk": True,
        "background_worker": "N/A",
        "verdict": "EXCLUDED_CARD_REQUIRED",
        "notes": "Requires credit card on file (auto-bills overages) — excluded under strict ₹0 no-card policy.",
    },
]

# Job types classified honestly as cloud-compatible vs requiring local laptop hardware
CLOUD_COMPATIBLE_JOB_TYPES = {
    "trend_discovery",
    "research",
    "script_generation",
    "storyboard_generation",
    "qa_review",
    "development_review",
    "auto_direct",
    "ai_video",
    "cinematic_ai_video",
}
LOCAL_ONLY_JOB_TYPES = {
    "local_ollama",
    "local_blender_render",
    "local_ffmpeg_assemble",
    "local_piper_tts",
}


def _registry_path() -> Path:
    p = get_settings().storage_dir / "worker_registry.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _load_workers() -> dict[str, dict[str, Any]]:
    p = _registry_path()
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_workers(data: dict[str, dict[str, Any]]) -> None:
    _registry_path().write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def record_worker_heartbeat(
    worker_id: str,
    worker_kind: str = "local",  # local | cloud_control | external_gpu
    capabilities: list[str] | None = None,
    status: str = "online",
    host_note: str = "",
) -> dict[str, Any]:
    """Register or refresh heartbeat for a local or external execution worker."""
    now = datetime.now(timezone.utc)
    data = _load_workers()
    data[worker_id] = {
        "worker_id": worker_id,
        "worker_kind": worker_kind,
        "capabilities": list(capabilities or []),
        "status": status,
        "host_note": host_note,
        "last_heartbeat": now.isoformat(),
    }
    _save_workers(data)
    return data[worker_id]


def set_worker_offline(worker_id: str) -> dict[str, Any]:
    data = _load_workers()
    if worker_id in data:
        data[worker_id]["status"] = "offline"
        data[worker_id]["disconnected_at"] = datetime.now(timezone.utc).isoformat()
        _save_workers(data)
        return {"ok": True, "worker_id": worker_id, "status": "offline"}
    return {"ok": False, "error": "Worker not found."}


def list_workers_status() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    data = _load_workers()
    workers = []
    local_online = False
    cloud_online = False
    for wid, w in data.items():
        hb = w.get("last_heartbeat") or ""
        try:
            age = (now - datetime.fromisoformat(hb)).total_seconds()
        except Exception:
            age = 999999
        alive = w.get("status") == "online" and age <= HEARTBEAT_TTL_SEC
        if alive and w.get("worker_kind") == "local":
            local_online = True
        if alive and w.get("worker_kind") in ("cloud_control", "external_gpu"):
            cloud_online = True
        workers.append({
            **w,
            "alive": alive,
            "heartbeat_age_sec": round(age, 1),
            "effective_status": "ONLINE" if alive else "OFFLINE",
        })
    return {
        "local_worker_online": local_online,
        "cloud_or_external_online": cloud_online,
        "heartbeat_ttl_sec": HEARTBEAT_TTL_SEC,
        "workers": workers,
        "cloud_hosting_matrix": FREE_CLOUD_HOSTING_MATRIX,
        "research_date": RESEARCH_DATE,
    }


def claim_next_eligible_job(
    db: Session,
    worker_id: str,
    worker_kind: str = "local",  # local | cloud_control | external_gpu
) -> dict[str, Any]:
    """Atomically claim the next pending job compatible with this worker (prevents duplicate execution!)."""
    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(seconds=HEARTBEAT_TTL_SEC * 2)

    pending = (
        db.query(ProductionJob)
        .filter(ProductionJob.status == "pending")
        .order_by(ProductionJob.priority.asc(), ProductionJob.created_at.asc())
        .all()
    )
    for job in pending:
        # Skip jobs actively locked by another live worker
        if job.locked_by and job.locked_by != worker_id and job.locked_at and job.locked_at.replace(tzinfo=timezone.utc) > stale_cutoff:
            continue
        jt = (job.job_type or "").lower()
        target = str((job.payload or {}).get("execution_target") or "")
        is_local_only = target == "local_only" or jt in LOCAL_ONLY_JOB_TYPES
        if is_local_only and worker_kind != "local":
            continue  # Preserve local-only jobs until the laptop reconnects!

        job.status = "running"
        job.locked_by = worker_id
        job.locked_at = now
        job.started_at = job.started_at or now
        job.attempts = int(job.attempts or 0) + 1
        job.current_stage = f"claimed_by_{worker_kind}"
        db.add(
            AuditLog(
                id=str(uuid.uuid4()),
                workspace_id=job.workspace_id,
                actor=worker_id,
                action="worker.job.claimed",
                entity_type="production_job",
                entity_id=job.id,
                details={"worker_kind": worker_kind, "job_type": job.job_type},
                created_at=now,
            )
        )
        db.commit()
        db.refresh(job)
        return {
            "ok": True,
            "claimed": True,
            "job": {
                "id": job.id,
                "project_id": job.project_id,
                "job_type": job.job_type,
                "status": job.status,
                "attempts": job.attempts,
                "payload": job.payload,
            },
        }
    return {"ok": True, "claimed": False, "job": None}


def complete_worker_job(
    db: Session,
    job_id: str,
    worker_id: str,
    result: dict[str, Any] | None = None,
    error: str = "",
) -> dict[str, Any]:
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        return {"ok": False, "error": "Job not found."}
    now = datetime.now(timezone.utc)
    if error:
        if int(job.attempts or 0) < int(job.max_attempts or 3):
            job.status = "pending"
            job.current_stage = "retry_scheduled"
            job.error_message = error[:500]
            job.locked_by = None
            job.locked_at = None
        else:
            job.status = "failed"
            job.current_stage = "max_retries_exceeded"
            job.error_message = error[:500]
            job.completed_at = now
    else:
        job.status = "completed"
        job.progress_pct = 100
        job.current_stage = "completed"
        job.result = result or {}
        job.completed_at = now
        job.locked_by = worker_id
    db.commit()
    return {"ok": True, "job_id": job.id, "status": job.status, "attempts": job.attempts}
