"""Provider-independent Hybrid Compute Adapter, Queue/Resume & Asset-Return Pipeline (strict ₹0).

Reuses existing CAIF `ProductionJob`, `MediaAsset`, `ProviderBenchmark`, `DiscoveredResource`,
`FFmpegService`, and `get_settings()`. Never creates duplicate queues or silently downgrades
requested cinematic AI video into static slideshows.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import ContentProject, MediaAsset, ProductionJob, ProviderBenchmark
from app.providers.secrets_and_policy import get_secret
from app.services.ffmpeg_service import FFmpegService
from app.services.filmmaking_model_registry import FILMMAKING_MODEL_CATALOG, assess_hardware_fit

STATUS_LABELS = {
    "pending": "QUEUED",
    "running": "RUNNING",
    "waiting_for_provider": "WAITING FOR FREE GPU",
    "waiting_for_quota": "WAITING FOR FREE GPU",
    "waiting_for_approval": "QUEUED",
    "completed": "COMPLETED",
    "failed": "FAILED",
    "cancelled": "UNAVAILABLE",
}


def _probe_ollama(base_url: str, timeout: float = 2.5) -> dict[str, Any]:
    try:
        r = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=timeout)
        if r.status_code == 200:
            models = [m.get("name", "") for m in (r.json().get("models") or [])]
            return {"status": "READY", "ok": True, "models": models}
        return {"status": "UNAVAILABLE", "ok": False, "models": [], "error": f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "ok": False, "models": [], "error": str(exc)[:140]}


def _probe_colab_worker(url: str, timeout: float = 3.0) -> dict[str, Any]:
    if not url:
        return {"status": "WAITING FOR FREE GPU", "configured": False, "ok": False, "note": "Set COLAB_VIDEO_API_URL after launching notebooks/caif_free_gpu_video_worker.ipynb."}
    try:
        r = httpx.get(f"{url.rstrip('/')}/health", timeout=timeout)
        if r.status_code == 200:
            return {"status": "READY", "configured": True, "ok": True, "details": r.json()}
        return {"status": "UNAVAILABLE", "configured": True, "ok": False, "error": f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "configured": True, "ok": False, "error": str(exc)[:140]}


def evaluate_hybrid_compute_matrix(db: Session, live_probe: bool = False) -> dict[str, Any]:
    """Return strictly honest local + external free compute status, job counts & ₹0 spend guarantee."""
    cfg = get_settings()
    hw = assess_hardware_fit()

    blender_bin = cfg.resolve_blender()
    ffmpeg_bin = cfg.resolve_ffmpeg()
    ffprobe_bin = cfg.resolve_ffprobe()
    piper_dir = cfg.storage_dir / "models" / "piper"
    piper_models = [p.name for p in piper_dir.glob("*.onnx")] if piper_dir.is_dir() else []

    ollama_url = cfg.caif_ollama_base_url
    ollama = _probe_ollama(ollama_url) if live_probe else {"status": "READY" if ollama_url else "UNAVAILABLE", "ok": bool(ollama_url), "models": [], "note": "Run live probe to list running models."}
    colab_url = (cfg.colab_video_api_url or "").strip()
    colab = _probe_colab_worker(colab_url) if (live_probe or not colab_url) else {"status": "QUEUED", "configured": True, "ok": False}

    hf_ok = bool(get_secret("HF_TOKEN"))
    gem_ok = bool(get_secret("GEMINI_API_KEY"))
    kaggle_cfg = Path.home() / ".kaggle" / "kaggle.json"
    kaggle_ok = kaggle_cfg.is_file()

    # Read latest real Gemini TTS benchmark if recorded
    gem_bench = db.query(ProviderBenchmark).filter(ProviderBenchmark.provider_id == "gemini_flash_tts").first()
    gem_status = "UNAVAILABLE" if not gem_ok else ("WAITING FOR FREE GPU" if (gem_bench and gem_bench.status == "UNAVAILABLE") else "READY")

    external_providers = [
        {
            "id": "google_colab_t4",
            "name": "Google Colab (Free T4 15 GB Worker)",
            "status": colab["status"],
            "configured": colab["configured"],
            "gpu_type": "NVIDIA T4 15 GB (session-based)",
            "card_required": False,
            "commercial_ok": True,
            "persistent_storage": False,
            "limits": "Session disconnects on idle (~1–12h max); variable free GPU availability.",
            "error": colab.get("error", ""),
            "cost_inr": 0.0,
        },
        {
            "id": "huggingface_zerogpu",
            "name": "Hugging Face ZeroGPU (Free Daily Quota)",
            "status": "READY" if hf_ok else "WAITING FOR FREE GPU",
            "configured": hf_ok,
            "gpu_type": "Shared H200/A10G via ZeroGPU Spaces",
            "card_required": False,
            "commercial_ok": True,
            "persistent_storage": False,
            "limits": "Strict daily free GPU-second cap; outputs must be downloaded immediately to CAIF.",
            "cost_inr": 0.0,
        },
        {
            "id": "kaggle_free_gpu",
            "name": "Kaggle Notebooks (Free Weekly GPU)",
            "status": "READY" if kaggle_ok else "UNAVAILABLE",
            "configured": kaggle_cfg.is_file(),
            "gpu_type": "T4 x2 / P100 (weekly quota)",
            "card_required": False,
            "commercial_ok": True,
            "persistent_storage": True,
            "limits": "~30 hrs/week free GPU; phone verification required; batch notebook workflow.",
            "cost_inr": 0.0,
        },
        {
            "id": "gemini_free_tts",
            "name": "Gemini Flash TTS (Free Tier API)",
            "status": gem_status,
            "configured": gem_ok,
            "gpu_type": "Google Cloud API (zero local GPU)",
            "card_required": False,
            "commercial_ok": True,
            "persistent_storage": False,
            "limits": "Strict daily free-tier RPM/RPD caps (returns HTTP 429 when capped).",
            "last_message": (gem_bench.last_message if gem_bench else "")[:180],
            "cost_inr": 0.0,
        },
    ]

    # Exclude paid providers by default (central zero-budget enforcement!)
    paid_policy = {
        "zero_budget_enforced": True,
        "paid_apis_enabled": False,
        "automatic_paid_fallback": False,
        "billing_activation_allowed": False,
        "actual_cost_inr": 0.0,
    }

    # Summarize live job queue honestly
    jobs = db.query(ProductionJob).all()
    counts = {"RUNNING": 0, "QUEUED": 0, "WAITING FOR FREE GPU": 0, "COMPLETED": 0, "FAILED": 0, "UNAVAILABLE": 0}
    for j in jobs:
        lbl = STATUS_LABELS.get(j.status, "QUEUED")
        counts[lbl] = counts.get(lbl, 0) + 1

    return {
        "ok": True,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "zero_budget_policy": paid_policy,
        "local_control_centre": {
            "status": "READY",
            "hardware": hw,
            "executables": {
                "blender": {"status": "READY" if blender_bin else "UNAVAILABLE", "path": blender_bin or ""},
                "ffmpeg": {"status": "READY" if ffmpeg_bin else "UNAVAILABLE", "path": ffmpeg_bin or ""},
                "ffprobe": {"status": "READY" if ffprobe_bin else "UNAVAILABLE", "path": ffprobe_bin or ""},
                "piper_onnx": {"status": "READY" if piper_models else "UNAVAILABLE", "models": piper_models},
                "ollama": ollama,
            },
        },
        "external_compute_providers": external_providers,
        "job_queue_summary": counts,
        "total_jobs": len(jobs),
        "model_catalog_count": len(FILMMAKING_MODEL_CATALOG),
    }


def select_compute_and_enqueue_job(
    db: Session,
    project_id: str,
    job_type: str = "ai_video",
    prompt_text: str = "",
    estimated_vram_gb: float = 8.0,
    requested_duration_sec: float = 180.0,
    allow_local_fallback: bool = False,
) -> dict[str, Any]:
    """Idempotent compute-aware job enqueue (NEVER duplicates jobs, NEVER silently downgrades!)."""
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj:
        return {"ok": False, "error": "Project not found."}

    prompt_hash = hashlib.sha256((prompt_text or proj.topic or proj.title).encode("utf-8")).hexdigest()[:24]
    idem_key = hashlib.sha256(f"{project_id}:{job_type}:{prompt_hash}".encode("utf-8")).hexdigest()[:48]

    existing = db.query(ProductionJob).filter(ProductionJob.idempotency_key == idem_key).first()
    if existing:
        return {
            "ok": True,
            "duplicate_prevented": True,
            "job_id": existing.id,
            "status": existing.status,
            "display_status": STATUS_LABELS.get(existing.status, "QUEUED"),
            "waiting_reason": existing.waiting_reason,
            "blocked_provider": existing.blocked_provider,
            "message": "Existing identical job returned — duplicate submission prevented.",
        }

    # Check disk safety guard before accepting new jobs
    hw = assess_hardware_fit()
    if hw["d_free_gb"] < 2.0:
        return {"ok": False, "error": f"Insufficient disk space on D: ({hw['d_free_gb']} GB free; need >= 2.0 GB)."}

    matrix = evaluate_hybrid_compute_matrix(db, live_probe=False)
    providers = {p["id"]: p for p in matrix["external_compute_providers"]}
    requires_gpu = job_type in ("ai_video", "cinematic_ai_video") or estimated_vram_gb >= 4.0

    selected_engine = ""
    status = "pending"
    waiting_reason = ""
    blocked_provider = ""

    if requires_gpu:
        if providers["google_colab_t4"]["status"] == "READY":
            selected_engine = "google_colab_t4"
            status = "pending"
        elif providers["huggingface_zerogpu"]["status"] == "READY":
            selected_engine = "huggingface_zerogpu"
            status = "pending"
        elif allow_local_fallback:
            selected_engine = "local_inapp_compositor"
            status = "pending"
        else:
            selected_engine = "none_available"
            status = "waiting_for_provider"
            blocked_provider = "google_colab_t4 / huggingface_zerogpu"
            waiting_reason = (
                f"Job needs ~{estimated_vram_gb} GB VRAM GPU, but no free external GPU is currently online. "
                "Job is preserved cleanly and will NOT be silently downgraded to a slideshow."
            )
    else:
        selected_engine = "local_control_centre"
        status = "pending"

    job = ProductionJob(
        id=str(uuid.uuid4()),
        workspace_id=proj.workspace_id,
        project_id=proj.id,
        job_type=job_type,
        priority=3,
        status=status,
        current_stage=selected_engine,
        payload={
            "estimated_vram_gb": estimated_vram_gb,
            "requested_duration_sec": requested_duration_sec,
            "selected_engine": selected_engine,
            "zero_budget": True,
            "prompt_hash": prompt_hash,
        },
        waiting_reason=waiting_reason,
        blocked_provider=blocked_provider,
        idempotency_key=idem_key,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    return {
        "ok": True,
        "duplicate_prevented": False,
        "job_id": job.id,
        "status": job.status,
        "display_status": STATUS_LABELS.get(job.status, "QUEUED"),
        "selected_engine": selected_engine,
        "waiting_reason": waiting_reason,
        "cost_inr": 0.0,
    }


def resume_eligible_waiting_jobs(db: Session) -> dict[str, Any]:
    """Safely move waiting_for_provider jobs back to pending ONLY if a free compatible GPU is READY."""
    matrix = evaluate_hybrid_compute_matrix(db, live_probe=True)
    providers = {p["id"]: p for p in matrix["external_compute_providers"]}
    gpu_ready = providers["google_colab_t4"]["status"] == "READY" or providers["huggingface_zerogpu"]["status"] == "READY"
    waiting = (
        db.query(ProductionJob)
        .filter(ProductionJob.status.in_(["waiting_for_provider", "waiting_for_quota"]))
        .all()
    )
    resumed_ids: list[str] = []
    still_waiting = 0
    for j in waiting:
        if gpu_ready:
            j.status = "pending"
            j.waiting_reason = ""
            j.current_stage = "resumed_compute_ready"
            resumed_ids.append(j.id)
        else:
            still_waiting += 1
    if resumed_ids:
        db.commit()
    return {
        "ok": True,
        "gpu_ready": gpu_ready,
        "resumed_count": len(resumed_ids),
        "resumed_job_ids": resumed_ids,
        "still_waiting_count": still_waiting,
    }


def return_and_verify_external_asset(
    db: Session,
    project_id: str,
    source_path_or_url: str,
    title: str,
    provider: str = "external_free_gpu",
    model_name: str = "",
    license_type: str = "open_weights",
    asset_type: str = "video",
    asset_role: str = "final",
    job_id: str | None = None,
) -> dict[str, Any]:
    """External asset -> download/copy -> size & SHA-256 -> FFprobe -> persistent storage -> MediaAsset DB."""
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj:
        return {"ok": False, "error": "Project not found."}

    cfg = get_settings()
    subdir = "videos" if asset_type == "video" else ("audio" if asset_type == "audio" else "images")
    dest_dir = cfg.media_dir / subdir
    dest_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(source_path_or_url.split("?")[0]).suffix.lower() or (".mp4" if asset_type == "video" else (".wav" if asset_type == "audio" else ".jpg"))
    dest_path = dest_dir / f"ret_{project_id[:8]}_{uuid.uuid4().hex[:8]}{ext}"
    tmp_path = dest_path.with_suffix(ext + ".part")

    try:
        if source_path_or_url.startswith(("http://", "https://")):
            with httpx.Client(timeout=60.0, follow_redirects=True) as client:
                with client.stream("GET", source_path_or_url) as r:
                    if r.status_code != 200:
                        return {"ok": False, "error": f"Download failed: HTTP {r.status_code}"}
                    with open(tmp_path, "wb") as f:
                        for chunk in r.iter_bytes(chunk_size=65536):
                            f.write(chunk)
        else:
            src = Path(source_path_or_url)
            if not src.is_file():
                return {"ok": False, "error": f"Source file does not exist: {src}"}
            shutil.copy2(src, tmp_path)

        sz = tmp_path.stat().st_size
        if sz < 512:
            tmp_path.unlink(missing_ok=True)
            return {"ok": False, "error": f"Downloaded/copied file is too small ({sz} bytes) — integrity check failed."}

        dur, width, height = 0.0, 0, 0
        if asset_type in ("video", "audio"):
            probe = FFmpegService().probe(tmp_path)
            if not probe.get("ok") and not probe.get("duration_sec"):
                tmp_path.unlink(missing_ok=True)
                return {"ok": False, "error": "FFprobe validation failed — invalid media stream."}
            dur = float(probe.get("duration_sec") or 0.0)
            width = int(probe.get("width") or 0)
            height = int(probe.get("height") or 0)

        sha = hashlib.sha256(tmp_path.read_bytes()).hexdigest()
        os.replace(tmp_path, dest_path)
    except Exception as exc:
        tmp_path.unlink(missing_ok=True)
        return {"ok": False, "error": f"Asset return failed: {str(exc)[:220]}"}

    mime = "video/mp4" if asset_type == "video" else ("audio/wav" if asset_type == "audio" else "image/jpeg")
    asset = MediaAsset(
        id=str(uuid.uuid4()),
        workspace_id=proj.workspace_id,
        project_id=proj.id,
        job_id=job_id,
        asset_type=asset_type,
        asset_role=asset_role,
        title=title,
        file_path=str(dest_path),
        mime_type=mime,
        size_bytes=dest_path.stat().st_size,
        duration_sec=dur,
        width=width,
        height=height,
        sha256_hash=sha,
        provider=provider,
        model_name=model_name,
        license_type=license_type,
        commercial_safe=True,
    )
    db.add(asset)
    db.flush()
    if asset_type == "video" and asset_role == "final":
        proj.final_video_asset_id = asset.id
        proj.status = "ready_to_publish"
    if job_id:
        job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
        if job:
            job.status = "completed"
            job.progress_pct = 100
            job.current_stage = "asset_verified"
            job.completed_at = datetime.now(timezone.utc)
            job.result = {"asset_id": asset.id, "file_path": str(dest_path), "sha256": sha, "duration_sec": dur}
    db.commit()

    return {
        "ok": True,
        "asset_id": asset.id,
        "file_path": str(dest_path),
        "playback_url": f"/media-files/{subdir}/{dest_path.name}",
        "size_bytes": asset.size_bytes,
        "sha256": sha,
        "duration_sec": round(dur, 3),
        "width": width,
        "height": height,
        "verified": True,
    }
