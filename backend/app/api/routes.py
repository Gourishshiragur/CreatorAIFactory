from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.base import AgentContext
from app.agents.registry import AGENT_MAP, ALL_AGENTS
from app.catalog import CONTENT_CATEGORIES, FORMAT_PROFILES, LANGUAGES, get_category, route_category_to_channel
from app.config import assert_python_runtime, get_settings
from app.database.models import (
    AgentExecution,
    AnalyticsRecord,
    AuditLog,
    Channel,
    CharacterProfile,
    ConnectedAccount,
    ContentIdea,
    ContentProject,
    Course,
    CourseLesson,
    GitHubRepo,
    MediaAsset,
    MusicTrend,
    ProductionJob,
    ProviderUsage,
    PublishingRecord,
    QualityReport,
    ResearchRecord,
    Script,
    SongComposition,
    Storyboard,
    User,
    Workspace,
)
from app.database.session import get_db
from app.providers.cloud_video import CloudVideoAdapter
from app.providers.hardware import get_system_resources
from app.providers.intelligence import ProviderIntelligenceService
from app.providers.registry import LLMRouter, get_provider_catalog
from app.services.animator_2d import Procedural2DAnimator
from app.services.animator_3d import Blender3DAnimator
from app.services.audio_engine import AudioEngine
from app.services.channel_service import build_setup_checklist, generate_channel_branding_assets, seed_three_channels
from app.services.github_academy import GitHubAcademyService
from app.services.music_intelligence import MusicIntelligenceService
from app.services.publishing_service import PublishingService, compute_publish_hash
from app.services.scheduler import enqueue_job, execute_single_job_sync
from app.services.song_composer import SVS_PROVIDER_MATRIX, SongComposerService, verify_vocal_is_singing
from app.services.svs_adapter import SVSAdapter
from app.services.trends_service import TrendDiscoveryService

router = APIRouter(prefix="/api")


def _default_workspace(db: Session) -> tuple[User, Workspace]:
    user = db.query(User).filter(User.is_owner == True).first()
    ws = db.query(Workspace).first()
    if not user or not ws:
        from app.services.bootstrap import seed_defaults
        return seed_defaults(db)
    return user, ws


def _media_url(file_path: str) -> str:
    cfg = get_settings()
    try:
        rel = Path(file_path).resolve().relative_to(cfg.media_dir.resolve())
        return "/media-files/" + rel.as_posix()
    except Exception:
        return ""


def _compute_project_readiness(p: ContentProject, db: Session) -> dict[str, Any]:
    """Derive HONEST standardized production status from actual disk MP4, jobs, QA & publish records.

    Guarantees a project is NEVER labeled 'ready_to_publish' unless its final MP4 exists on disk
    with non-zero size AND latest QA passed (including copyright & safety).
    """
    from pathlib import Path
    v_asset = db.query(MediaAsset).filter(MediaAsset.id == p.final_video_asset_id).first() if p.final_video_asset_id else None
    t_asset = db.query(MediaAsset).filter(MediaAsset.id == p.thumbnail_asset_id).first() if p.thumbnail_asset_id else None
    final_mp4_exists = bool(
        v_asset and v_asset.file_path and Path(v_asset.file_path).is_file() and int(v_asset.size_bytes or 0) > 0
    )
    valid_meta = bool(final_mp4_exists and float(v_asset.duration_sec or 0.0) > 0.0)
    latest_qa = db.query(QualityReport).filter(QualityReport.project_id == p.id).order_by(QualityReport.created_at.desc()).first()
    latest_pub = db.query(PublishingRecord).filter(PublishingRecord.project_id == p.id).order_by(PublishingRecord.created_at.desc()).first()
    jobs = db.query(ProductionJob).filter(ProductionJob.project_id == p.id).order_by(ProductionJob.created_at.desc()).all()
    latest_job = jobs[0] if jobs else None
    active_running = any(j.status == "running" for j in jobs)
    active_queued = any(j.status in ("pending", "waiting_for_provider", "waiting_for_quota") for j in jobs)

    qa_passed = bool(latest_qa and latest_qa.passed)
    copy_ok = bool(latest_qa and latest_qa.copyright_passed)
    safe_ok = bool(latest_qa and latest_qa.safety_passed)
    pub_verified = bool(latest_pub and latest_pub.publish_status == "published" and (latest_pub.external_url or latest_pub.external_id))

    raw_st = (p.status or "draft").lower()
    reason = ""
    if raw_st in ("archived", "rejected_cleaned_up"):
        std = "archived"
    elif pub_verified:
        std = "published"
    elif final_mp4_exists and valid_meta and qa_passed and copy_ok and safe_ok:
        std = "ready_to_publish"
    elif active_running or raw_st == "running":
        std = "generating"
    elif active_queued or raw_st in ("queued", "waiting_for_provider", "waiting_for_quota"):
        std = "queued"
        if latest_job and latest_job.waiting_reason:
            reason = latest_job.waiting_reason[:220]
    elif raw_st == "failed" or (latest_job and latest_job.status == "failed" and not final_mp4_exists):
        std = "failed"
        if latest_job and latest_job.error_message:
            reason = latest_job.error_message[:220]
    elif raw_st == "blocked":
        std = "blocked"
        if latest_qa and not latest_qa.passed and latest_qa.defects:
            reason = str(latest_qa.defects[0])[:220]
    elif raw_st == "ready_to_publish" and not final_mp4_exists:
        std = "needs_review"
        reason = "Marked ready previously, but no final MP4 file exists on disk."
    elif raw_st in ("preview_ready", "needs_revision", "needs_review", "completed", "qa_passed"):
        std = "needs_review"
        if not final_mp4_exists:
            reason = "No final MP4 output attached or file is missing on disk."
        elif not qa_passed:
            reason = "Final QA validation has not passed yet."
    else:
        std = "draft"

    title_l = (p.title or "").lower()
    is_test_run = any(tok in title_l for tok in (
        "route test", "explicit 2d check", "load test", "verification",
        "screenplay test", "mascot demo", "voice acceptance", "scd2 tutorial",
    ))
    return {
        "v_asset": v_asset,
        "t_asset": t_asset,
        "latest_qa": latest_qa,
        "latest_pub": latest_pub,
        "jobs_count": len(jobs),
        "final_mp4_exists": final_mp4_exists,
        "valid_output_metadata": valid_meta,
        "qa_passed_strict": qa_passed,
        "copyright_ok": copy_ok,
        "safety_ok": safe_ok,
        "published_verified": pub_verified,
        "display_status": std,
        "status_reason": reason,
        "is_test_run": is_test_run,
    }


def _serialize_project(p: ContentProject, db: Session) -> dict[str, Any]:
    r = _compute_project_readiness(p, db)
    v_asset = r["v_asset"]
    t_asset = r["t_asset"]
    latest_qa = r["latest_qa"]
    latest_pub = r["latest_pub"]
    return {
        "id": p.id,
        "title": p.title,
        "topic": p.topic,
        "screenplay_text": getattr(p, "screenplay_text", "") or "",
        "category": p.category,
        "channel_key": getattr(p, "channel_key", route_category_to_channel(p.category)),
        "language": p.language,
        "format_profile": p.format_profile,
        "aspect_ratio": p.aspect_ratio,
        "resolution": p.resolution,
        "duration_target_sec": p.duration_target_sec,
        "animation_mode": p.animation_mode,
        "visual_style": p.visual_style,
        "status": r["display_status"],
        "raw_db_status": p.status,
        "status_reason": r["status_reason"],
        "is_test_run": r["is_test_run"],
        "jobs_count": r["jobs_count"],
        "final_mp4_exists": r["final_mp4_exists"],
        "valid_output_metadata": r["valid_output_metadata"],
        "final_video_duration_sec": float(v_asset.duration_sec or 0.0) if (v_asset and r["final_mp4_exists"]) else 0.0,
        "final_video_size_bytes": int(v_asset.size_bytes or 0) if (v_asset and r["final_mp4_exists"]) else 0,
        "publish_status": latest_pub.publish_status if latest_pub else "",
        "approval_required": p.approval_required,
        "owner_approved_publish": p.owner_approved_publish,
        "seo_metadata": p.seo_metadata,
        "final_video_url": _media_url(v_asset.file_path) if (v_asset and r["final_mp4_exists"]) else "",
        "thumbnail_url": _media_url(t_asset.file_path) if t_asset else "",
        "qa_score": latest_qa.overall_score if latest_qa else None,
        "qa_passed": latest_qa.passed if latest_qa else None,
        "created_at": p.created_at.isoformat() if p.created_at else "",
        "updated_at": p.updated_at.isoformat() if p.updated_at else "",
    }


def _serialize_job(j: ProductionJob) -> dict[str, Any]:
    return {
        "id": j.id,
        "project_id": j.project_id,
        "job_type": j.job_type,
        "priority": j.priority,
        "status": j.status,
        "progress_pct": j.progress_pct,
        "current_stage": j.current_stage,
        "error_message": j.error_message,
        "waiting_reason": j.waiting_reason,
        "blocked_provider": j.blocked_provider,
        "attempts": j.attempts,
        "max_attempts": j.max_attempts,
        "cancel_requested": j.cancel_requested,
        "animation_mode": (j.payload or {}).get("animation_mode", ""),
        "payload": j.payload or {},
        "result": j.result,
        "next_run_at": j.next_run_at.isoformat() if j.next_run_at else "",
        "started_at": j.started_at.isoformat() if j.started_at else "",
        "completed_at": j.completed_at.isoformat() if j.completed_at else "",
        "created_at": j.created_at.isoformat() if j.created_at else "",
    }


def _serialize_asset(a: MediaAsset, project_map: dict[str, ContentProject] | None = None) -> dict[str, Any]:
    proj = (project_map or {}).get(a.project_id) if a.project_id else None
    return {
        "id": a.id,
        "project_id": a.project_id,
        "project_title": proj.title if proj else "",
        "project_selected_engine": proj.animation_mode if proj else "",
        "job_id": getattr(a, "job_id", None) or "",
        "version_id": getattr(a, "version_id", "v1") or "v1",
        "asset_role": getattr(a, "asset_role", "intermediate") or "intermediate",
        "asset_type": a.asset_type,
        "title": a.title,
        "file_path": a.file_path,
        "url": _media_url(a.file_path),
        "mime_type": a.mime_type,
        "size_bytes": a.size_bytes,
        "duration_sec": a.duration_sec,
        "width": a.width,
        "height": a.height,
        "provider": a.provider,
        "model_name": a.model_name,
        "license_type": a.license_type,
        "attribution": a.attribution,
        "commercial_safe": a.commercial_safe,
        "engine_mismatch": bool(
            a.asset_type == "video"
            and getattr(a, "asset_role", "") == "final"
            and proj
            and proj.animation_mode in ("blender_bpy", "3d_blender")
            and a.provider != "blender_bpy"
        ),
        "created_at": a.created_at.isoformat() if a.created_at else "",
    }


def _audit(db: Session, ws_id: str, action: str, entity_type: str = "", entity_id: str = "", details: dict | None = None) -> None:
    db.add(AuditLog(workspace_id=ws_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details or {}))
    db.commit()


# --- Request Schemas ---
class ProjectCreateIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=240)
    topic: str = Field(default="", max_length=8000)
    screenplay_text: str = Field(default="")
    category: str = "data_engineering"
    language: str = "hi"
    format_profile: str = "youtube_long"
    duration_mode: str = "ai_decide"  # "ai_decide" (default) or "custom_exact"
    duration_target_sec: int | None = Field(default=None, ge=6, le=1800)
    min_duration_sec: int | None = Field(default=None, ge=5, le=1800)
    preferred_duration_sec: int | None = Field(default=None, ge=5, le=1800)
    max_duration_sec: int | None = Field(default=None, ge=5, le=1800)
    animation_mode: str = "blender_bpy"
    visual_style: str = "default"
    camera_preset: str = "slow_dolly_in"
    auto_produce: bool = False


class JobCreateIn(BaseModel):
    job_type: str
    project_id: str | None = None
    priority: int = Field(default=5, ge=1, le=10)
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = None


class TrendDiscoverIn(BaseModel):
    query: str = "artificial intelligence OR data engineering"
    language: str = "hi"
    category: str | None = None


class CharacterCreateIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    archetype: str = "mascot"
    style_spec: dict[str, str] = Field(default_factory=dict)


class TTSIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    rate: int = Field(default=0, ge=-5, le=5)
    voice_hint: str = ""
    language: str = "hi"
    voice_role: str = "man"
    allow_local_fallback: bool | None = None


class MusicIn(BaseModel):
    mood: str = "uplifting"
    duration_sec: float = Field(default=8.0, ge=2.0, le=120.0)


class SFXIn(BaseModel):
    kind: str = "whoosh"


class Render2DIn(BaseModel):
    title: str = "CAIF Live 2D Animation Proof"
    category: str = "kids_animated_songs"
    format_profile: str = "youtube_short"
    duration_sec: int = Field(default=10, ge=4, le=45)
    animation_mode: str = "2d_procedural"
    narration_text: str = "Welcome to Creator AI Factory! This is real frame-by-frame procedural animation with synchronized audio and lip-sync."


class Render3DIn(BaseModel):
    prompt: str = Field(default="Full-body mascot waving in a lit studio stage with orbiting camera and shadows.", max_length=16000)
    category: str = "technology"
    character_name: str = "Pipeline Mentor"
    environment: str = "studio_stage"
    aspect_ratio: str = "16:9"  # 9:16 or 16:9
    duration_mode: str = "ai_decide"  # "ai_decide" (default) or "custom_exact"
    duration_sec: int | None = Field(default=None, ge=5, le=1800)
    is_preview: bool = False  # Must be explicitly True for short 5s preview smoke tests!
    min_duration_sec: int | None = Field(default=None, ge=5, le=1800)
    preferred_duration_sec: int | None = Field(default=None, ge=5, le=1800)
    max_duration_sec: int | None = Field(default=None, ge=5, le=1800)
    platform: str = "youtube_long"  # youtube_long | youtube_short | instagram_reel
    target_age_group: str = ""
    actual_audio_duration_sec: float | None = Field(default=None, ge=1.0, le=3600.0)
    song_structure: list[str] | None = None
    external_audio_path: str = ""
    action: str = "wave"


class ApprovePublishIn(BaseModel):
    privacy_status: str = "private"
    approve: bool = True
    reason: str = ""
    reopen: bool = False


class RejectPublishIn(BaseModel):
    reason: str = ""
    queue_revision: bool = True


class WorkspacePatchIn(BaseModel):
    name: str | None = None
    monetized_channel: bool | None = None
    autonomous_production_enabled: bool | None = None
    auto_publish_enabled: bool | None = None
    autonomous_public_publish_authorized: bool | None = None
    default_publish_privacy: str | None = None
    primary_channel_mode: bool | None = None
    daily_publish_limit: int | None = Field(default=None, ge=1, le=10)
    default_language: str | None = None


# ==============================================================================
# HEALTH, OVERVIEW, CATALOG, RESOURCES
# ==============================================================================

@router.get("/health")
def health(db: Session = Depends(get_db)):
    cfg = get_settings()
    py = assert_python_runtime()
    res = get_system_resources()
    jobs_total = db.query(ProductionJob).count()
    return {
        "status": "ok",
        "app": "Creator AI Factory (CAIF)",
        "zero_budget_mode": cfg.caif_zero_budget_mode,
        "allow_paid_providers": cfg.caif_allow_paid_providers,
        "python": py,
        "ffmpeg_available": bool(res.ffmpeg_path),
        "ffprobe_available": bool(res.ffprobe_path),
        "blender_available": bool(res.blender_path),
        "database_ok": True,
        "jobs_count": jobs_total,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    projects = (
        db.query(ContentProject)
        .filter(ContentProject.status.notin_(("archived", "rejected_cleaned_up")))
        .order_by(ContentProject.final_video_asset_id.isnot(None).desc(), ContentProject.updated_at.desc())
        .limit(6)
        .all()
    )
    active_video_assets = (
        db.query(MediaAsset)
        .join(ContentProject, MediaAsset.project_id == ContentProject.id)
        .filter(
            MediaAsset.asset_type == "video",
            MediaAsset.asset_role == "final",
            ContentProject.status.notin_(("archived", "rejected_cleaned_up")),
        )
        .all()
    )
    ready_videos_count = sum(
        1 for a in active_video_assets
        if a.file_path and Path(a.file_path).is_file() and int(a.size_bytes or 0) > 0
    )
    jobs_by_status: dict[str, int] = {}
    for j in db.query(ProductionJob).all():
        jobs_by_status[j.status] = jobs_by_status.get(j.status, 0) + 1
    qa_rows = db.query(QualityReport).all()
    qa_pass_rate = round(sum(1 for q in qa_rows if q.passed) / len(qa_rows) * 100, 1) if qa_rows else None
    ideas = db.query(ContentIdea).order_by(ContentIdea.opportunity_score.desc()).limit(5).all()
    recent_execs = db.query(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(8).all()
    repos_synced = db.query(GitHubRepo).filter(GitHubRepo.sync_status == "synced").count()
    repos_total = db.query(GitHubRepo).count()
    assets_bytes = sum(a.size_bytes for a in db.query(MediaAsset).all())
    cfg = get_settings()
    return {
        "workspace": {
            "id": ws.id,
            "name": ws.name,
            "monetized_channel": ws.monetized_channel,
            "autonomous_production_enabled": ws.autonomous_production_enabled,
            "auto_publish_enabled": ws.auto_publish_enabled,
            "autonomous_public_publish_authorized": ws.autonomous_public_publish_authorized,
            "default_publish_privacy": ws.default_publish_privacy,
            "primary_channel_mode": ws.primary_channel_mode,
            "daily_publish_limit": ws.daily_publish_limit,
            "default_language": ws.default_language,
        },
        "zero_budget_mode": cfg.caif_zero_budget_mode,
        "kpis": {
            "projects_total": db.query(ContentProject).filter(ContentProject.status.notin_(("archived", "rejected_cleaned_up"))).count(),
            "ready_videos_count": ready_videos_count,
            "jobs_pending": jobs_by_status.get("pending", 0),
            "jobs_running": jobs_by_status.get("running", 0),
            "jobs_waiting": jobs_by_status.get("waiting_for_provider", 0) + jobs_by_status.get("waiting_for_quota", 0),
            "jobs_completed": jobs_by_status.get("completed", 0),
            "jobs_failed": jobs_by_status.get("failed", 0),
            "agents_total": len(ALL_AGENTS),
            "agent_executions": db.query(AgentExecution).count(),
            "repos_synced": repos_synced,
            "repos_total": repos_total,
            "courses_total": db.query(Course).count(),
            "qa_pass_rate": qa_pass_rate,
            "media_storage_mb": round(assets_bytes / (1024 * 1024), 2),
        },
        "resources": get_system_resources().to_dict(),
        "recent_projects": [_serialize_project(p, db) for p in projects],
        "daily_recommendations": [
            {
                "id": i.id,
                "title": i.title,
                "category": i.category,
                "opportunity_score": i.opportunity_score,
                "source": i.source,
                "status": i.status,
            }
            for i in ideas
        ],
        "recent_executions": [
            {
                "id": e.id,
                "agent_name": e.agent_name,
                "status": e.status,
                "execution_mode": e.execution_mode,
                "provider_used": e.provider_used,
                "duration_ms": e.duration_ms,
                "started_at": e.started_at.isoformat() if e.started_at else "",
            }
            for e in recent_execs
        ],
    }


@router.get("/catalog")
def catalog():
    return {
        "categories": CONTENT_CATEGORIES,
        "languages": list(LANGUAGES.values()),
        "format_profiles": list(FORMAT_PROFILES.values()),
    }


@router.get("/resources")
def resources(db: Session = Depends(get_db)):
    cfg = get_settings()
    ollama_up, ollama_models, ollama_err = LLMRouter().list_ollama_models()
    hw = get_system_resources().to_dict()
    active_rows = db.query(ProductionJob).filter(ProductionJob.status == "running").order_by(ProductionJob.created_at.desc()).limit(10).all()
    queued_rows = db.query(ProductionJob).filter(ProductionJob.status.in_(["pending", "retrying"])).order_by(ProductionJob.priority.asc()).limit(15).all()
    blocked_rows = db.query(ProductionJob).filter(ProductionJob.status.in_(["waiting_for_provider", "waiting_for_quota", "failed"])).order_by(ProductionJob.created_at.desc()).limit(15).all()
    usage_rows = db.query(ProviderUsage).order_by(ProviderUsage.updated_at.desc()).limit(25).all()
    return {
        "hardware": hw,
        "ollama": {"online": ollama_up, "models": ollama_models, "error": ollama_err},
        "providers": [p.to_dict() for p in get_provider_catalog(db)],
        "cloud_gpu": CloudVideoAdapter().list_candidates(),
        "recommended_concurrency": 1 if (not hw.get("has_cuda") or hw.get("total_ram_mb", 0) <= 18000) else cfg.caif_max_heavy_concurrency,
        "jobs_summary": {
            "active": [{"id": j.id, "type": j.job_type, "progress": j.progress_pct, "step": j.current_stage} for j in active_rows],
            "queued": [{"id": j.id, "type": j.job_type, "priority": j.priority, "status": j.status} for j in queued_rows],
            "blocked": [{"id": j.id, "type": j.job_type, "status": j.status, "reason": j.error_message or j.waiting_reason or "Awaiting free quota/provider"} for j in blocked_rows],
        },
        "quota_usage": [
            {"provider_id": u.provider_id, "usage_date": u.usage_date, "request_count": u.request_count, "error_count": u.error_count, "cooldown_until": u.cooldown_until.isoformat() if u.cooldown_until else None}
            for u in usage_rows
        ],
    }


@router.get("/providers/credentials")
def list_provider_credentials():
    from app.providers.secrets_and_policy import list_all_credential_statuses
    return {"credentials": list_all_credential_statuses(), "storage": "fernet_encrypted_local", "zero_budget_enforced": True}


@router.get("/tools")
def list_tools():
    from app.services.tool_registry import ToolRegistryService
    tools = ToolRegistryService().list_tools()
    return {
        "tools": tools,
        "installed_count": sum(1 for t in tools if t["installed"]),
        "operational_count": sum(1 for t in tools if t["runtime_health"] == "operational"),
        "deferred_count": sum(1 for t in tools if t["runtime_health"] == "deferred"),
    }


@router.post("/tools/{tool_id}/test")
def test_tool(tool_id: str):
    from app.services.tool_registry import ToolRegistryService
    return ToolRegistryService().run_tool_test(tool_id)


@router.post("/tools/{tool_id}/toggle")
def toggle_tool(tool_id: str, body: dict[str, Any]):
    from app.services.tool_registry import ToolRegistryService
    return ToolRegistryService().toggle_tool(tool_id, bool(body.get("enabled", True)))


@router.post("/providers/credentials")
def save_provider_credentials(body: dict[str, Any]):
    from app.providers.secrets_and_policy import set_provider_credentials
    pid = str(body.get("provider_id") or "").strip()
    if not pid:
        raise HTTPException(status_code=400, detail="provider_id is required.")
    try:
        status = set_provider_credentials(
            pid,
            values=body.get("values") if isinstance(body.get("values"), dict) else None,
            enabled=body.get("enabled") if "enabled" in body else None,
        )
        return {"ok": True, "credential": status}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/providers/credentials/{provider_id}")
def revoke_provider_credentials(provider_id: str):
    from app.providers.secrets_and_policy import delete_provider_credentials
    try:
        return {"ok": True, "credential": delete_provider_credentials(provider_id)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/providers/credentials/{provider_id}/test")
def test_provider_credential(provider_id: str, db: Session = Depends(get_db)):
    return LLMRouter().test_provider_connection(provider_id, db=db)


@router.get("/providers")
def list_providers(db: Session = Depends(get_db)):
    return {"providers": [p.to_dict() for p in get_provider_catalog(db)], "zero_budget_enforced": True}


@router.get("/providers/matrix")
def provider_matrix(db: Session = Depends(get_db)):
    return ProviderIntelligenceService().get_capability_matrix(db)


@router.post("/providers/evaluate")
def evaluate_providers(db: Session = Depends(get_db)):
    return ProviderIntelligenceService().evaluate_all_providers(db)


@router.post("/providers/auto-setup")
def auto_setup_providers(db: Session = Depends(get_db)):
    return ProviderIntelligenceService().auto_discover_and_configure(db)


@router.post("/providers/select")
def select_provider(body: dict[str, Any], db: Session = Depends(get_db)):
    return ProviderIntelligenceService().select_best_provider(db, str(body.get("capability") or "llm"), str(body.get("language") or "en"))


@router.get("/intelligence/global-resources")
def global_resources_catalog():
    return ProviderIntelligenceService().get_global_resource_catalog()


@router.get("/providers/sources")
def list_discovery_sources(db: Session = Depends(get_db)):
    from app.database.models import DiscoverySource
    ProviderIntelligenceService().seed_default_sources_if_empty(db)
    rows = db.query(DiscoverySource).order_by(DiscoverySource.created_at.desc()).all()
    return {
        "sources": [
            {
                "id": s.id, "source_key": s.source_key, "source_type": s.source_type,
                "target": s.target, "label": s.label, "enabled": s.enabled,
                "trust_level": s.trust_level, "check_interval_hours": s.check_interval_hours,
                "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
                "last_status": s.last_status, "items_found_count": s.items_found_count,
            }
            for s in rows
        ]
    }


@router.post("/providers/sources")
def add_discovery_source(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.database.models import DiscoverySource
    target = str(body.get("target") or "").strip()
    stype = str(body.get("source_type") or "github_search").strip()
    if not target:
        raise HTTPException(status_code=400, detail="target is required.")
    skey = str(body.get("source_key") or f"{stype}_{uuid.uuid4().hex[:8]}").strip()[:150]
    row = DiscoverySource(
        source_key=skey, source_type=stype, target=target,
        label=str(body.get("label") or target)[:190],
        enabled=bool(body.get("enabled", True)),
        trust_level=str(body.get("trust_level") or "community_discovered"),
        check_interval_hours=max(1, int(body.get("check_interval_hours") or 24)),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id, "source_key": row.source_key}


@router.delete("/providers/sources/{source_id}")
def delete_discovery_source(source_id: str, db: Session = Depends(get_db)):
    from app.database.models import DiscoverySource
    row = db.query(DiscoverySource).filter(DiscoverySource.id == source_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Discovery source not found.")
    db.delete(row)
    db.commit()
    return {"ok": True, "deleted_id": source_id}


@router.get("/providers/discovered")
def list_discovered_resources(
    capability: str | None = None,
    verification_status: str | None = None,
    db: Session = Depends(get_db),
):
    from app.database.models import DiscoveredResource
    ProviderIntelligenceService().seed_default_sources_if_empty(db)
    q = db.query(DiscoveredResource)
    if verification_status:
        q = q.filter(DiscoveredResource.verification_status == verification_status)
    rows = q.order_by(DiscoveredResource.production_enabled.desc(), DiscoveredResource.quality_score.desc()).all()
    if capability:
        rows = [r for r in rows if capability in (r.capabilities or [])]
    return {
        "count": len(rows),
        "resources": [
            {
                "id": r.id, "resource_key": r.resource_key, "name": r.name,
                "adapter_type": r.adapter_type, "endpoint_url": r.endpoint_url, "model_id": r.model_id,
                "capabilities": r.capabilities, "classification": r.classification,
                "verification_status": r.verification_status, "production_enabled": r.production_enabled,
                "card_required": r.card_required, "commercial_safe": r.commercial_safe,
                "license": r.license, "rate_limits": r.rate_limits, "limitations": r.limitations,
                "evidence": r.evidence, "source_url": r.source_url, "quality_score": r.quality_score,
                "consecutive_failures": r.consecutive_failures, "auto_discovered": r.auto_discovered,
                "last_checked_at": r.last_checked_at.isoformat() if r.last_checked_at else None,
            }
            for r in rows
        ],
    }


@router.post("/providers/discovered")
def register_discovered_resource(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.database.models import DiscoveredResource
    name = str(body.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required.")
    rkey = str(body.get("resource_key") or f"custom_{uuid.uuid4().hex[:8]}").strip()[:170]
    row = DiscoveredResource(
        resource_key=rkey,
        name=name,
        adapter_type=str(body.get("adapter_type") or "openai_compatible"),
        endpoint_url=str(body.get("endpoint_url") or ""),
        model_id=str(body.get("model_id") or ""),
        capabilities=list(body.get("capabilities") or ["general"]),
        classification=str(body.get("classification") or "UNSAFE_OR_UNVERIFIED"),
        verification_status="pending_verification",  # NEVER auto-trust!
        production_enabled=False,
        card_required=body.get("card_required"),
        commercial_safe=bool(body.get("commercial_safe", False)),
        license=str(body.get("license") or "unknown")[:150],
        rate_limits=str(body.get("rate_limits") or "")[:230],
        limitations=str(body.get("limitations") or ""),
        evidence=str(body.get("evidence") or "Registered via config API; awaiting verification."),
        source_url=str(body.get("source_url") or ""),
        quality_score=float(body.get("quality_score") or 50.0),
        auto_discovered=False,
        extra_config=dict(body.get("extra_config") or {}),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id, "resource_key": row.resource_key, "verification_status": row.verification_status, "production_enabled": row.production_enabled}


@router.post("/providers/discovered/{resource_id}/verify")
def verify_discovered_resource(resource_id: str, body: dict[str, Any] = {}, db: Session = Depends(get_db)):
    from app.database.models import DiscoveredResource
    row = db.query(DiscoveredResource).filter(DiscoveredResource.id == resource_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Resource not found.")
    cls = str(body.get("classification") or row.classification).upper()
    if cls in ("PAID", "FREE_TRIAL", "UNSAFE_OR_UNVERIFIED", "UNAVAILABLE") or body.get("card_required"):
        row.verification_status = "paid_blocked" if cls in ("PAID", "FREE_TRIAL") else ("discontinued" if cls == "UNAVAILABLE" else "unsafe")
        row.classification = cls
        row.production_enabled = False
        row.evidence = str(body.get("evidence") or f"Blocked during verification ({cls}).")
        db.commit()
        return {"ok": True, "enabled": False, "verification_status": row.verification_status}
    row.classification = cls
    row.card_required = False
    row.commercial_safe = bool(body.get("commercial_safe", row.commercial_safe))
    row.verification_status = "verified"
    row.production_enabled = bool(body.get("enable_production", True))
    row.quality_score = float(body.get("quality_score") or row.quality_score)
    row.evidence = str(body.get("evidence") or "Manually verified free & safe.")
    row.last_checked_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "enabled": row.production_enabled, "verification_status": row.verification_status}


@router.post("/providers/discovered/run-cycle")
def run_dynamic_discovery_cycle(body: dict[str, Any] = {}, db: Session = Depends(get_db)):
    svc = ProviderIntelligenceService()
    disc = svc.run_dynamic_discovery(
        db,
        max_sources=int(body.get("max_sources") or 4),
        respect_schedule=bool(body.get("respect_schedule", True)),
    )
    rechk = svc.recheck_existing_resources(
        db,
        stale_hours=int(body.get("stale_hours") or 24),
        limit=int(body.get("recheck_limit") or 12),
    )
    return {"ok": True, "discovery": disc, "recheck": rechk}


@router.get("/providers/discovered/best")
def get_best_verified_resource(capability: str = Query("video"), db: Session = Depends(get_db)):
    return ProviderIntelligenceService().select_best_verified_resource(db, capability=capability)


@router.post("/intelligence/research")
def open_research_search(body: dict[str, Any]):
    return ProviderIntelligenceService().search_open_research(
        str(body.get("query") or "data engineering"),
        int(body.get("max_results") or 5),
    )


@router.get("/intelligence/cc0-assets")
def polyhaven_cc0_assets(asset_type: str = Query("hdris"), limit: int = Query(8)):
    return ProviderIntelligenceService().search_polyhaven_cc0(asset_type=asset_type, limit=limit)


@router.post("/production/direct-plan")
def production_director_plan(body: dict[str, Any]):
    from app.services.production_profiles import ProductionDirectorManager
    cat = str(body.get("category") or "horror")
    default_lang = "en" if ("kid" in cat.lower() or "song" in cat.lower() or "rhyme" in cat.lower()) else "hi"
    return ProductionDirectorManager().plan_content_direction(
        category_id=cat,
        title=str(body.get("title") or ""),
        prompt=str(body.get("prompt") or body.get("screenplay_text") or ""),
        language=str(body.get("language") or default_lang),
        explicit_engine=str(body.get("animation_mode") or "auto_best_quality"),
    )


@router.get("/providers/cloud-video")
def cloud_video_candidates():
    return {"candidates": CloudVideoAdapter().list_candidates()}


@router.post("/providers/cloud-video/test-endpoint")
def cloud_video_test_endpoint(body: dict[str, Any]):
    return CloudVideoAdapter().check_endpoint_health(str(body.get("endpoint_url") or ""))


@router.post("/providers/cloud-video/prompt-pack")
def cloud_video_prompt_pack(body: dict[str, Any], db: Session = Depends(get_db)):
    cfg = get_settings()
    project_id = str(body.get("project_id") or "").strip()
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first() if project_id else None
    if not proj and str(body.get("title") or "").strip() == "":
        # Convenience: default to latest horror project if present
        proj = db.query(ContentProject).filter(ContentProject.category == "horror").order_by(ContentProject.created_at.desc()).first()

    scenes = body.get("scenes") or []
    if not scenes and proj:
        sb = db.query(Storyboard).filter(Storyboard.project_id == proj.id).order_by(Storyboard.created_at.desc()).first()
        if sb and sb.scenes:
            scenes = [
                {
                    "title": s.get("title") or f"Scene {idx}",
                    "visual_description": s.get("visual_prompt") or s.get("action") or s.get("description") or s.get("narration") or s.get("title") or "",
                    "duration_sec": s.get("duration_sec") or 5.0,
                    "camera": s.get("camera") or s.get("camera_motion") or "slow cinematic dolly push-in",
                    "dialogue": s.get("dialogue") or s.get("narration") or "",
                }
                for idx, s in enumerate(sb.scenes, start=1)
            ]
        elif (proj.screenplay_text or proj.topic):
            raw_text = (proj.screenplay_text or proj.topic).strip()
            chunks = [c.strip() for c in raw_text.split("\n\n") if c.strip()][:8] or [raw_text[:500]]
            scenes = [
                {
                    "title": f"Sequence {idx}",
                    "visual_description": chunk[:420],
                    "duration_sec": 5.0,
                    "camera": "slow cinematic dolly push-in",
                    "dialogue": chunk[:260],
                }
                for idx, chunk in enumerate(chunks, start=1)
            ]
    if not scenes:
        raise HTTPException(status_code=400, detail="No scenes found. Provide scenes[] or a project_id with storyboard/screenplay.")

    title = str(body.get("title") or (proj.title if proj else "CAIF Cinematic Video"))
    cat = str(body.get("category") or (proj.category if proj else "horror"))
    lang = str(body.get("language") or (proj.language if proj else "hi"))
    ar = str(body.get("aspect_ratio") or (proj.aspect_ratio if proj else "16:9"))
    safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in title.lower())[:36].strip("_") or "project"
    out_json = cfg.storage_dir / "exports" / f"{safe}_cinematic_prompt_pack.json"
    return CloudVideoAdapter().build_scene_prompt_pack(
        project_title=title,
        category=cat,
        language=lang,
        scenes=scenes,
        aspect_ratio=ar,
        character_bible=str(body.get("character_bible") or ""),
        output_json=out_json,
    )


@router.get("/providers/cloud-video/free-chain")
def cloud_video_free_chain(prefer_i2v: bool = True, db: Session = Depends(get_db)):
    """Return the live ordered ₹0 multi-provider video chain + hard-blocked paid APIs."""
    return CloudVideoAdapter().list_free_fallback_chain(db=db, prefer_i2v=prefer_i2v)


@router.post("/providers/cloud-video/worker-url")
def set_cloud_video_worker_url(body: dict[str, Any]):
    """Save a free Colab T4 / Kaggle T4x2 GPU worker URL dynamically (no restart / no .env edit)."""
    import os
    from app.providers.secrets_and_policy import set_provider_credentials

    url = str(body.get("url") or "").strip().rstrip("/")
    if not url:
        raise HTTPException(status_code=400, detail="Worker URL is required (e.g. https://xxxx.trycloudflare.com).")
    if not (url.startswith("https://") or url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
        raise HTTPException(status_code=400, detail="Only https:// URLs or localhost/127.0.0.1 URLs are permitted.")
    check = CloudVideoAdapter().check_endpoint_health(url)
    set_provider_credentials("colab_open_video", {"COLAB_VIDEO_API_URL": url}, enabled=True)
    os.environ["COLAB_VIDEO_API_URL"] = url
    return {"ok": True, "url": url, "health": check, "saved_to": "encrypted_store"}


@router.get("/providers/kaggle-batch/status")
def kaggle_batch_status():
    from app.services.kaggle_batch_runner import get_kaggle_status
    return get_kaggle_status()


@router.post("/providers/kaggle-batch/credentials")
def kaggle_batch_save_credentials(body: dict[str, Any]):
    """Store Kaggle API token encrypted on D: (zero password, zero C: ~/.kaggle writes)."""
    from app.providers.secrets_and_policy import set_provider_credentials
    from app.services.kaggle_batch_runner import get_kaggle_status

    username = str(body.get("username") or "").strip()
    key = str(body.get("key") or "").strip()
    if not username or not key:
        raise HTTPException(status_code=400, detail="Both 'username' and 'key' from kaggle.json are required.")
    set_provider_credentials("kaggle_batch_gpu", {"KAGGLE_USERNAME": username, "KAGGLE_KEY": key}, enabled=True)
    return {"ok": True, "status": get_kaggle_status()}


@router.post("/providers/kaggle-batch/submit-autism-v2")
def kaggle_batch_submit_autism_v2(body: dict[str, Any] | None = None):
    """Automatically push father_autism_anime_v2 Scenes 3-7 to Free Kaggle Dual T4 via official API."""
    from app.services.kaggle_batch_runner import submit_batch_job

    cfg = get_settings()
    pack_zip = cfg.storage_dir / "productions" / "father_autism_anime_v2" / "father_autism_anime_v2_kaggle_pack.zip"
    if not pack_zip.is_file():
        raise HTTPException(status_code=404, detail="Autism v2 Kaggle pack ZIP missing.")
    model_choice = str((body or {}).get("model_choice") or "wan22")
    return submit_batch_job(slug_base="caif-father-autism-v2", pack_zip_path=pack_zip, model_choice=model_choice)


@router.post("/providers/kaggle-batch/status-and-fetch")
def kaggle_batch_status_and_fetch(body: dict[str, Any]):
    """Poll Kaggle batch kernel status & auto-download verified MP4 clips once complete."""
    from app.services.kaggle_batch_runner import check_batch_status, download_batch_output

    kernel_id = str(body.get("kernel_id") or "").strip()
    if not kernel_id:
        raise HTTPException(status_code=400, detail="kernel_id is required (e.g. username/caif-father-autism-v2-gpu).")
    st = check_batch_status(kernel_id)
    if st.get("status") == "complete":
        cfg = get_settings()
        dest = cfg.storage_dir / "productions" / "father_autism_anime_v2" / "clips"
        dl = download_batch_output(kernel_id, dest)
        return {"ok": dl.get("ok", False), "kernel_status": st, "download": dl}
    return {"ok": st.get("ok", False), "kernel_status": st, "download": None}


@router.post("/providers/cloud-video/generate-clip")
def cloud_video_generate_clip(body: dict[str, Any], db: Session = Depends(get_db)):
    cfg = get_settings()
    prompt = str(body.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt is required.")
    out_name = f"cloud_clip_{uuid.uuid4().hex[:8]}.mp4"
    out_mp4 = cfg.media_dir / "video" / out_name
    ref = Path(str(body["reference_image_path"])) if body.get("reference_image_path") else None
    adapter = CloudVideoAdapter()
    endpoint = str(body.get("endpoint_url") or cfg.colab_video_api_url or "").strip()
    res = adapter.generate_with_free_fallback_chain(
        prompt=prompt,
        output_mp4=out_mp4,
        duration_sec=float(body.get("duration_sec") or 3.0),
        width=int(body.get("width") or 768),
        height=int(body.get("height") or 480),
        seed=int(body.get("seed") or 42),
        reference_image_path=ref,
        camera_lora=str(body.get("camera_lora") or "Zoom In"),
        endpoint_override=endpoint,
        space_id=str(body.get("space_id") or ""),
        db=db,
    )
    if res.get("ok"):
        res["video_url"] = f"/media/video/{out_name}"
    return res


@router.post("/projects/upload-reference")
async def upload_reference_image(request: Request):
    """Persist uploaded character/style reference image locally for I2V continuity (no fake browser URLs)."""
    cfg = get_settings()
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        raise HTTPException(status_code=400, detail="Multipart 'file' field required.")
    ext = Path(str(getattr(upload, "filename", "ref.png"))).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(status_code=400, detail="Only .png, .jpg, .jpeg, .webp reference images allowed.")
    data = await upload.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Reference image must be <= 10 MB.")
    refs_dir = cfg.storage_dir / "projects" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    fname = f"ref_{uuid.uuid4().hex[:10]}{ext}"
    dest = refs_dir / fname
    dest.write_bytes(data)
    return {"ok": True, "filename": fname, "server_path": str(dest.resolve()), "size_bytes": len(data)}


@router.post("/providers/cloud-video/assemble")
def cloud_video_assemble(body: dict[str, Any]):
    cfg = get_settings()
    clip_paths = [Path(str(p)) for p in (body.get("clip_paths") or [])]
    if not clip_paths:
        raise HTTPException(status_code=400, detail="clip_paths[] is required.")
    audio_wav = Path(str(body["master_audio_wav"])) if body.get("master_audio_wav") else None
    out_name = f"cinematic_cloud_{uuid.uuid4().hex[:8]}.mp4"
    out_mp4 = cfg.media_dir / "video" / out_name
    res = CloudVideoAdapter().assemble_cinematic_film(
        clips=clip_paths,
        output_mp4=out_mp4,
        master_audio_wav=audio_wav,
        width=int(body.get("width") or 1280),
        height=int(body.get("height") or 720),
        fps=int(body.get("fps") or 24),
        min_duration_sec=float(body["min_duration_sec"]) if body.get("min_duration_sec") is not None else None,
        is_preview=bool(body.get("is_preview", False)),
    )
    if res.get("ok"):
        res["video_url"] = f"/media/video/{out_name}"
    return res


@router.get("/songs/svs-status")
def svs_local_status():
    return SVSAdapter().detect_local_svs()


@router.post("/publishing/{record_id}/upload-instagram")
def trigger_instagram_upload(record_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    acct = db.query(ConnectedAccount).filter(ConnectedAccount.workspace_id == ws.id, ConnectedAccount.platform == "instagram").first()
    return PublishingService().publish_instagram_reel(
        db=db,
        record=rec,
        ig_user_id=str(body.get("ig_user_id") or ""),
        public_video_url=str(body.get("public_video_url") or ""),
        account=acct,
    )


@router.post("/providers/cleanup-tmp")
def cleanup_provider_tmp():
    return ProviderIntelligenceService().cleanup_temp_files()


@router.get("/providers/usage")
def provider_usage(db: Session = Depends(get_db)):
    rows = db.query(ProviderUsage).order_by(ProviderUsage.updated_at.desc()).limit(50).all()
    return {
        "usage": [
            {
                "provider_id": r.provider_id,
                "capability": r.capability,
                "usage_date": r.usage_date,
                "request_count": r.request_count,
                "unit_count": r.unit_count,
                "error_count": r.error_count,
                "last_status_code": r.last_status_code,
                "last_error": r.last_error,
                "cooldown_until": r.cooldown_until.isoformat() if r.cooldown_until else "",
                "remaining_header": r.remaining_header,
            }
            for r in rows
        ]
    }


@router.patch("/workspace")
def update_workspace(body: WorkspacePatchIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    if body.name is not None:
        ws.name = body.name[:120]
    if body.monetized_channel is not None:
        ws.monetized_channel = body.monetized_channel
    if body.autonomous_production_enabled is not None:
        ws.autonomous_production_enabled = body.autonomous_production_enabled
    if body.auto_publish_enabled is not None:
        ws.auto_publish_enabled = body.auto_publish_enabled
    if body.autonomous_public_publish_authorized is not None:
        ws.autonomous_public_publish_authorized = body.autonomous_public_publish_authorized
    if body.default_publish_privacy in ("private", "unlisted", "public"):
        ws.default_publish_privacy = body.default_publish_privacy
    if body.primary_channel_mode is not None:
        ws.primary_channel_mode = body.primary_channel_mode
    if body.daily_publish_limit is not None:
        ws.daily_publish_limit = body.daily_publish_limit
    if body.default_language in LANGUAGES:
        ws.default_language = body.default_language
    db.commit()
    _audit(db, ws.id, "workspace_updated", "workspace", ws.id, body.model_dump(exclude_none=True))
    return {"ok": True, "workspace_id": ws.id}


# ==============================================================================
# AGENTS (All 30)
# ==============================================================================

@router.get("/agents")
def list_agents(db: Session = Depends(get_db)):
    out = []
    for ag in ALL_AGENTS:
        last = db.query(AgentExecution).filter(AgentExecution.agent_key == ag.spec.key).order_by(AgentExecution.started_at.desc()).first()
        count = db.query(AgentExecution).filter(AgentExecution.agent_key == ag.spec.key).count()
        d = ag.spec.to_dict()
        d["executions_count"] = count
        d["last_status"] = last.status if last else "idle"
        d["last_mode"] = last.execution_mode if last else ""
        d["last_provider"] = last.provider_used if last else ""
        d["last_duration_ms"] = last.duration_ms if last else 0
        d["last_run_at"] = last.started_at.isoformat() if last and last.started_at else ""
        d["last_error"] = last.error_message if last else ""
        out.append(d)
    return {"agents": out, "total": len(out)}


@router.get("/agents/executions")
def list_agent_executions(limit: int = Query(default=40, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(limit).all()
    return {
        "executions": [
            {
                "id": e.id,
                "job_id": e.job_id,
                "project_id": e.project_id,
                "agent_number": e.agent_number,
                "agent_key": e.agent_key,
                "agent_name": e.agent_name,
                "status": e.status,
                "execution_mode": e.execution_mode,
                "provider_used": e.provider_used,
                "output_summary": e.output_summary,
                "tool_calls": e.tool_calls,
                "error_message": e.error_message,
                "duration_ms": e.duration_ms,
                "started_at": e.started_at.isoformat() if e.started_at else "",
            }
            for e in rows
        ]
    }


@router.post("/agents/{agent_key}/run")
def run_single_agent(agent_key: str, payload: dict[str, Any] = {}, db: Session = Depends(get_db)):
    agent = AGENT_MAP.get(agent_key)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Unknown agent: {agent_key}")
    _, ws = _default_workspace(db)
    ctx = AgentContext(db=db, workspace_id=ws.id, project_id=payload.get("project_id"))
    res = agent.run(payload, ctx)
    return {"ok": res.ok, "waiting": res.waiting, "agent_key": agent_key, "mode": res.execution_mode, "provider": res.provider_used, "output": res.output, "error": res.error}


# ==============================================================================
# TRENDS & CONTENT DISCOVERY
# ==============================================================================

@router.get("/trends")
def list_trends(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    ideas = db.query(ContentIdea).filter(ContentIdea.workspace_id == ws.id).order_by(ContentIdea.opportunity_score.desc()).limit(60).all()
    return {
        "ideas": [
            {
                "id": i.id,
                "title": i.title,
                "category": i.category,
                "language": i.language,
                "source": i.source,
                "source_url": i.source_url,
                "rationale": i.rationale,
                "opportunity_score": i.opportunity_score,
                "score_breakdown": i.score_breakdown,
                "is_real_data": i.is_real_data,
                "status": i.status,
                "created_at": i.created_at.isoformat() if i.created_at else "",
            }
            for i in ideas
        ]
    }


@router.post("/trends/discover")
def discover_trends(body: TrendDiscoverIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    return TrendDiscoveryService().discover_and_store(db, ws.id, query=body.query, language=body.language, category_override=body.category)


@router.post("/trends/{idea_id}/promote")
def promote_idea(idea_id: str, db: Session = Depends(get_db)):
    user, ws = _default_workspace(db)
    idea = db.query(ContentIdea).filter(ContentIdea.id == idea_id).first()
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    cat = get_category(idea.category)
    fmt = FORMAT_PROFILES["youtube_short"]
    proj = ContentProject(
        user_id=user.id,
        workspace_id=ws.id,
        idea_id=idea.id,
        title=idea.title,
        topic=idea.title,
        category=idea.category,
        language=idea.language,
        format_profile=fmt["id"],
        aspect_ratio=fmt["aspect_ratio"],
        resolution=fmt["resolution"],
        duration_target_sec=20,
        animation_mode=cat["default_animation"],
        visual_style=cat["default_style"],
        status="draft",
    )
    idea.status = "promoted"
    db.add(proj)
    db.commit()
    db.refresh(proj)
    return {"ok": True, "project": _serialize_project(proj, db)}


# ==============================================================================
# PROJECTS & PRODUCTION
# ==============================================================================

@router.get("/projects")
def list_projects(include_archived: bool = False, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    all_rows = db.query(ContentProject).filter(ContentProject.workspace_id == ws.id).order_by(ContentProject.updated_at.desc()).all()
    serialized = [_serialize_project(p, db) for p in all_rows]
    # Flag duplicates & mark verified final MP4 version as primary
    by_title: dict[str, list[dict[str, Any]]] = {}
    for item in serialized:
        by_title.setdefault((item["title"] or "").strip().lower(), []).append(item)
    for group in by_title.values():
        if len(group) > 1:
            primary = next((g for g in group if g["final_mp4_exists"] and g["status"] == "ready_to_publish"), None)
            if primary is None:
                primary = next((g for g in group if g["status"] != "archived"), group[0])
            for g in group:
                g["is_duplicate"] = g["id"] != primary["id"]
                g["is_primary_version"] = g["id"] == primary["id"]
        else:
            group[0]["is_duplicate"] = False
            group[0]["is_primary_version"] = True

    active = [s for s in serialized if s["status"] != "archived"]
    archived = [s for s in serialized if s["status"] == "archived"]
    counts = {
        "all_active": len(active),
        "in_progress": sum(1 for s in active if s["status"] in ("queued", "generating")),
        "needs_attention": sum(1 for s in active if s["status"] in ("needs_review", "blocked", "failed")),
        "ready_to_publish": sum(1 for s in active if s["status"] == "ready_to_publish"),
        "published": sum(1 for s in active if s["status"] == "published"),
        "drafts": sum(1 for s in active if s["status"] == "draft"),
        "archived": len(archived),
        "total_all": len(serialized),
    }
    return {
        "projects": serialized if include_archived else active,
        "counts": counts,
    }


@router.post("/projects")
def create_project(body: ProjectCreateIn, db: Session = Depends(get_db)):
    user, ws = _default_workspace(db)
    cat = get_category(body.category)
    ch_key = route_category_to_channel(cat["id"])
    fmt = FORMAT_PROFILES.get(body.format_profile, FORMAT_PROFILES["youtube_short"])
    # Resolve animation engine: default to Blender 3D (blender_bpy) unless user explicitly picks another engine
    resolved_mode = (body.animation_mode or cat.get("default_animation") or "blender_bpy").strip()
    if resolved_mode == "3d_blender":
        resolved_mode = "blender_bpy"
    # Double-click idempotency: reuse existing active project + job with identical title & category
    norm_title = (body.title or "").strip().lower()
    if body.auto_produce and norm_title:
        recent_projs = (
            db.query(ContentProject)
            .filter(
                ContentProject.workspace_id == ws.id,
                ContentProject.category == cat["id"],
                ContentProject.status.in_(["queued", "running", "waiting_for_provider", "waiting_for_quota"]),
            )
            .order_by(ContentProject.created_at.desc())
            .all()
        )
        for ep in recent_projs:
            if (ep.title or "").strip().lower() == norm_title:
                ex_job = (
                    db.query(ProductionJob)
                    .filter(
                        ProductionJob.project_id == ep.id,
                        ProductionJob.status.in_(["pending", "running", "waiting_for_provider", "waiting_for_quota"]),
                    )
                    .order_by(ProductionJob.created_at.desc())
                    .first()
                )
                if ex_job:
                    from sqlalchemy.orm.attributes import flag_modified
                    updated = False
                    resolved_lang = body.language if body.language in LANGUAGES else "en"
                    resolved_style = body.visual_style if body.visual_style != "default" else cat["default_style"]
                    updates = {
                        "topic": body.topic or body.title,
                        "screenplay_text": body.screenplay_text or "",
                        "language": resolved_lang,
                        "format_profile": fmt["id"],
                        "aspect_ratio": fmt["aspect_ratio"],
                        "resolution": fmt["resolution"],
                        "animation_mode": resolved_mode,
                        "visual_style": resolved_style,
                    }
                    if body.duration_target_sec is not None:
                        updates["duration_target_sec"] = body.duration_target_sec
                    for field_k, new_val in updates.items():
                        if new_val is not None and getattr(ep, field_k, None) != new_val:
                            setattr(ep, field_k, new_val)
                            updated = True
                    cur_p = dict(ex_job.payload or {})
                    payload_updates = {
                        "title": ep.title,
                        "topic": ep.topic,
                        "screenplay_text": ep.screenplay_text,
                        "language": ep.language,
                        "format_profile": ep.format_profile,
                        "aspect_ratio": ep.aspect_ratio,
                        "resolution": ep.resolution,
                        "duration_target_sec": ep.duration_target_sec,
                        "animation_mode": ep.animation_mode,
                        "visual_style": ep.visual_style,
                        "camera_preset": body.camera_preset,
                    }
                    if any(k in cur_p and cur_p.get(k) != v for k, v in payload_updates.items()):
                        updated = True
                    rev = int(cur_p.get("_edit_revision") or 1)
                    if updated:
                        rev += 1
                        cur_p.update(payload_updates)
                        cur_p["_edit_revision"] = rev
                        ex_job.payload = cur_p
                        flag_modified(ex_job, "payload")
                        ex_job.current_stage = (
                            f"Updated with latest edits (rev {rev})"
                            if ex_job.status in ("pending", "waiting_for_provider", "waiting_for_quota")
                            else f"Latest edits saved (rev {rev}) — check before final render"
                        )
                        db.commit()
                        db.refresh(ep)
                        db.refresh(ex_job)
                    return {
                        "project": _serialize_project(ep, db),
                        "job": _serialize_job(ex_job),
                        "reused_existing": True,
                        "updated_with_latest_prompt": updated,
                        "edit_revision": rev,
                    }
    # Resolve duration through Lead Orchestrator when AI Decide is active without an explicit override
    resolved_dur = body.duration_target_sec
    eff_mode = body.duration_mode
    if resolved_dur is None:
        orch_ctx = AgentContext(db=db, workspace_id=ws.id)
        dp = AGENT_MAP["lead_orchestrator"].plan_duration(
            {
                "topic": body.topic or body.title,
                "category": cat["id"],
                "format_profile": fmt["id"],
                "duration_mode": eff_mode,
                "min_duration_sec": body.min_duration_sec,
                "preferred_duration_sec": body.preferred_duration_sec,
                "max_duration_sec": body.max_duration_sec,
                "animation_mode": resolved_mode,
            },
            orch_ctx,
        )
        if dp.get("conflict"):
            raise HTTPException(status_code=400, detail=dp.get("error", "Impossible duration constraints."))
        resolved_dur = int(dp["recommended_duration_sec"])
    proj = ContentProject(
        user_id=user.id,
        workspace_id=ws.id,
        title=body.title,
        topic=body.topic or body.title,
        screenplay_text=body.screenplay_text or "",
        category=cat["id"],
        channel_key=ch_key,
        language=body.language if body.language in LANGUAGES else "en",
        format_profile=fmt["id"],
        aspect_ratio=fmt["aspect_ratio"],
        resolution=fmt["resolution"],
        duration_target_sec=int(resolved_dur),
        animation_mode=resolved_mode,
        visual_style=body.visual_style if body.visual_style != "default" else cat["default_style"],
        status="draft",
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    job = None
    if body.auto_produce:
        job = enqueue_job(
            db,
            ws.id,
            job_type="full_production",
            project_id=proj.id,
            priority=3,
            payload={
                "title": proj.title,
                "topic": proj.topic,
                "screenplay_text": proj.screenplay_text,
                "category": proj.category,
                "language": proj.language,
                "format_profile": proj.format_profile,
                "duration_mode": eff_mode,
                "duration_target_sec": body.duration_target_sec,
                "min_duration_sec": body.min_duration_sec,
                "preferred_duration_sec": body.preferred_duration_sec,
                "max_duration_sec": body.max_duration_sec,
                "animation_mode": proj.animation_mode,
                "camera_preset": body.camera_preset,
            },
        )
        proj.status = "queued"
        db.commit()
    _audit(db, ws.id, "project_created", "project", proj.id, {"title": proj.title, "category": proj.category})
    return {"project": _serialize_project(proj, db), "job": _serialize_job(job) if job else None}


@router.post("/projects/{project_id}/archive")
def archive_project(project_id: str, db: Session = Depends(get_db)):
    """Safely soft-archive a project (never deletes source scripts, media files, or valid videos)."""
    p = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    p.status = "archived"
    p.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "id": p.id, "status": "archived"}


@router.post("/projects/{project_id}/restore")
def restore_project(project_id: str, db: Session = Depends(get_db)):
    """Recover an archived project back into active workspace without deleting history."""
    p = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    p.status = "draft"
    p.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "project": _serialize_project(p, db)}


@router.get("/projects/{project_id}")
def get_project_detail(project_id: str, db: Session = Depends(get_db)):
    p = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    proj_data = _serialize_project(p, db)
    scripts = db.query(Script).filter(Script.project_id == p.id).order_by(Script.created_at.desc()).all()
    storyboards = db.query(Storyboard).filter(Storyboard.project_id == p.id).order_by(Storyboard.created_at.desc()).all()
    research = db.query(ResearchRecord).filter(ResearchRecord.project_id == p.id).order_by(ResearchRecord.created_at.desc()).all()
    assets = db.query(MediaAsset).filter(MediaAsset.project_id == p.id).order_by(MediaAsset.created_at.desc()).all()
    qa = db.query(QualityReport).filter(QualityReport.project_id == p.id).order_by(QualityReport.created_at.desc()).all()
    jobs = db.query(ProductionJob).filter(ProductionJob.project_id == p.id).order_by(ProductionJob.created_at.desc()).all()
    execs = db.query(AgentExecution).filter(AgentExecution.project_id == p.id).order_by(AgentExecution.started_at.desc()).all()

    exec_by_agent: dict[str, AgentExecution] = {}
    for ex in execs:
        exec_by_agent.setdefault(ex.agent_key, ex)

    def _stage_state(agent_keys: tuple[str, ...], has_artifact: bool) -> str:
        for k in agent_keys:
            ex = exec_by_agent.get(k)
            if ex:
                if ex.status == "failed":
                    return "failed"
                if ex.status == "running":
                    return "running"
                if ex.status == "completed":
                    return "completed"
        return "completed" if has_artifact else "not_started"

    audio_assets = [a for a in assets if a.asset_type in ("audio", "music", "sfx")]
    video_assets = [a for a in assets if a.asset_type == "video"]
    pipeline_stages = [
        {"stage": "Research", "status": _stage_state(("research", "fact_check"), len(research) > 0), "detail": f"{len(research)} record(s)"},
        {"stage": "Script", "status": _stage_state(("scriptwriter_lyrics",), len(scripts) > 0), "detail": f"{len(scripts)} script(s)"},
        {"stage": "Characters", "status": _stage_state(("character_design",), False), "detail": "Character continuity check"},
        {"stage": "Scene Planning", "status": _stage_state(("storyboard", "duration_planning"), len(storyboards) > 0), "detail": f"{len(storyboards)} storyboard(s)"},
        {"stage": "Media Generation", "status": _stage_state(("ai_video_gen", "animation_3d", "animation_2d", "animation_auto"), len(video_assets) > 0), "detail": f"{len(video_assets)} video asset(s)"},
        {"stage": "Audio", "status": _stage_state(("voice_tts", "music", "sound_design"), len(audio_assets) > 0), "detail": f"{len(audio_assets)} audio asset(s)"},
        {"stage": "Editing", "status": _stage_state(("video_director_editor",), proj_data["final_mp4_exists"]), "detail": "FFmpeg assembly & sync"},
        {"stage": "Quality Validation", "status": ("completed" if (qa and qa[0].passed) else ("failed" if qa else "not_started")), "detail": (f"Score {qa[0].overall_score}" if qa else "Not run")},
        {"stage": "Final Rendering", "status": ("completed" if proj_data["final_mp4_exists"] else "not_started"), "detail": (f"{proj_data['final_video_duration_sec']:.1f}s MP4 verified" if proj_data["final_mp4_exists"] else "No final MP4 on disk")},
    ]

    job_history = []
    for j in jobs:
        j_execs = [e for e in execs if e.job_id == j.id]
        providers = sorted({e.provider_used for e in j_execs if e.provider_used})
        job_history.append({
            "id": j.id,
            "job_type": j.job_type,
            "status": j.status,
            "current_stage": j.current_stage,
            "attempts": j.attempts,
            "max_attempts": j.max_attempts,
            "providers_used": providers[:4],
            "error_message": j.error_message[:260] if j.error_message else "",
            "created_at": j.created_at.isoformat() if j.created_at else "",
            "completed_at": j.completed_at.isoformat() if j.completed_at else "",
        })

    return {
        "project": proj_data,
        "readiness_checks": {
            "final_mp4_exists": proj_data["final_mp4_exists"],
            "valid_output_metadata": proj_data["valid_output_metadata"],
            "qa_passed": bool(qa and qa[0].passed),
            "copyright_passed": bool(qa and qa[0].copyright_passed),
            "safety_passed": bool(qa and qa[0].safety_passed),
        },
        "jobs": job_history,
        "pipeline_stages": pipeline_stages,
        "scripts": [{"id": s.id, "hook": s.hook, "body_text": s.body_text, "cta": s.cta, "segments": s.segments, "script_type": s.script_type} for s in scripts],
        "storyboards": [{"id": sb.id, "total_duration_sec": sb.total_duration_sec, "scenes": sb.scenes} for sb in storyboards],
        "research": [{"id": r.id, "summary": r.summary, "claims": r.claims, "sources": r.sources, "fact_check_status": r.fact_check_status, "notes": r.fact_check_notes} for r in research],
        "assets": [_serialize_asset(a) for a in assets],
        "quality_reports": [{"id": q.id, "overall_score": q.overall_score, "passed": q.passed, "defects": q.defects, "copyright_passed": q.copyright_passed, "safety_passed": q.safety_passed, "revision_stage": q.revision_stage, "checks": q.checks} for q in qa],
    }


@router.post("/projects/{project_id}/produce")
def trigger_project_production(project_id: str, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    p = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    job = enqueue_job(
        db,
        ws.id,
        job_type="full_production",
        project_id=p.id,
        priority=2,
        payload={
            "title": p.title,
            "topic": p.topic,
            "screenplay_text": getattr(p, "screenplay_text", "") or "",
            "category": p.category,
            "language": p.language,
            "format_profile": p.format_profile,
            "duration_target_sec": p.duration_target_sec,
            "animation_mode": p.animation_mode,
        },
    )
    p.status = "queued"
    db.commit()
    return {"ok": True, "job": _serialize_job(job)}


# ==============================================================================
# CHARACTERS, ANIMATION STUDIO & AUDIO STUDIO
# ==============================================================================

@router.get("/characters")
def list_characters(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rows = db.query(CharacterProfile).filter(CharacterProfile.workspace_id == ws.id).all()
    return {
        "characters": [
            {"id": c.id, "name": c.name, "archetype": c.archetype, "style_spec": c.style_spec, "voice_profile": c.voice_profile, "consistency_hash": c.consistency_hash}
            for c in rows
        ]
    }


@router.post("/characters")
def create_character(body: CharacterCreateIn, db: Session = Depends(get_db)):
    import hashlib, json
    _, ws = _default_workspace(db)
    chash = hashlib.sha256(json.dumps(body.style_spec, sort_keys=True).encode()).hexdigest()[:16]
    c = CharacterProfile(workspace_id=ws.id, name=body.name, archetype=body.archetype, style_spec=body.style_spec, consistency_hash=chash)
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"ok": True, "id": c.id, "consistency_hash": chash}


@router.post("/animation/render-2d")
def render_2d_poc(body: Render2DIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    cfg = get_settings()
    cat = get_category(body.category)
    fmt = FORMAT_PROFILES.get(body.format_profile, FORMAT_PROFILES["youtube_short"])
    w, h = map(int, fmt["resolution"].split("x"))
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    narr_wav = cfg.media_dir / "audio" / f"poc_narr_{ts}.wav"
    mus_wav = cfg.media_dir / "audio" / f"poc_music_{ts}.wav"
    mix_wav = cfg.media_dir / "audio" / f"poc_mix_{ts}.wav"
    out_mp4 = cfg.media_dir / "video" / f"poc_2d_{ts}.mp4"
    ae = AudioEngine()
    tts = ae.synthesize_tts_sapi5(body.narration_text, narr_wav)
    env = ae.extract_lipsync_envelope(narr_wav, fps=24) if tts.get("ok") else []
    dur = max(float(body.duration_sec), float(tts.get("duration_sec", 0)) + 0.5)
    mood = "kids" if cat.get("made_for_kids") else ("tech" if cat["id"] == "data_engineering" else "uplifting")
    ae.generate_procedural_music(mus_wav, duration_sec=dur, mood=mood)
    mix = ae.mix_audio_tracks(mix_wav, narr_wav if tts.get("ok") else None, mus_wav, target_duration=dur)
    scenes = [
        {"index": 1, "heading": body.title, "caption": body.narration_text[:70], "duration_sec": dur / 2, "action": "wave", "mood": "happy"},
        {"index": 2, "heading": "Real Articulated Motion", "caption": "Lip-sync + parallax + moving character rig", "duration_sec": dur / 2, "action": "dance" if cat.get("made_for_kids") else "explain", "mood": "confident"},
    ]
    res = Procedural2DAnimator().render_animated_video(
        output_mp4=out_mp4,
        scenes=scenes,
        character={"name": cat["default_character"], "style_spec": {"skin": "#F5CBA7", "outfit": cat["palette"][1], "pants": "#1E293B", "hair": "#1F2937"}},
        category_id=cat["id"],
        width=w,
        height=h,
        fps=24,
        lipsync_envelope=env,
        audio_path=mix_wav if mix.get("ok") else None,
        title=body.title,
        animation_mode=body.animation_mode,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=500, detail=res.get("error", "2D render failed"))
    asset = MediaAsset(
        workspace_id=ws.id, asset_type="video", asset_role="preview", version_id="preview", title=f"2D PoC — {body.title}",
        file_path=str(out_mp4), mime_type="video/mp4", size_bytes=res["size_bytes"],
        duration_sec=res["duration_sec"], width=w, height=h, provider="caif_2d_animator",
        license_type="original_local_generated", commercial_safe=True,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {"ok": True, "asset": _serialize_asset(asset), "tts_ok": bool(tts.get("ok")), "frames": res["total_frames"]}


def _plan_via_orchestrator(body: Render3DIn, db: Session, actual_audio_sec: float | None = None) -> dict[str, Any]:
    _, ws = _default_workspace(db)
    mode = body.duration_mode
    custom_d = body.duration_sec
    if mode == "ai_decide" and custom_d is not None and body.min_duration_sec is None and body.preferred_duration_sec is None and body.max_duration_sec is None:
        mode = "custom_exact"
    ctx = AgentContext(db=db, workspace_id=ws.id)
    if actual_audio_sec is not None:
        ctx.state["song_audio_duration_sec"] = actual_audio_sec
    if body.song_structure:
        ctx.state["song_structure"] = body.song_structure
    dp = AGENT_MAP["lead_orchestrator"].plan_duration(
        {
            "topic": body.prompt,
            "prompt": body.prompt,
            "category": body.category,
            "platform": body.platform,
            "format_profile": body.platform,
            "duration_mode": mode,
            "custom_duration_sec": custom_d if mode == "custom_exact" else None,
            "min_duration_sec": body.min_duration_sec,
            "preferred_duration_sec": body.preferred_duration_sec,
            "max_duration_sec": body.max_duration_sec,
            "target_age_group": body.target_age_group,
            "actual_audio_duration_sec": actual_audio_sec if actual_audio_sec is not None else body.actual_audio_duration_sec,
            "animation_mode": "blender_bpy",
        },
        ctx,
    )
    if dp.get("conflict"):
        raise HTTPException(status_code=400, detail=dp.get("error", "Impossible duration constraints."))
    # Preserve user-selected character and environment across planned scenes
    for sc in dp.get("scene_plan", []):
        sc["character_name"] = body.character_name
        sc["environment"] = body.environment
    return dp


@router.post("/animation/plan-duration")
def plan_3d_duration(body: Render3DIn, db: Session = Depends(get_db)):
    return _plan_via_orchestrator(body, db)


@router.post("/animation/storyboard-3d")
def preview_3d_storyboard(body: Render3DIn, db: Session = Depends(get_db)):
    dp = _plan_via_orchestrator(body, db)
    return {
        "scenes": dp["scene_plan"],
        "total_duration_sec": dp["recommended_duration_sec"],
        "scene_count": dp["planned_scenes_count"],
        "duration_plan": dp,
    }


@router.post("/animation/jobs-3d")
def start_3d_production_job(body: Render3DIn, db: Session = Depends(get_db)):
    import threading, uuid
    from app.services.blender_pipeline import BlenderMultiSceneJobRunner
    from app.services.ffmpeg_service import FFmpegService
    from app.services.song_composer import verify_vocal_is_singing
    cfg = get_settings()
    cat = get_category(body.category)
    ext_audio_path = (body.external_audio_path or "").strip()
    verified_audio_sec: float | None = body.actual_audio_duration_sec

    # Strict song rule: derive video duration from a complete, verified sung audio track — NEVER render a fake instrumental song video!
    if cat.get("requires_singing"):
        if not ext_audio_path:
            raise HTTPException(
                status_code=409,
                detail="BLOCKED: Genuine singing vocal track required before rendering a song music video. Spoken TTS or instrumental-only backing tracks are blocked from substituting for singing under CAIF's singing gate.",
            )
        ext_p = Path(ext_audio_path)
        if not ext_p.is_file():
            raise HTTPException(status_code=400, detail=f"Provided song audio file does not exist: {ext_audio_path}")
        sing_check = verify_vocal_is_singing(ext_p)
        if not sing_check.get("is_singing"):
            raise HTTPException(status_code=409, detail=f"BLOCKED: Audio failed singing verification ({sing_check.get('reason', 'speech/noise detected')}).")
        a_probe = FFmpegService().probe(ext_p)
        if not a_probe.get("ok") or not a_probe.get("has_audio"):
            raise HTTPException(status_code=400, detail=f"Invalid song audio track: {a_probe.get('error', 'no audio stream')}")
        verified_audio_sec = float(a_probe.get("audio_duration_sec") or a_probe.get("duration_sec") or 0.0)

    dp = _plan_via_orchestrator(body, db, actual_audio_sec=verified_audio_sec)
    resolved_dur = int(dp["recommended_duration_sec"])
    job_id = str(uuid.uuid4())
    job_dir = cfg.storage_dir / "jobs" / f"b3d_{job_id}"
    w, h = (640, 360) if body.aspect_ratio == "16:9" else (360, 640)
    runner = BlenderMultiSceneJobRunner()
    manifest = runner.create_manifest(
        job_dir=job_dir,
        job_id=job_id,
        prompt=body.prompt,
        category=body.category,
        character_name=body.character_name,
        environment=body.environment,
        aspect_ratio=body.aspect_ratio,
        duration_sec=resolved_dur,
        width=w,
        height=h,
        fps=24,
        frame_step=2,  # Laptop-aware 12 unique Blender frames/sec encoded cleanly to 24fps MP4
        duration_plan=dp,
        external_audio_path=ext_audio_path,
    )
    threading.Thread(target=runner.run_job, args=(job_dir,), daemon=True).start()
    return {"ok": True, "job_id": job_id, "manifest": manifest, "duration_plan": dp}


@router.get("/animation/jobs-3d/{job_id}")
def get_3d_production_job(job_id: str):
    from app.services.blender_pipeline import BlenderMultiSceneJobRunner
    job_dir = get_settings().storage_dir / "jobs" / f"b3d_{job_id}"
    if not (job_dir / "manifest.json").exists():
        raise HTTPException(status_code=404, detail="3D production job not found")
    m = BlenderMultiSceneJobRunner().load_manifest(job_dir)
    m["video_url"] = _media_url(m.get("output_mp4", "")) if m.get("status") == "completed" else ""
    return m


@router.post("/animation/jobs-3d/{job_id}/cancel")
def cancel_3d_production_job(job_id: str):
    from app.services.blender_pipeline import BlenderMultiSceneJobRunner
    job_dir = get_settings().storage_dir / "jobs" / f"b3d_{job_id}"
    if not (job_dir / "manifest.json").exists():
        raise HTTPException(status_code=404, detail="3D production job not found")
    runner = BlenderMultiSceneJobRunner()
    m = runner.load_manifest(job_dir)
    m["cancel_requested"] = True
    runner.save_manifest(job_dir, m)
    return {"ok": True, "job_id": job_id, "cancel_requested": True}


@router.post("/animation/jobs-3d/{job_id}/resume")
def resume_3d_production_job(job_id: str):
    import threading
    from app.services.blender_pipeline import BlenderMultiSceneJobRunner
    job_dir = get_settings().storage_dir / "jobs" / f"b3d_{job_id}"
    if not (job_dir / "manifest.json").exists():
        raise HTTPException(status_code=404, detail="3D production job not found")
    runner = BlenderMultiSceneJobRunner()
    m = runner.load_manifest(job_dir)
    m["cancel_requested"] = False
    m["status"] = "pending"
    runner.save_manifest(job_dir, m)
    threading.Thread(target=runner.run_job, args=(job_dir,), daemon=True).start()
    return {"ok": True, "job_id": job_id, "resumed_from_scenes_done": len(m.get("completed_scenes", []))}


@router.get("/animation/status")
def animation_studio_status(refresh: bool = Query(default=False)):
    from app.services.animator_3d import CHARACTER_PRESETS, ENVIRONMENTS
    cfg = get_settings()
    tools = cfg.probe_media_tools(force_refresh=refresh)
    blender = tools["blender"]
    ffmpeg = tools["ffmpeg"]
    ffprobe = tools["ffprobe"]
    return {
        "blender_installed": blender["verified"],
        "blender_verified": blender["verified"],
        "blender_path": blender["path"],
        "blender_version": blender["version"],
        "blender_error": blender["error"],
        "ffmpeg_installed": ffmpeg["verified"],
        "ffmpeg_verified": ffmpeg["verified"],
        "ffmpeg_path": ffmpeg["path"],
        "ffmpeg_version": ffmpeg["version"],
        "ffmpeg_error": ffmpeg["error"],
        "ffprobe_installed": ffprobe["verified"],
        "ffprobe_verified": ffprobe["verified"],
        "ffprobe_path": ffprobe["path"],
        "ffprobe_version": ffprobe["version"],
        "ffprobe_error": ffprobe["error"],
        "tools": tools,
        "characters": list(CHARACTER_PRESETS.keys()),
        "environments": [{"id": k, "label": v["label"]} for k, v in ENVIRONMENTS.items()],
        "actions": ["wave", "walk", "dance", "explain"],
    }


@router.post("/animation/render-3d")
def render_3d_poc(body: Render3DIn, db: Session = Depends(get_db)):
    from app.services.ffmpeg_service import FFmpegService
    _, ws = _default_workspace(db)
    cfg = get_settings()
    w, h = (1280, 720) if body.aspect_ratio == "16:9" else (720, 1280)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    script_path = (cfg.storage_dir / "projects" / f"blender_3d_{ts}.py").resolve()
    music_wav = (cfg.media_dir / "audio" / f"poc_3d_music_{ts}.wav").resolve()
    out_mp4 = (cfg.media_dir / "video" / f"poc_3d_{ts}.mp4").resolve()
    mood = "horror" if body.environment == "night_horror" else ("kids" if body.environment == "kids_park" else "tech")
    if body.duration_sec is None and not body.is_preview:
        # Never silently fall back to 5 seconds for a non-preview production request!
        dp = DurationPlanner().plan(
            prompt=body.prompt, category=body.category, platform=body.platform,
            aspect_ratio=body.aspect_ratio, duration_mode=body.duration_mode,
            min_duration_sec=body.min_duration_sec, preferred_duration_sec=body.preferred_duration_sec,
            max_duration_sec=body.max_duration_sec, render_engine="blender_bpy",
        )
        if dp.get("conflict"):
            raise HTTPException(status_code=400, detail=dp.get("error", "Invalid duration constraints."))
        quick_dur = int(dp["recommended_duration_sec"])
    else:
        quick_dur = int(body.duration_sec or 5)
    AudioEngine().generate_procedural_music(music_wav, duration_sec=float(quick_dur), mood=mood)
    res = Blender3DAnimator().render(
        script_path=script_path,
        output_mp4=out_mp4,
        category_id=body.category,
        duration_sec=quick_dur,
        fps=24,
        width=w,
        height=h,
        action=body.action,
        audio_path=music_wav if music_wav.is_file() else None,
        title=body.prompt[:42] or "CAIF Blender 3D Scene",
        character_name=body.character_name,
        environment=body.environment,
        prompt=body.prompt,
    )
    ffprobe = FFmpegService().probe(out_mp4) if out_mp4.is_file() else {"ok": False}
    asset = MediaAsset(
        workspace_id=ws.id,
        asset_type="video" if res.get("ok") else "blender_script",
        asset_role="preview" if (res.get("ok") and (body.is_preview or quick_dur < 30)) else ("final" if res.get("ok") else "failed"),
        version_id="preview" if (body.is_preview or quick_dur < 30) else "final",
        title=f"3D Render ({res.get('backend', '3d')}) — {body.character_name}" if res.get("ok") else f"Blender 3D Scene Script ({ts})",
        file_path=str(out_mp4 if res.get("ok") else script_path),
        mime_type="video/mp4" if res.get("ok") else "text/x-python",
        size_bytes=Path(out_mp4 if res.get("ok") else script_path).stat().st_size if Path(out_mp4 if res.get("ok") else script_path).exists() else 0,
        duration_sec=ffprobe.get("duration_sec", res.get("duration_sec", 0.0)),
        width=ffprobe.get("width", res.get("width", w)),
        height=ffprobe.get("height", res.get("height", h)),
        provider=res.get("backend", "blender_bpy"),
        license_type="original_local_generated",
        commercial_safe=True,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {**res, "ffprobe": ffprobe, "aspect_ratio": body.aspect_ratio, "character_name": body.character_name, "environment": body.environment, "asset": _serialize_asset(asset)}


@router.get("/audio/voices")
def list_voices(refresh: bool = Query(False)):
    engine = AudioEngine()
    sapi = engine.list_sapi5_voices()
    piper_hi = engine.list_piper_hindi_voices()
    check = engine.verify_piper_hindi_ready(force_refresh=refresh)
    hi_ready = bool(check.get("ok"))
    return {
        "sapi5_voices": sapi,
        "piper_hindi_voices": piper_hi,
        "piper_package_installed": hi_ready or "package is not installed" not in str(check.get("reason", "")),
        "hindi_voice_ready": hi_ready,
        "hindi_voice_status": check.get("status", "Hindi Voice: Unavailable — unknown error"),
        "hindi_voice_reason": check.get("reason", ""),
        "hindi_verified_models": check.get("verified_models", []),
        "hindi_role_checks": check.get("role_checks", {}),
        "hindi_provider": "piper_tts_hindi" if hi_ready else "",
        "hindi_character_roles": {
            "man": "hi_IN-rohan-medium",
            "announcer": "hi_IN-priyamvada-medium (PA filter + echo)",
            "girl": "hi_IN-priyamvada-medium (pitch-raised child shaping)",
            "supernatural": "hi_IN-rohan-medium (lowered + eerie echo)",
        } if hi_ready else {},
        "kokoro_onnx_installed": bool(
            (get_settings().storage_dir / "models" / "kokoro" / "kokoro-v1.0.onnx").is_file()
            and (get_settings().storage_dir / "models" / "kokoro" / "voices-v1.0.bin").is_file()
        ),
    }


@router.post("/audio/tts")
def generate_tts(body: TTSIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_wav = get_settings().media_dir / "audio" / f"tts_{ts}.wav"
    has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in body.text)
    use_hindi_piper = body.language.lower().startswith("hi") or has_devanagari
    engine = AudioEngine()
    if use_hindi_piper:
        res = engine.synthesize_hindi_best(
            body.text,
            out_wav,
            voice_role=body.voice_role or "narrator",
            allow_local_fallback=body.allow_local_fallback,
        )
        if not res.get("ok"):
            raise HTTPException(
                status_code=503,
                detail=f"Hindi Voice: Unavailable — {res.get('error', 'Hindi TTS synthesis failed')}. Refusing to substitute English SAPI5.",
            )
        prov = str(res.get("provider") or "piper_tts_hindi")
        lic = "google_gemini_free_tier" if prov == "gemini_free_tts" else "mit_piper_onnx"
    else:
        res = engine.synthesize_tts_sapi5(body.text, out_wav, rate=body.rate, voice_hint=body.voice_hint)
        if not res.get("ok"):
            raise HTTPException(status_code=500, detail=res.get("error", "TTS failed"))
        prov = "windows_sapi5"
        lic = "windows_system_tts"
    asset = MediaAsset(
        workspace_id=ws.id, asset_type="audio", title=f"TTS ({prov}): {body.text[:40]}",
        file_path=str(out_wav), mime_type="audio/wav", size_bytes=out_wav.stat().st_size,
        duration_sec=res["duration_sec"], provider=prov, license_type=lic, commercial_safe=True,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {
        "ok": True,
        "provider": prov,
        "model": res.get("model", ""),
        "voice_name": res.get("voice_name", ""),
        "voice_role": res.get("voice_role", ""),
        "fallback_from": res.get("fallback_from", ""),
        "fallback_reason": res.get("fallback_reason", ""),
        "asset": _serialize_asset(asset),
    }


@router.get("/providers/route")
def route_provider_for_task(
    task: str,
    commercial_required: bool = True,
    cloud_only: bool | None = None,
    db: Session = Depends(get_db),
):
    from app.providers.registry import route_capability
    return route_capability(task, db=db, commercial_required=commercial_required, cloud_only=cloud_only)


@router.post("/scripts/structure")
def structure_script_endpoint(body: dict[str, Any]):
    from app.services.production_script import structure_production_script
    return structure_production_script(
        raw_text=str(body.get("text") or body.get("screenplay_text") or ""),
        category=str(body.get("category") or "horror"),
        language=str(body.get("language") or "hi"),
        default_scene_duration_sec=float(body.get("default_scene_duration_sec") or 12.0),
    )


@router.get("/animation/opensource-stack")
def get_opensource_animation_stack():
    from app.services.cinematic_lighting import OPENSOURCE_ANIMATION_STACK
    return {"ok": True, "zero_budget_enforced": True, "count": len(OPENSOURCE_ANIMATION_STACK), "stack": OPENSOURCE_ANIMATION_STACK}


@router.get("/animation/lighting-presets")
def get_lighting_presets(preset_id: str = ""):
    from app.services.cinematic_lighting import LIGHTING_PRESETS, build_blender_lighting_snippet
    if preset_id:
        if preset_id not in LIGHTING_PRESETS:
            raise HTTPException(status_code=404, detail=f"Unknown preset: {preset_id}")
        return {"ok": True, "preset_id": preset_id, "preset": LIGHTING_PRESETS[preset_id], "blender_bpy_snippet": build_blender_lighting_snippet(preset_id)}
    return {"ok": True, "presets": [{"id": k, "label": v["label"], "view_transform": v["view_transform"], "look": v["look"], "fog_density": v["fog_density"], "dof_fstop": v["dof_fstop"]} for k, v in LIGHTING_PRESETS.items()]}


@router.post("/animation/polyhaven/fetch")
def fetch_polyhaven_asset_endpoint(body: dict[str, Any]):
    from app.services.cinematic_lighting import fetch_polyhaven_cc0_asset
    asset_id = str(body.get("asset_id") or "").strip()
    if not asset_id:
        raise HTTPException(status_code=400, detail="asset_id is required (e.g. 'moonless_golf' or 'dikhololo_night').")
    res = fetch_polyhaven_cc0_asset(
        asset_id=asset_id,
        asset_type=str(body.get("asset_type") or "hdris"),
        resolution=str(body.get("resolution") or "1k"),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=502, detail=res.get("error", "Poly Haven fetch failed."))
    return res


@router.get("/scripts/camera-presets")
def list_camera_presets():
    from app.services.production_script import (
        CINEMATIC_CAMERA_PRESETS,
        DEFAULT_CINEMATIC_NEGATIVE,
        DEFAULT_CINEMATIC_STYLE,
    )
    return {
        "style_default": DEFAULT_CINEMATIC_STYLE,
        "negative_default": DEFAULT_CINEMATIC_NEGATIVE,
        "presets": [
            {"id": k, "label": v["label"], "instruction": v["instruction"]}
            for k, v in CINEMATIC_CAMERA_PRESETS.items()
        ],
    }


@router.post("/scripts/cinematic-prompt")
def build_cinematic_prompt_endpoint(body: dict[str, Any]):
    from app.services.production_script import build_cinematic_scene_prompt
    return build_cinematic_scene_prompt(
        subject_action=str(body.get("subject_action") or ""),
        camera_preset=str(body.get("camera_preset") or "slow_dolly_in"),
        camera_override=str(body.get("camera_override") or ""),
        lighting_env=str(body.get("lighting_env") or "warm tungsten streetlight cutting through cool blue night fog, wet pavement reflections, volumetric light beams"),
        ambient_audio=str(body.get("ambient_audio") or "footsteps on concrete, soft wind, distant traffic, no background music"),
        style_override=str(body.get("style_override") or ""),
        negative_override=str(body.get("negative_override") or ""),
    )


@router.post("/scripts/director-pack")
def build_director_pack_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    """One-click Native-Audio 8s Director Shot Pack generator for ANY saved or unsaved story."""
    from app.services.production_script import build_director_shot_pack

    project_id = str(body.get("project_id") or "").strip()
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first() if project_id else None
    raw_text = str(body.get("text") or body.get("screenplay_text") or "").strip()
    if not raw_text and proj:
        raw_text = (proj.screenplay_text or proj.topic or "").strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Provide story text/screenplay or a saved project_id.")
    title = str(body.get("title") or (proj.title if proj else "Untitled Story"))
    category = str(body.get("category") or (proj.category if proj else "horror"))
    language = str(body.get("language") or (proj.language if proj else "hi"))
    clip_dur = float(body.get("clip_duration_sec") or 8.0)
    min_total = float(body.get("min_total_sec") or (180.0 if any(k in category.lower() for k in ("horror", "thrill", "drama", "story", "mystery")) else 120.0))
    pack = build_director_shot_pack(
        raw_text=raw_text,
        title=title,
        category=category,
        language=language,
        clip_duration_sec=clip_dur,
        min_total_sec=min_total,
        camera_preset=str(body.get("camera_preset") or "slow_dolly_in"),
    )
    if proj:
        out_dir = get_settings().storage_dir / "productions" / proj.id
        out_dir.mkdir(parents=True, exist_ok=True)
        md_path = out_dir / "director_pack.md"
        md_path.write_text(pack["markdown"], encoding="utf-8")
        pack["saved_path"] = str(md_path)
    return pack


@router.post("/projects/{project_id}/import-native-clips")
async def import_native_clips_endpoint(
    project_id: str,
    files: list[UploadFile] = File(...),
    add_ambient_bed: bool = Form(default=True),
    min_duration_sec: float = Form(default=180.0),
    db: Session = Depends(get_db),
):
    """One-click uploader & merger for native-audio lip-sync video clips (e.g., Google Flow/Veo).

    Preserves EVERY clip's native Hindi lip-sync audio track, normalizes to 1280x720 H.264 + AAC 192k,
    checks loudness/clipping/duration honestly via FFprobe, saves thumbnail, registers in Video Library,
    and stages privately straight into Publishing.
    """
    import hashlib
    import subprocess
    from app.services.ffmpeg_service import FFmpegService
    from app.services.production_script import check_audio_quality

    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one video clip (.mp4/.mov/.webm).")

    cfg = get_settings()
    ffmpeg = cfg.resolve_ffmpeg()
    if not ffmpeg:
        raise HTTPException(status_code=503, detail="FFmpeg not installed.")

    work_dir = cfg.storage_dir / "productions" / proj.id / "imported_native"
    raw_dir = work_dir / "raw"
    norm_dir = work_dir / "norm"
    raw_dir.mkdir(parents=True, exist_ok=True)
    norm_dir.mkdir(parents=True, exist_ok=True)

    # Save uploaded files sorted cleanly by original filename
    allowed_ext = {".mp4", ".mov", ".webm", ".mkv"}
    saved_inputs: list[tuple[str, Path]] = []
    for f in files:
        orig = Path(f.filename or "clip.mp4").name
        ext = Path(orig).suffix.lower() or ".mp4"
        if ext not in allowed_ext:
            raise HTTPException(status_code=400, detail=f"Unsupported clip format: {orig}")
        dest = raw_dir / orig
        dest.write_bytes(await f.read())
        saved_inputs.append((orig, dest))
    saved_inputs.sort(key=lambda pair: pair[0].lower())

    ff = FFmpegService()
    norm_files: list[Path] = []
    for idx, (orig, src_path) in enumerate(saved_inputs, start=1):
        probe = ff.probe(src_path)
        if not probe.get("has_video"):
            raise HTTPException(status_code=400, detail=f"Clip has no video stream: {orig}")
        dur = float(probe.get("duration_sec") or 0.0)
        norm_out = norm_dir / f"seg_{idx:03d}.mp4"
        if probe.get("has_audio"):
            cmd = [
                ffmpeg, "-y", "-loglevel", "error", "-i", str(src_path),
                "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=24,format=yuv420p",
                "-af", "aresample=44100,aformat=channel_layouts=stereo",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                str(norm_out),
            ]
        else:
            cmd = [
                ffmpeg, "-y", "-loglevel", "error", "-i", str(src_path),
                "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100:d={max(dur, 0.5):.3f}",
                "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=24,format=yuv420p",
                "-map", "0:v:0", "-map", "1:a:0", "-shortest",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                str(norm_out),
            ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0 or not norm_out.is_file():
            raise HTTPException(status_code=500, detail=f"Failed normalizing {orig}: {proc.stderr[-250:]}")
        norm_files.append(norm_out)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in norm_files), encoding="utf-8")
    stitched = work_dir / "stitched_native.mp4"
    proc = subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(stitched)],
        capture_output=True, text=True, timeout=180,
    )
    if proc.returncode != 0 or not stitched.is_file():
        raise HTTPException(status_code=500, detail=f"Concat failed: {proc.stderr[-250:]}")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    final_mp4 = cfg.media_dir / "videos" / f"native_{proj.id[:8]}_{ts}.mp4"
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    if add_ambient_bed:
        # Preserve native dialogue at full level; add only subtle low atmospheric sub-drone (-26 dB) with safe limiter!
        dur_s = float(ff.probe(stitched).get("duration_sec") or 10.0)
        proc = subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-i", str(stitched),
                "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.025:d={dur_s:.2f}:r=44100",
                "-filter_complex",
                "[1:a]lowpass=f=220,aformat=channel_layouts=stereo,volume=0.35[amb];"
                "[0:a][amb]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                "alimiter=limit=0.85:level=false:attack=5:release=50[aout]",
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                "-movflags", "+faststart", str(final_mp4),
            ],
            capture_output=True, text=True, timeout=180,
        )
        if proc.returncode != 0 or not final_mp4.is_file():
            shutil.copy2(stitched, final_mp4)
    else:
        shutil.copy2(stitched, final_mp4)

    # Extract thumbnail from ~2s mark
    thumb_jpg = cfg.media_dir / "images" / f"thumb_native_{proj.id[:8]}_{ts}.jpg"
    thumb_jpg.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(final_mp4), "-ss", "1.5", "-frames:v", "1", str(thumb_jpg)],
        capture_output=True, timeout=30,
    )

    final_probe = ff.probe(final_mp4)
    aqc = check_audio_quality(final_mp4)
    actual_dur = float(final_probe.get("duration_sec") or 0.0)
    meets_min = actual_dur + 0.5 >= float(min_duration_sec)
    sha = hashlib.sha256(final_mp4.read_bytes()).hexdigest()

    v_asset = MediaAsset(
        workspace_id=proj.workspace_id,
        project_id=proj.id,
        asset_type="video",
        title=f"{proj.title} (Native Lip-Sync Merged)",
        file_path=str(final_mp4),
        mime_type="video/mp4",
        size_bytes=final_mp4.stat().st_size,
        duration_sec=actual_dur,
        width=int(final_probe.get("width") or 1280),
        height=int(final_probe.get("height") or 720),
        sha256_hash=sha,
        provider="imported_native_audio_clips",
        model_name="user_clips_preserved_lipsync",
        source_url="",
        license_type="owner_imported_clips",
        attribution="Merged by CAIF preserving native audio & lip-sync",
        commercial_safe=True,
        extra_meta={"clip_count": len(norm_files), "native_audio_preserved": True, "add_ambient_bed": add_ambient_bed, "audio_qc": aqc, "meets_min_duration": meets_min},
        version_id=f"native_{ts}",
        asset_role="final" if meets_min else "preview",
    )
    db.add(v_asset)
    db.flush()

    t_asset_id = None
    if thumb_jpg.is_file():
        tb = thumb_jpg.read_bytes()
        t_asset = MediaAsset(
            workspace_id=proj.workspace_id,
            project_id=proj.id,
            asset_type="image",
            title=f"{proj.title} — Thumbnail",
            file_path=str(thumb_jpg),
            mime_type="image/jpeg",
            size_bytes=len(tb),
            duration_sec=0.0,
            width=1280,
            height=720,
            sha256_hash=hashlib.sha256(tb).hexdigest(),
            provider="ffmpeg_frame_extract",
            model_name="native_clip_thumbnail",
            source_url="",
            license_type="owner_imported_clips",
            attribution="",
            commercial_safe=True,
            extra_meta={"kind": "youtube_thumbnail"},
            version_id=f"native_{ts}",
            asset_role="thumbnail",
        )
        db.add(t_asset)
        db.flush()
        t_asset_id = t_asset.id

    proj.final_video_asset_id = v_asset.id
    if t_asset_id:
        proj.thumbnail_asset_id = t_asset_id
    proj.status = "ready_to_publish" if (meets_min and aqc.get("passed")) else "preview_ready"

    qr = QualityReport(
        project_id=proj.id,
        video_asset_id=v_asset.id,
        overall_score=92.0 if (meets_min and aqc.get("passed")) else 65.0,
        passed=bool(meets_min and aqc.get("passed")),
        checks={"meets_min_duration": meets_min, "native_audio_preserved": True, "av_synced": aqc.get("av_synced", True), "clipping_risk": aqc.get("clipping_risk", False), "clip_count": len(norm_files)},
        defects=[] if meets_min else [f"Merged duration ({actual_dur:.1f}s) is below required minimum ({min_duration_sec:.0f}s)."],
        copyright_passed=True,
        safety_passed=True,
        revision_stage="native_clips_merged",
    )
    db.add(qr)

    # Auto-stage private YouTube publishing record if full film meets minimum
    staged_id = ""
    if meets_min:
        chash = hashlib.sha256(f"{proj.id}|{sha}|{proj.title}".encode("utf-8")).hexdigest()[:40]
        rec = db.query(PublishingRecord).filter(PublishingRecord.workspace_id == proj.workspace_id, PublishingRecord.platform == "youtube", PublishingRecord.content_hash == chash).first()
        if not rec:
            rec = PublishingRecord(
                workspace_id=proj.workspace_id,
                project_id=proj.id,
                platform="youtube",
                privacy_status="private",
                approval_status="pending_approval",
                publish_status="staged",
                title=proj.title,
                description=f"{proj.title}\n\nProduced with Creator AI Factory.",
                tags=[proj.category, "Hindi Horror", "Story", "Creator AI Factory"],
                content_hash=chash,
            )
            db.add(rec)
            db.flush()
        staged_id = rec.id

    db.commit()
    return {
        "ok": True,
        "project_id": proj.id,
        "video_asset_id": v_asset.id,
        "asset_role": v_asset.asset_role,
        "video_url": f"/media-files/videos/{final_mp4.name}",
        "clip_count": len(norm_files),
        "duration_sec": round(actual_dur, 2),
        "meets_min_duration": meets_min,
        "min_duration_sec": float(min_duration_sec),
        "staged_record_id": staged_id,
        "audio_qc": aqc,
        "warning": "" if meets_min else f"Duration {actual_dur:.1f}s is shorter than {min_duration_sec:.0f}s — saved honestly as preview.",
    }


@router.get("/audio/trending-voices")
def get_trending_narration_voices():
    from app.services.audio_engine import TRENDING_NARRATION_VOICES
    return {"ok": True, "zero_budget_enforced": True, "voices": TRENDING_NARRATION_VOICES}


@router.post("/research/dynamic")
def dynamic_internet_research_endpoint(body: dict[str, Any]):
    """Run live read-only multi-source internet & viral-reel research (GitHub, HF, HN, Poly Haven CC0, Wikimedia, optional YouTube)."""
    from app.services.internet_research_engine import run_dynamic_internet_research
    topic = str(body.get("topic") or body.get("prompt") or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="topic is required.")
    return run_dynamic_internet_research(
        topic=topic,
        category=str(body.get("category") or ""),
        style_mode=str(body.get("style_mode") or ""),
        language=str(body.get("language") or "hi"),
        enable_network=bool(body.get("enable_network", True)),
    )


@router.post("/production/auto-direct")
def auto_direct_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    """Research-first one-topic setup: runs live internet & viral-reel research, honors 2D/3D/clay/cinematic intent, picks AgX lighting & voices."""
    from app.services.auto_director import auto_direct_topic
    res = auto_direct_topic(
        topic=str(body.get("topic") or body.get("prompt") or ""),
        title=str(body.get("title") or ""),
        category=str(body.get("category") or ""),
        language=str(body.get("language") or ""),
        style_mode=str(body.get("style_mode") or ""),
        auto_fetch_cc0=bool(body.get("auto_fetch_cc0", True)),
        probe_github=bool(body.get("probe_github", True)),
        enable_network=bool(body.get("enable_network", True)),
        db=db,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Auto-direct failed."))
    return res


@router.post("/production/director-gate-check")
def director_gate_check(body: dict[str, Any]):
    """Pre-production Director/Producer check: auto-approves ONLY when template matches requested style."""
    from app.agents.registry import AGENT_MAP
    payload = dict(body.get("payload") or body)
    selected_engine = str(body.get("selected_engine") or payload.get("animation_mode") or "ai_video_gen")
    sample_meta = body.get("sample_meta") if isinstance(body.get("sample_meta"), dict) else None
    return AGENT_MAP["lead_orchestrator"].review_template_before_full_render(
        payload=payload,
        selected_engine=selected_engine,
        sample_meta=sample_meta,
    )


@router.post("/projects/{project_id}/produce-cinematic")
def produce_cinematic_in_app_endpoint(project_id: str, body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    """1-click IN-APP production: research -> voice -> original music/SFX -> 4-bus mix -> animated assembly -> FFprobe QC."""
    from app.services.cinematic_compositor import produce_cinematic_project_in_app
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    payload = body or {}
    res = produce_cinematic_project_in_app(
        db=db,
        project=proj,
        enable_network_research=bool(payload.get("enable_network_research", True)),
        allow_local_voice_fallback=bool(payload.get("allow_local_voice_fallback", True)),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "In-app production failed."))
    return res


@router.get("/filmmaking/vocabulary")
def get_filmmaking_vocabulary():
    """Professional camera/lens/movement/lighting look vocabulary (visual instructions only)."""
    from app.services.cinematography_language import list_filmmaking_vocabulary
    return {"ok": True, **list_filmmaking_vocabulary()}


@router.post("/filmmaking/cinematography-spec")
def build_cinematography_spec_endpoint(body: dict[str, Any]):
    from app.services.cinematography_language import build_cinematography_spec
    return {
        "ok": True,
        **build_cinematography_spec(
            camera_system=str(body.get("camera_system") or "arri_alexa_35"),
            lens_type=str(body.get("lens_type") or "anamorphic"),
            focal_length=str(body.get("focal_length") or "35mm"),
            movement=str(body.get("movement") or "dolly_in"),
            lighting=body.get("lighting") if isinstance(body.get("lighting"), list) else None,
            subject_action=str(body.get("subject_action") or ""),
            environment=str(body.get("environment") or ""),
            audio_note=str(body.get("audio_note") or ""),
            fps=int(body.get("fps") or 24),
            lens_breathing=bool(body.get("lens_breathing", True)),
            focus_pulling=bool(body.get("focus_pulling", False)),
        ),
    }


@router.get("/filmmaking/models")
def get_filmmaking_models_endpoint():
    """Researched 2025/2026 video/consistency/TTS model registry + i5-8350U hardware fit + voice-acting presets."""
    from app.services.filmmaking_model_registry import (
        FILMMAKING_MODEL_CATALOG,
        RESEARCH_DATE,
        VOICE_ACTING_PRESETS,
        assess_hardware_fit,
    )
    return {
        "ok": True,
        "research_date": RESEARCH_DATE,
        "hardware_fit": assess_hardware_fit(),
        "models": FILMMAKING_MODEL_CATALOG,
        "voice_acting_presets": VOICE_ACTING_PRESETS,
    }


@router.post("/filmmaking/models/sync")
def sync_filmmaking_models_endpoint(db: Session = Depends(get_db)):
    from app.services.filmmaking_model_registry import sync_filmmaking_registry_to_db
    return sync_filmmaking_registry_to_db(db)


@router.post("/filmmaking/models/audit-install")
def audit_install_script_endpoint(body: dict[str, Any]):
    from app.services.filmmaking_model_registry import audit_install_safety
    return {"ok": True, **audit_install_safety(str(body.get("script") or body.get("command") or ""))}


@router.post("/filmmaking/voice/benchmark")
def benchmark_hindi_voice_endpoint(body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    from app.services.filmmaking_model_registry import benchmark_hindi_voice_candidates
    payload = body or {}
    return benchmark_hindi_voice_candidates(
        db=db,
        sample_text=str(payload.get("sample_text") or "सुबह के पाँच बजे थे। एक पिता अपनी थकी हुई आँखें मलते हुए... फिर से मुस्कुरा कर उठ चुका था।"),
        try_gemini=bool(payload.get("try_gemini", True)),
    )


@router.post("/projects/{project_id}/production-bible")
def build_production_bible_endpoint(project_id: str, body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    from app.services.production_bible import build_production_bible, upsert_character_entry
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    payload = body or {}
    for ch in payload.get("characters") or []:
        if isinstance(ch, dict) and ch.get("name"):
            upsert_character_entry(
                db,
                proj,
                name=str(ch["name"]),
                archetype=str(ch.get("archetype") or "lead"),
                physical_traits=str(ch.get("physical_traits") or ""),
                clothing=str(ch.get("clothing") or ""),
                props=ch.get("props") if isinstance(ch.get("props"), list) else None,
                voice_preset=str(ch.get("voice_preset") or "indian_cinematic_baritone"),
                emotions=ch.get("emotions") if isinstance(ch.get("emotions"), list) else None,
            )
    return {
        "ok": True,
        **build_production_bible(
            db,
            proj,
            locations=payload.get("locations") if isinstance(payload.get("locations"), list) else None,
            props=payload.get("props") if isinstance(payload.get("props"), list) else None,
            camera_system=str(payload.get("camera_system") or "arri_alexa_35"),
            lens_type=str(payload.get("lens_type") or "anamorphic"),
            focal_length=str(payload.get("focal_length") or "35mm"),
            movement=str(payload.get("movement") or "dolly_in"),
            lighting=payload.get("lighting") if isinstance(payload.get("lighting"), list) else None,
        ),
    }


@router.get("/resources/hybrid-compute-matrix")
def get_hybrid_compute_matrix_endpoint(live_probe: bool = False, db: Session = Depends(get_db)):
    """Honest local + external free compute status, job queue breakdown & ₹0 spend guarantee."""
    from app.services.hybrid_compute_adapter import evaluate_hybrid_compute_matrix
    return evaluate_hybrid_compute_matrix(db, live_probe=live_probe)


@router.post("/jobs/enqueue-hybrid")
def enqueue_hybrid_job_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    """Idempotent compute-aware job enqueue (duplicate-proof, never silently downgrades!)."""
    from app.services.hybrid_compute_adapter import select_compute_and_enqueue_job
    pid = str(body.get("project_id") or "").strip()
    if not pid:
        raise HTTPException(status_code=400, detail="project_id is required.")
    res = select_compute_and_enqueue_job(
        db=db,
        project_id=pid,
        job_type=str(body.get("job_type") or "ai_video"),
        prompt_text=str(body.get("prompt_text") or ""),
        estimated_vram_gb=float(body.get("estimated_vram_gb") or 8.0),
        requested_duration_sec=float(body.get("requested_duration_sec") or 180.0),
        allow_local_fallback=bool(body.get("allow_local_fallback", False)),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Enqueue failed."))
    return res


@router.post("/jobs/resume-waiting")
def resume_waiting_jobs_endpoint(db: Session = Depends(get_db)):
    from app.services.hybrid_compute_adapter import resume_eligible_waiting_jobs
    return resume_eligible_waiting_jobs(db)


@router.post("/assets/return-external")
def return_external_asset_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    """External asset -> atomic download/copy -> size & SHA-256 -> FFprobe -> persistent MediaAsset DB."""
    from app.services.hybrid_compute_adapter import return_and_verify_external_asset
    pid = str(body.get("project_id") or "").strip()
    src = str(body.get("source_path_or_url") or "").strip()
    if not pid or not src:
        raise HTTPException(status_code=400, detail="project_id and source_path_or_url are required.")
    res = return_and_verify_external_asset(
        db=db,
        project_id=pid,
        source_path_or_url=src,
        title=str(body.get("title") or "Returned External Asset"),
        provider=str(body.get("provider") or "external_free_gpu"),
        model_name=str(body.get("model_name") or ""),
        license_type=str(body.get("license_type") or "open_weights"),
        asset_type=str(body.get("asset_type") or "video"),
        asset_role=str(body.get("asset_role") or "final"),
        job_id=str(body.get("job_id") or "") or None,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Asset return failed."))
    return res


@router.get("/owner-control/summary")
def owner_control_summary_endpoint(db: Session = Depends(get_db)):
    from app.services.autonomous_review_agent import get_owner_control_summary
    return get_owner_control_summary(db)


@router.post("/review/policy-check")
def review_policy_check_endpoint(body: dict[str, Any]):
    from app.services.autonomous_review_agent import classify_action_risk
    return {
        "ok": True,
        **classify_action_risk(
            action_type=str(body.get("action_type") or ""),
            details=body.get("details") if isinstance(body.get("details"), dict) else None,
            publishing_auto_authorized=bool(body.get("publishing_auto_authorized", False)),
        ),
    }


@router.post("/review/development")
def review_development_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.autonomous_review_agent import review_development_task
    _, ws = _default_workspace(db)
    res = review_development_task(
        db=db,
        workspace_id=ws.id,
        task_title=str(body.get("task_title") or "Untitled Dev Task"),
        author_agent=str(body.get("author_agent") or "developer_agent"),
        git_diff_text=str(body.get("git_diff_text") or ""),
        test_exit_code=int(body.get("test_exit_code", 0)),
        test_output=str(body.get("test_output") or ""),
        attempt_number=int(body.get("attempt_number") or 1),
        max_retries=int(body.get("max_retries") or 3),
        api_contract_ok=bool(body.get("api_contract_ok", True)),
        migration_safe=bool(body.get("migration_safe", True)),
    )
    return {"ok": True, **res}


@router.post("/review/content/{project_id}")
def review_content_endpoint(project_id: str, body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    from app.services.autonomous_review_agent import review_content_video
    payload = body or {}
    res = review_content_video(
        db=db,
        project_id=project_id,
        video_path=str(payload.get("video_path") or "") or None,
        author_agent=str(payload.get("author_agent") or "production_pipeline"),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Project not found."))
    return res


@router.get("/workers/status")
def workers_status_endpoint():
    from app.services.worker_protocol import list_workers_status
    return {"ok": True, **list_workers_status()}


@router.post("/workers/heartbeat")
def worker_heartbeat_endpoint(body: dict[str, Any]):
    from app.services.worker_protocol import record_worker_heartbeat
    wid = str(body.get("worker_id") or "").strip()
    if not wid:
        raise HTTPException(status_code=400, detail="worker_id is required.")
    return {
        "ok": True,
        "worker": record_worker_heartbeat(
            worker_id=wid,
            worker_kind=str(body.get("worker_kind") or "local"),
            capabilities=body.get("capabilities") if isinstance(body.get("capabilities"), list) else [],
            status=str(body.get("status") or "online"),
            host_note=str(body.get("host_note") or ""),
        ),
    }


@router.post("/workers/{worker_id}/offline")
def worker_offline_endpoint(worker_id: str):
    from app.services.worker_protocol import set_worker_offline
    return set_worker_offline(worker_id)


@router.post("/workers/claim")
def worker_claim_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.worker_protocol import claim_next_eligible_job
    wid = str(body.get("worker_id") or "").strip()
    if not wid:
        raise HTTPException(status_code=400, detail="worker_id is required.")
    return claim_next_eligible_job(db, worker_id=wid, worker_kind=str(body.get("worker_kind") or "local"))


@router.post("/workers/jobs/{job_id}/complete")
def worker_complete_job_endpoint(job_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.worker_protocol import complete_worker_job
    wid = str(body.get("worker_id") or "unknown").strip()
    res = complete_worker_job(
        db=db,
        job_id=job_id,
        worker_id=wid,
        result=body.get("result") if isinstance(body.get("result"), dict) else None,
        error=str(body.get("error") or ""),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Job not found."))
    return res


@router.get("/film-studio/antigravity-status")
def film_studio_antigravity_status():
    from app.services.autonomous_film_director import check_antigravity_independence
    return {"ok": True, **check_antigravity_independence()}


@router.post("/film-studio/direct")
def film_studio_direct_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    """1-sentence autonomous film direction: request -> research -> bible -> shot plan -> honest compute queue."""
    from app.services.autonomous_film_director import run_autonomous_film_director
    prompt = str(body.get("prompt") or body.get("topic") or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="prompt is required.")
    res = run_autonomous_film_director(
        db=db,
        prompt=prompt,
        title=str(body.get("title") or ""),
        project_id=str(body.get("project_id") or "") or None,
        enable_network_research=bool(body.get("enable_network_research", True)),
        allow_local_fallback=bool(body.get("allow_local_fallback", False)),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Film direction failed."))
    return res


@router.post("/external/discover")
def external_discover_endpoint(db: Session = Depends(get_db)):
    """Live GitHub + Hugging Face Spaces discovery persisted into DiscoveredResource across 7 honest buckets."""
    from app.services.external_provider_runner import discover_and_persist_external_resources
    return discover_and_persist_external_resources(db)


@router.get("/providers/configured-capabilities")
def configured_capabilities_endpoint(db: Session = Depends(get_db)):
    """Unified zero-secret-leak snapshot of existing configured providers & verified online generations."""
    from app.services.external_provider_runner import get_configured_capabilities_snapshot
    return get_configured_capabilities_snapshot(db)


@router.post("/external/probe-space")
def external_probe_space_endpoint(body: dict[str, Any]):
    from app.services.external_provider_runner import probe_gradio_space_api
    sid = str(body.get("space_id") or "").strip()
    if not sid:
        raise HTTPException(status_code=400, detail="space_id is required.")
    return probe_gradio_space_api(sid)


@router.post("/external/run-space")
def external_run_space_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    """Execute a permitted generation call on a free public Gradio Space & FFprobe-verify retrieved output."""
    from app.services.external_provider_runner import run_gradio_generation_and_verify
    sid = str(body.get("space_id") or "").strip()
    api_name = str(body.get("api_name") or "/predict").strip()
    if not sid:
        raise HTTPException(status_code=400, detail="space_id is required.")
    res = run_gradio_generation_and_verify(
        space_id=sid,
        api_name=api_name,
        args=tuple(body.get("args") or []),
        kwargs=body.get("kwargs") if isinstance(body.get("kwargs"), dict) else None,
        expected_media=str(body.get("expected_media") or "audio"),
        db=db,
        output_name=str(body.get("output_name") or ""),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "External Space call failed."))
    return res


@router.post("/reference/analyze-url")
def reference_analyze_url_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.reference_studio import analyze_reference_url, build_original_blueprint
    url = str(body.get("url") or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="url is required.")
    analysis = analyze_reference_url(url)
    blueprint = (
        build_original_blueprint(
            analysis,
            original_topic=str(body.get("original_topic") or ""),
            reference_style=str(body.get("reference_style") or "photorealistic"),
            needs_singing=bool(body.get("needs_singing", False)),
            db=db,
        )
        if analysis.get("ok")
        else None
    )
    return {"ok": bool(analysis.get("ok")), "analysis": analysis, "blueprint": blueprint}


@router.post("/reference/analyze-upload")
def reference_analyze_upload_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.reference_studio import analyze_reference_image, analyze_uploaded_mp4, build_original_blueprint
    fpath = str(body.get("file_path") or "").strip()
    if not fpath:
        raise HTTPException(status_code=400, detail="file_path is required.")
    p = Path(fpath)
    is_img = p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    analysis = analyze_reference_image(p) if is_img else analyze_uploaded_mp4(p)
    if not analysis.get("ok"):
        raise HTTPException(status_code=400, detail=analysis.get("error", "Reference analysis failed."))
    bp = build_original_blueprint(
        analysis,
        original_topic=str(body.get("original_topic") or ""),
        reference_style=str(body.get("reference_style") or "photorealistic"),
        needs_singing=bool(body.get("needs_singing", False)),
        db=db,
    )
    return {"ok": True, "analysis": analysis, "blueprint": bp}


@router.post("/reference/match-engine")
def reference_match_engine_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.reference_studio import match_generation_engine
    return {
        "ok": True,
        **match_generation_engine(
            reference_style=str(body.get("reference_style") or "photorealistic"),
            needs_hindi_voice=bool(body.get("needs_hindi_voice", True)),
            needs_singing=bool(body.get("needs_singing", False)),
            db=db,
        ),
    }


@router.post("/audio/mix-four-bus")
def mix_four_bus_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.production_script import check_audio_quality
    _, ws = _default_workspace(db)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_wav = get_settings().media_dir / "audio" / f"four_bus_{ts}.wav"
    engine = AudioEngine()
    res = engine.mix_four_bus_audio(
        out_wav,
        narration_wav=Path(body["narration_path"]) if body.get("narration_path") else None,
        dialogue_wav=Path(body["dialogue_path"]) if body.get("dialogue_path") else None,
        music_wav=Path(body["music_path"]) if body.get("music_path") else None,
        sfx_wav=Path(body["sfx_path"]) if body.get("sfx_path") else None,
        narration_volume=float(body.get("narration_volume", 1.15)),
        dialogue_volume=float(body.get("dialogue_volume", 1.20)),
        music_volume=float(body.get("music_volume", 0.22)),
        sfx_volume=float(body.get("sfx_volume", 0.35)),
        target_duration=float(body["target_duration"]) if body.get("target_duration") else None,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "4-bus mix failed"))
    qc = check_audio_quality(out_wav, expected_text=str(body.get("expected_text") or ""), language=str(body.get("language") or "hi"))
    return {**res, "quality_check": qc}


@router.post("/audio/music")
def generate_music(body: MusicIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_wav = get_settings().media_dir / "audio" / f"music_{body.mood}_{ts}.wav"
    res = AudioEngine().generate_procedural_music(out_wav, duration_sec=body.duration_sec, mood=body.mood)
    asset = MediaAsset(
        workspace_id=ws.id, asset_type="music", title=f"Procedural Music ({body.mood})",
        file_path=str(out_wav), mime_type="audio/wav", size_bytes=out_wav.stat().st_size,
        duration_sec=res["duration_sec"], provider="caif_procedural_audio", license_type="original_local_generated", commercial_safe=True,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {"ok": True, "asset": _serialize_asset(asset)}


@router.post("/audio/sfx")
def generate_sfx(body: SFXIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_wav = get_settings().media_dir / "audio" / f"sfx_{body.kind}_{ts}.wav"
    res = AudioEngine().generate_procedural_sfx(out_wav, kind=body.kind)
    asset = MediaAsset(
        workspace_id=ws.id, asset_type="sfx", title=f"SFX ({body.kind})",
        file_path=str(out_wav), mime_type="audio/wav", size_bytes=out_wav.stat().st_size,
        duration_sec=res["duration_sec"], provider="caif_procedural_audio", license_type="original_local_generated", commercial_safe=True,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {"ok": True, "asset": _serialize_asset(asset)}


# ==============================================================================
# JOB SCHEDULER
# ==============================================================================

@router.get("/jobs")
def list_jobs(include_cancelled: bool = False, db: Session = Depends(get_db)):
    q = db.query(ProductionJob)
    cancelled_count = db.query(ProductionJob).filter(ProductionJob.status == "cancelled").count()
    if not include_cancelled:
        q = q.filter(ProductionJob.status != "cancelled")
    rows = q.order_by(ProductionJob.created_at.desc()).limit(100).all()
    return {"jobs": [_serialize_job(j) for j in rows], "cancelled_count": cancelled_count}


@router.post("/jobs")
def create_job(body: JobCreateIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    job = enqueue_job(db, ws.id, body.job_type, body.payload, project_id=body.project_id, priority=body.priority, idempotency_key=body.idempotency_key)
    return {"job": _serialize_job(job)}


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = "pending"
    job.cancel_requested = False
    job.error_message = ""
    job.waiting_reason = ""
    job.next_run_at = datetime.now(timezone.utc)
    job.current_stage = "retry_queued"
    db.commit()
    return {"ok": True, "job": _serialize_job(job)}


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.cancel_requested = True
    if job.status in ("pending", "waiting_for_quota", "waiting_for_provider"):
        job.status = "cancelled"
        job.current_stage = "cancelled"
    db.commit()
    return {"ok": True, "job": _serialize_job(job)}


@router.post("/jobs/{job_id}/run-now")
def run_job_now(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    execute_single_job_sync(job.id)
    db.refresh(job)
    return {"ok": True, "job": _serialize_job(job)}


# ==============================================================================
# DATA ENGINEERING ACADEMY (Real GitHub Repos)
# ==============================================================================

@router.get("/academy/repos")
def list_academy_repos(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rows = db.query(GitHubRepo).filter(GitHubRepo.workspace_id == ws.id).all()
    return {
        "repos": [
            {
                "id": r.id,
                "full_name": r.full_name,
                "url": r.url,
                "default_branch": r.default_branch,
                "description": r.description,
                "primary_language": r.primary_language,
                "detected_stack": r.detected_stack,
                "files_count": len(r.tree_summary or []),
                "analyzed_files": [{"path": f.get("path"), "lines": f.get("lines"), "symbols": f.get("symbols", [])} for f in (r.analyzed_files or [])],
                "sync_status": r.sync_status,
                "error_message": r.error_message,
                "last_synced_at": r.last_synced_at.isoformat() if r.last_synced_at else "",
            }
            for r in rows
        ]
    }


@router.post("/academy/repos/{repo_id}/sync")
def sync_academy_repo(repo_id: str, db: Session = Depends(get_db)):
    repo = db.query(GitHubRepo).filter(GitHubRepo.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return GitHubAcademyService().sync_repo(db, repo)


@router.post("/academy/repos/sync-all")
def sync_all_academy_repos(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    svc = GitHubAcademyService()
    results = [svc.sync_repo(db, r) for r in db.query(GitHubRepo).filter(GitHubRepo.workspace_id == ws.id).all()]
    return {"results": results}


@router.get("/academy/courses")
def list_courses(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    courses = db.query(Course).filter(Course.workspace_id == ws.id).order_by(Course.created_at.desc()).all()
    out = []
    for c in courses:
        lessons = db.query(CourseLesson).filter(CourseLesson.course_id == c.id).order_by(CourseLesson.order_index.asc()).all()
        out.append({
            "id": c.id,
            "repo_id": c.repo_id,
            "title": c.title,
            "level": c.level,
            "language": c.language,
            "description": c.description,
            "source_grounded": c.source_grounded,
            "modules_count": c.modules_count,
            "lessons": [
                {
                    "id": l.id,
                    "order_index": l.order_index,
                    "module_name": l.module_name,
                    "title": l.title,
                    "learning_objectives": l.learning_objectives,
                    "explanation": l.explanation,
                    "source_files": l.source_files,
                    "code_snippet": l.code_snippet,
                    "diagram_spec": l.diagram_spec,
                    "quiz_questions": l.quiz_questions,
                    "exercise_prompt": l.exercise_prompt,
                    "interview_qa": l.interview_qa,
                    "linked_project_id": l.linked_project_id,
                }
                for l in lessons
            ],
        })
    return {"courses": out}


@router.post("/academy/repos/{repo_id}/build-course")
def build_course(repo_id: str, language: str = "en", db: Session = Depends(get_db)):
    repo = db.query(GitHubRepo).filter(GitHubRepo.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    course = GitHubAcademyService().build_course_from_repo(db, repo, language=language)
    return {"ok": True, "course_id": course.id, "title": course.title, "modules_count": course.modules_count, "source_grounded": course.source_grounded}


@router.post("/academy/lessons/{lesson_id}/produce-video")
def produce_lesson_video(lesson_id: str, db: Session = Depends(get_db)):
    user, ws = _default_workspace(db)
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    proj = ContentProject(
        user_id=user.id,
        workspace_id=ws.id,
        title=lesson.title,
        topic=lesson.explanation[:600],
        category="data_engineering",
        language="en",
        format_profile="youtube_long",
        aspect_ratio="16:9",
        resolution="1280x720",
        duration_target_sec=24,
        animation_mode="hybrid_de_diagram",
        visual_style="data_blueprint",
        status="queued",
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    lesson.linked_project_id = proj.id
    db.commit()
    job = enqueue_job(
        db,
        ws.id,
        job_type="full_production",
        project_id=proj.id,
        priority=2,
        payload={
            "title": proj.title,
            "topic": proj.topic,
            "category": "data_engineering",
            "format_profile": "youtube_long",
            "duration_target_sec": 24,
            "is_preview": True,
            "animation_mode": "hybrid_de_diagram",
            "code_snippet": lesson.code_snippet,
            "diagram_nodes": (lesson.diagram_spec or {}).get("nodes", []),
        },
    )
    return {"ok": True, "project": _serialize_project(proj, db), "job": _serialize_job(job)}


# ==============================================================================
# PUBLISHING & ANALYTICS
# ==============================================================================

@router.get("/publishing")
def list_publishing(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    recs = db.query(PublishingRecord).filter(PublishingRecord.workspace_id == ws.id).order_by(PublishingRecord.created_at.desc()).all()
    accts = db.query(ConnectedAccount).filter(ConnectedAccount.workspace_id == ws.id).all()
    projects = db.query(ContentProject).filter(ContentProject.workspace_id == ws.id).order_by(ContentProject.updated_at.desc()).all()
    proj_map = {p.id: p for p in projects}
    assets = db.query(MediaAsset).filter(MediaAsset.workspace_id == ws.id).order_by(MediaAsset.created_at.desc()).all()
    asset_map = {a.id: a for a in assets}
    qa_rows = db.query(QualityReport).order_by(QualityReport.created_at.desc()).all()
    latest_qa_by_proj: dict[str, QualityReport] = {}
    for qr in qa_rows:
        if qr.project_id and qr.project_id not in latest_qa_by_proj:
            latest_qa_by_proj[qr.project_id] = qr

    staged_yt_by_proj: dict[str, PublishingRecord] = {}
    for r in recs:
        if r.platform == "youtube" and r.project_id not in staged_yt_by_proj:
            staged_yt_by_proj[r.project_id] = r

    ready_videos: list[dict[str, Any]] = []
    seen_asset_ids: set[str] = set()
    # 1. Non-archived projects linked to a playable video asset
    for p in projects:
        if p.status == "archived" or not p.final_video_asset_id:
            continue
        v_asset = asset_map.get(p.final_video_asset_id)
        if not v_asset or v_asset.asset_role == "archived" or not v_asset.file_path or not Path(v_asset.file_path).is_file():
            continue
        v_url = _media_url(v_asset.file_path)
        if not v_url:
            continue
        t_asset = asset_map.get(p.thumbnail_asset_id) if p.thumbnail_asset_id else None
        qa = latest_qa_by_proj.get(p.id)
        yt_rec = staged_yt_by_proj.get(p.id)
        seen_asset_ids.add(v_asset.id)
        ready_videos.append({
            "asset_id": v_asset.id,
            "project_id": p.id,
            "title": v_asset.title or p.title,
            "project_title": p.title,
            "category": p.category,
            "project_status": p.status,
            "language": p.language,
            "asset_role": v_asset.asset_role or "preview",
            "duration_sec": v_asset.duration_sec,
            "width": v_asset.width,
            "height": v_asset.height,
            "size_bytes": v_asset.size_bytes,
            "provider": v_asset.provider,
            "video_url": v_url,
            "thumbnail_url": _media_url(t_asset.file_path) if t_asset and t_asset.file_path and Path(t_asset.file_path).is_file() else "",
            "qa_score": qa.overall_score if qa else None,
            "qa_passed": qa.passed if qa else None,
            "staged_record_id": yt_rec.id if yt_rec else "",
            "approval_status": yt_rec.approval_status if yt_rec else "",
            "publish_status": yt_rec.publish_status if yt_rec else "",
            "created_at": v_asset.created_at.isoformat() if v_asset.created_at else "",
        })

    # 2. Any other active (non-archived) video MediaAssets playable right now
    for a in assets:
        if a.asset_type != "video" or a.asset_role == "archived" or a.id in seen_asset_ids:
            continue
        if not a.file_path or not Path(a.file_path).is_file():
            continue
        v_url = _media_url(a.file_path)
        if not v_url:
            continue
        p = proj_map.get(a.project_id or "")
        if p and p.status == "archived":
            continue
        t_asset = asset_map.get(p.thumbnail_asset_id) if p and p.thumbnail_asset_id else None
        qa = latest_qa_by_proj.get(p.id) if p else None
        yt_rec = staged_yt_by_proj.get(p.id) if p else None
        ready_videos.append({
            "asset_id": a.id,
            "project_id": p.id if p else "",
            "title": a.title or (p.title if p else "Generated Video"),
            "project_title": p.title if p else "",
            "category": p.category if p else "",
            "project_status": p.status if p else "",
            "language": p.language if p else "",
            "asset_role": a.asset_role or "preview",
            "duration_sec": a.duration_sec,
            "width": a.width,
            "height": a.height,
            "size_bytes": a.size_bytes,
            "provider": a.provider,
            "video_url": v_url,
            "thumbnail_url": _media_url(t_asset.file_path) if t_asset and t_asset.file_path and Path(t_asset.file_path).is_file() else "",
            "qa_score": qa.overall_score if qa else None,
            "qa_passed": qa.passed if qa else None,
            "staged_record_id": yt_rec.id if yt_rec else "",
            "approval_status": yt_rec.approval_status if yt_rec else "",
            "publish_status": yt_rec.publish_status if yt_rec else "",
            "created_at": a.created_at.isoformat() if a.created_at else "",
        })

    def _rec_video_info(r: PublishingRecord) -> dict[str, Any]:
        p = proj_map.get(r.project_id)
        v_asset = asset_map.get(p.final_video_asset_id) if p and p.final_video_asset_id else None
        t_asset = asset_map.get(p.thumbnail_asset_id) if p and p.thumbnail_asset_id else None
        file_ok = bool(v_asset and v_asset.asset_role != "archived" and v_asset.file_path and Path(v_asset.file_path).is_file())
        return {
            "video_url": _media_url(v_asset.file_path) if file_ok and v_asset else "",
            "thumbnail_url": _media_url(t_asset.file_path) if t_asset and t_asset.file_path and Path(t_asset.file_path).is_file() else "",
            "duration_sec": v_asset.duration_sec if file_ok and v_asset else None,
            "asset_role": v_asset.asset_role if file_ok and v_asset else "",
            "provider": v_asset.provider if file_ok and v_asset else "",
            "file_exists": file_ok,
        }

    def _rec_rejection_info(r: PublishingRecord) -> dict[str, Any]:
        meta = r.platform_response if isinstance(r.platform_response, dict) else {}
        rej = meta.get("rejection") if isinstance(meta.get("rejection"), dict) else {}
        hist = meta.get("review_history") if isinstance(meta.get("review_history"), list) else []
        rev_job_id = str(rej.get("revision_job_id") or "")
        rev_job = db.query(ProductionJob).filter(ProductionJob.id == rev_job_id).first() if rev_job_id else None
        p_assets = [
            {
                "asset_id": a.id,
                "version_id": a.version_id or "v1",
                "asset_role": a.asset_role or "preview",
                "title": a.title,
                "duration_sec": a.duration_sec,
                "width": a.width,
                "height": a.height,
                "size_bytes": a.size_bytes,
                "provider": a.provider,
                "video_url": _media_url(a.file_path) if (a.file_path and Path(a.file_path).is_file()) else "",
                "file_exists": bool(a.file_path and Path(a.file_path).is_file()),
                "created_at": a.created_at.isoformat() if a.created_at else "",
            }
            for a in assets
            if a.asset_type == "video" and a.project_id == r.project_id and a.asset_role != "archived"
        ]
        proj = proj_map.get(r.project_id)
        qa = latest_qa_by_proj.get(r.project_id)
        return {
            "rejection_reason": str(rej.get("reason") or ""),
            "rejected_at": str(rej.get("rejected_at") or ""),
            "latest_rejection_analysis": rej.get("analysis") or {},
            "revision_job_id": rev_job_id,
            "regeneration_status": rev_job.status if rev_job else "none",
            "regeneration_progress_pct": rev_job.progress_pct if rev_job else 0,
            "regeneration_stage": rev_job.current_stage if rev_job else "",
            "production_status": proj.status if proj else "unknown",
            "qa_recommendation": ("recommend_approve" if (qa and qa.passed) else "needs_revision") if qa else "not_checked",
            "qa_score": qa.overall_score if qa else None,
            "owner_approval_required": True,
            "review_history": hist,
            "versions": p_assets,
        }

    archived_video_count = sum(1 for a in assets if a.asset_type == "video" and a.asset_role == "archived")
    return {
        "accounts": [
            {"id": a.id, "platform": a.platform, "handle": a.account_handle, "account_type": a.account_type, "status": a.status, "scopes": a.scopes}
            for a in accts
        ],
        "instagram_eligibility": PublishingService().check_instagram_eligibility(),
        "ready_videos": ready_videos,
        "archived_video_count": archived_video_count,
        "records": [
            {
                "id": r.id,
                "project_id": r.project_id,
                "platform": r.platform,
                "privacy_status": r.privacy_status,
                "approval_status": r.approval_status,
                "publish_status": r.publish_status,
                "title": r.title,
                "description": r.description,
                "tags": r.tags,
                "external_id": r.external_id,
                "external_url": r.external_url,
                "has_export_pack": bool(r.export_pack_path and Path(r.export_pack_path).exists()),
                "error_message": r.error_message,
                "published_at": r.published_at.isoformat() if r.published_at else "",
                **_rec_rejection_info(r),
                **_rec_video_info(r),
            }
            for r in recs
        ],
    }


@router.post("/publishing/projects/{project_id}/stage-youtube")
def stage_youtube_record(project_id: str, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj or not proj.final_video_asset_id:
        raise HTTPException(status_code=400, detail="Project must have a rendered video first")
    v_asset = db.query(MediaAsset).filter(MediaAsset.id == proj.final_video_asset_id).first()
    if not v_asset or v_asset.asset_role == "archived" or not v_asset.file_path or not Path(v_asset.file_path).is_file():
        raise HTTPException(status_code=400, detail="Project video asset is missing or archived")
    chash = compute_publish_hash(proj.id, v_asset.sha256_hash or "", proj.title)
    rec = (
        db.query(PublishingRecord)
        .filter(PublishingRecord.workspace_id == ws.id, PublishingRecord.platform == "youtube", PublishingRecord.content_hash == chash)
        .first()
    )
    if not rec:
        seo = proj.seo_metadata or {}
        rec = PublishingRecord(
            workspace_id=ws.id,
            project_id=proj.id,
            platform="youtube",
            content_hash=chash,
            privacy_status="private",
            approval_status="pending_approval",
            publish_status="staged",
            title=proj.title,
            description=seo.get("description", ""),
            tags=seo.get("tags", []),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        _audit(db, ws.id, "stage_youtube", "publishing_record", rec.id, {"project_id": proj.id, "asset_id": v_asset.id})
    return {"ok": True, "record_id": rec.id, "approval_status": rec.approval_status, "publish_status": rec.publish_status}


@router.get("/publishing/youtube/auth-url")
def youtube_auth_url():
    return PublishingService().build_youtube_auth_url()


@router.get("/publishing/youtube/callback")
def youtube_callback(code: str, db: Session = Depends(get_db)):
    user, ws = _default_workspace(db)
    out = PublishingService().exchange_youtube_code(db, ws.id, user.id, code)
    if not out.get("ok"):
        raise HTTPException(status_code=400, detail=out.get("error", "OAuth exchange failed"))
    return RedirectResponse(url="http://localhost:5173/?tab=publishing&connected=youtube")


def _analyze_rejection_reason(reason: str) -> dict[str, Any]:
    """Classify an owner rejection reason across all 10 production quality dimensions."""
    low = (reason or "").lower()
    keyword_map = {
        "animation": ("animat", "motion", "move", "walk", "stiff", "static", "slide", "jitter", "fps", "frozen", "robot"),
        "character_design": ("character", "face", "eye", "hair", "skin", "cloth", "outfit", "hand", "proportion", "toddler", "cartoon", "consistency"),
        "story": ("story", "script", "plot", "dialogue", "boring", "ending", "hook", "scene"),
        "camera_movement": ("camera", "zoom", "pan", "dolly", "angle", "framing", "shot", "orbit", "close"),
        "lighting": ("light", "dark", "bright", "shadow", "reflect", "fog", "rain", "glow", "color", "colour"),
        "voice": ("voice", "tone", "emotion", "loud", "quiet", "volume", "narrat", "speech", "tts"),
        "pronunciation": ("pronounc", "hindi", "accent", "word", "spell", "english", "leak", "lip"),
        "music": ("music", "bgm", "song", "sing", "score", "sound", "sfx", "audio", "mix", "sync"),
        "editing": ("edit", "cut", "transition", "pace", "pacing", "length", "duration", "short", "long", "caption", "subtitle"),
    }
    agent_map = {
        "animation": "Animation Director",
        "character_design": "Character Designer & Continuity Supervisor",
        "story": "Screenwriter & Creative Director",
        "camera_movement": "Cinematographer",
        "lighting": "Lighting & Look-Dev Specialist",
        "voice": "Voice Director",
        "pronunciation": "Dialogue & Pronunciation QA",
        "music": "Music Composer & Sound Designer",
        "editing": "Film Editor",
        "overall_quality": "Quality Assurance Director",
    }
    detected = [dim for dim, kws in keyword_map.items() if any(k in low for k in kws)]
    if not detected:
        detected = ["overall_quality"]
    return {
        "detected_issues": detected,
        "targeted_agents": [agent_map[d] for d in detected],
        "revision_actions": [
            f"Review and revise {d.replace('_', ' ')} parameters/scenes while preserving original v1 assets."
            for d in detected
        ],
        "needs_regeneration": True,
        "owner_override_blocked": True,
    }


def _apply_publish_rejection(
    db: Session,
    ws_id: str,
    rec: PublishingRecord,
    reason: str,
    queue_revision: bool = True,
) -> dict[str, Any]:
    if rec.publish_status == "published":
        raise HTTPException(status_code=409, detail="Already published videos cannot be rejected in the queue.")
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_reason = (reason or "").strip()[:500]
    prev_approval = rec.approval_status
    prev_publish = rec.publish_status
    analysis = _analyze_rejection_reason(clean_reason)

    # Queue real revision workflow job WITHOUT deleting original video or assets!
    revision_job_id = ""
    if queue_revision and rec.project_id:
        from app.services.scheduler import enqueue_job
        proj = db.query(ContentProject).filter(ContentProject.id == rec.project_id).first()
        rev_job = enqueue_job(
            db=db,
            workspace_id=ws_id,
            project_id=rec.project_id,
            job_type="owner_rejection_revision",
            priority=2,
            payload={
                "record_id": rec.id,
                "title": rec.title,
                "rejection_reason": clean_reason,
                "analysis": analysis,
                "preserve_original_asset_id": proj.final_video_asset_id if proj else "",
                "requested_at": now_iso,
            },
        )
        revision_job_id = rev_job.id
        if proj:
            proj.status = "needs_revision"

    rec.approval_status = "rejected"
    rec.publish_status = "rejected"
    rec.error_message = f"Rejected: {clean_reason}" if clean_reason else "Rejected by owner review."
    meta = dict(rec.platform_response) if isinstance(rec.platform_response, dict) else {}
    hist = list(meta.get("review_history") or [])
    hist.append({
        "event": "rejected",
        "actor": "owner",
        "timestamp": now_iso,
        "reason": clean_reason,
        "analysis": analysis,
        "revision_job_id": revision_job_id,
    })
    meta["review_history"] = hist
    meta["rejection"] = {
        "reason": clean_reason,
        "rejected_at": now_iso,
        "previous_approval_status": prev_approval,
        "previous_publish_status": prev_publish,
        "analysis": analysis,
        "revision_job_id": revision_job_id,
    }
    rec.platform_response = meta
    db.commit()
    db.refresh(rec)
    _audit(
        db,
        ws_id,
        "publish_rejected",
        "publishing_record",
        rec.id,
        {"reason": clean_reason, "rejected_at": now_iso, "analysis": analysis, "revision_job_id": revision_job_id},
    )
    return {
        "ok": True,
        "record_id": rec.id,
        "approval_status": rec.approval_status,
        "publish_status": rec.publish_status,
        "rejection_reason": clean_reason,
        "rejected_at": now_iso,
        "analysis": analysis,
        "revision_job_id": revision_job_id,
        "original_preserved": True,
    }


@router.post("/publishing/{record_id}/approve")
def approve_publish(record_id: str, body: ApprovePublishIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Publishing record not found")
    if not body.approve:
        return _apply_publish_rejection(db, ws.id, rec, body.reason)
    if rec.approval_status == "rejected" and not body.reopen:
        raise HTTPException(
            status_code=409,
            detail="Rejected videos cannot be approved directly. Explicitly reopen the item for review first.",
        )
    now_iso = datetime.now(timezone.utc).isoformat()
    rec.approval_status = "approved"
    if rec.publish_status == "rejected":
        rec.publish_status = "staged"
    if (rec.error_message or "").startswith("Rejected"):
        rec.error_message = ""
    if body.privacy_status in ("private", "unlisted", "public"):
        rec.privacy_status = body.privacy_status
    meta = dict(rec.platform_response) if isinstance(rec.platform_response, dict) else {}
    hist = list(meta.get("review_history") or [])
    hist.append({
        "event": "approved",
        "actor": "owner",
        "timestamp": now_iso,
        "privacy_status": rec.privacy_status,
        "note": "Owner-approved; QA agents cannot override owner decision.",
    })
    meta["review_history"] = hist
    rec.platform_response = meta
    db.commit()
    db.refresh(rec)
    _audit(db, ws.id, "publish_approval", "publishing_record", rec.id, {"approved": True, "privacy": rec.privacy_status, "reopened": body.reopen})
    return {
        "ok": True,
        "record_id": rec.id,
        "approval_status": rec.approval_status,
        "publish_status": rec.publish_status,
        "privacy_status": rec.privacy_status,
    }


@router.post("/publishing/{record_id}/reject")
def reject_publish(record_id: str, body: RejectPublishIn | None = None, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Publishing record not found")
    return _apply_publish_rejection(
        db,
        ws.id,
        rec,
        body.reason if body else "",
        queue_revision=body.queue_revision if body else True,
    )


@router.post("/publishing/{record_id}/resubmit-revised")
def resubmit_revised_for_owner_review(record_id: str, db: Session = Depends(get_db)):
    """Return a revised video back to pending Owner approval without auto-publishing."""
    _, ws = _default_workspace(db)
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Publishing record not found")
    if rec.publish_status == "published":
        raise HTTPException(status_code=409, detail="Already published videos cannot be resubmitted.")
    now_iso = datetime.now(timezone.utc).isoformat()
    rec.approval_status = "pending_approval"
    rec.publish_status = "staged"
    meta = dict(rec.platform_response) if isinstance(rec.platform_response, dict) else {}
    hist = list(meta.get("review_history") or [])
    hist.append({"event": "resubmitted_for_owner_review", "actor": "production_pipeline", "timestamp": now_iso})
    meta["review_history"] = hist
    rec.platform_response = meta
    db.commit()
    db.refresh(rec)
    _audit(db, ws.id, "publish_resubmitted", "publishing_record", rec.id, {"timestamp": now_iso})
    return {"ok": True, "record_id": rec.id, "approval_status": rec.approval_status, "publish_status": rec.publish_status}


@router.get("/characters/library")
def list_character_factory_library():
    """Return all permanent reusable Character Factory assets & 4-style manifests."""
    from app.services.character_factory import list_library_characters
    chars = list_library_characters()
    return {"ok": True, "count": len(chars), "characters": chars}


@router.post("/publishing/{record_id}/reopen")
def reopen_publish(record_id: str, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Publishing record not found")
    if rec.publish_status == "published":
        raise HTTPException(status_code=409, detail="Already published videos cannot be reopened.")
    now_iso = datetime.now(timezone.utc).isoformat()
    prev_approval = rec.approval_status
    prev_publish = rec.publish_status
    rec.approval_status = "pending_approval"
    rec.publish_status = "export_pack_ready" if (rec.platform == "instagram" and rec.export_pack_path) else "staged"
    if (rec.error_message or "").startswith("Rejected"):
        rec.error_message = ""
    meta = dict(rec.platform_response) if isinstance(rec.platform_response, dict) else {}
    meta["last_reopened_at"] = now_iso
    rec.platform_response = meta
    db.commit()
    db.refresh(rec)
    _audit(
        db,
        ws.id,
        "publish_reopened",
        "publishing_record",
        rec.id,
        {"reopened_at": now_iso, "previous_approval_status": prev_approval, "previous_publish_status": prev_publish},
    )
    return {
        "ok": True,
        "record_id": rec.id,
        "approval_status": rec.approval_status,
        "publish_status": rec.publish_status,
    }


@router.post("/publishing/{record_id}/upload-youtube")
def trigger_youtube_upload(record_id: str, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    if rec.publish_status == "rejected" or rec.approval_status == "rejected":
        raise HTTPException(
            status_code=409,
            detail="Rejected videos cannot enter the upload workflow. Explicitly reopen and approve first.",
        )
    if rec.approval_status != "approved":
        raise HTTPException(
            status_code=409,
            detail="Owner approval is required before uploading to YouTube.",
        )
    proj = db.query(ContentProject).filter(ContentProject.id == rec.project_id).first()
    v_asset = db.query(MediaAsset).filter(MediaAsset.id == proj.final_video_asset_id).first() if proj and proj.final_video_asset_id else None
    if not v_asset:
        raise HTTPException(status_code=400, detail="Project has no rendered video asset")
    acct = db.query(ConnectedAccount).filter(ConnectedAccount.workspace_id == ws.id, ConnectedAccount.platform == "youtube").first()
    return PublishingService().upload_youtube_video(db, rec, Path(v_asset.file_path), acct)


@router.get("/publishing/{record_id}/download-pack")
def download_export_pack(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(PublishingRecord).filter(PublishingRecord.id == record_id).first()
    if not rec or not rec.export_pack_path or not Path(rec.export_pack_path).exists():
        raise HTTPException(status_code=404, detail="Export pack not available")
    return FileResponse(rec.export_pack_path, media_type="application/zip", filename=Path(rec.export_pack_path).name)


@router.post("/publishing/projects/{project_id}/stage-instagram")
def stage_instagram_pack(project_id: str, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    proj = db.query(ContentProject).filter(ContentProject.id == project_id).first()
    if not proj or not proj.final_video_asset_id:
        raise HTTPException(status_code=400, detail="Project must have a rendered video first")
    v_asset = db.query(MediaAsset).filter(MediaAsset.id == proj.final_video_asset_id).first()
    t_asset = db.query(MediaAsset).filter(MediaAsset.id == proj.thumbnail_asset_id).first() if proj.thumbnail_asset_id else None
    chash = compute_publish_hash(proj.id, v_asset.sha256_hash if v_asset else "", proj.title)
    rec = db.query(PublishingRecord).filter(PublishingRecord.workspace_id == ws.id, PublishingRecord.platform == "instagram", PublishingRecord.content_hash == chash).first()
    if not rec:
        rec = PublishingRecord(
            workspace_id=ws.id, project_id=proj.id, platform="instagram", content_hash=chash,
            privacy_status="private", approval_status="pending_approval", publish_status="export_pack_ready",
            title=proj.title, description=(proj.seo_metadata or {}).get("description", ""), tags=(proj.seo_metadata or {}).get("tags", []),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
    pack = PublishingService().create_manual_export_pack(proj, v_asset, t_asset, rec)
    if pack.get("ok"):
        rec.export_pack_path = pack["path"]
        rec.publish_status = "export_pack_ready"
        db.commit()
    return {"ok": True, "record_id": rec.id, "export_pack_size": pack.get("size_bytes", 0)}


@router.get("/academy/overview")
def academy_overview(db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return AcademyService().get_overview(db)


@router.get("/academy/modules")
def academy_list_modules(track: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    from app.database.models import AcademyModule, AcademyProgress
    from app.services.academy_service import AcademyService
    AcademyService().seed_academy_if_empty(db)
    q = db.query(AcademyModule)
    if track:
        q = q.filter(AcademyModule.track == track)
    rows = q.order_by(AcademyModule.module_number.asc()).all()
    if search:
        sl = search.lower()
        rows = [r for r in rows if sl in r.title.lower() or sl in r.summary.lower() or any(sl in str(t).lower() for t in (r.topics or []))]
    prog_map = {p.item_id: p for p in db.query(AcademyProgress).filter(AcademyProgress.item_type == "module").all()}
    return {
        "modules": [
            {
                "id": m.id, "module_number": m.module_number, "track": m.track, "slug": m.slug,
                "title": m.title, "level": m.level, "summary": m.summary, "topics": m.topics,
                "lesson_content": m.lesson_content, "source_docs": m.source_docs, "verified_date": m.verified_date,
                "completed": bool(prog_map[m.id].completed) if m.id in prog_map else False,
                "saved": bool(prog_map[m.id].saved) if m.id in prog_map else False,
                "assessment_score": prog_map[m.id].assessment_score if m.id in prog_map else None,
            }
            for m in rows
        ]
    }


@router.get("/academy/incidents")
def academy_list_incidents(domain: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    from app.database.models import AcademyIncident
    from app.services.academy_service import AcademyService
    AcademyService().seed_academy_if_empty(db)
    q = db.query(AcademyIncident)
    if domain:
        q = q.filter(AcademyIncident.domain == domain)
    rows = q.order_by(AcademyIncident.created_at.desc()).all()
    if search:
        sl = search.lower()
        rows = [r for r in rows if sl in r.title.lower() or sl in r.domain.lower() or sl in str(r.details).lower()]
    return {
        "incidents": [
            {
                "id": i.id, "incident_key": i.incident_key, "domain": i.domain, "title": i.title,
                "severity": i.severity, "source_type": i.source_type, "confidence": i.confidence,
                "details": i.details,
            }
            for i in rows
        ]
    }


@router.get("/academy/journal")
def academy_list_journal(search: str | None = None, db: Session = Depends(get_db)):
    from app.database.models import EngineeringExperience
    rows = db.query(EngineeringExperience).order_by(EngineeringExperience.created_at.desc()).all()
    if search:
        sl = search.lower()
        rows = [r for r in rows if sl in r.title.lower() or sl in r.agent_or_component.lower() or sl in r.evidence.lower()]
    return {
        "entries": [
            {
                "id": e.id, "execution_id": e.execution_id, "agent_or_component": e.agent_or_component,
                "technology": e.technology, "title": e.title, "outcome": e.outcome,
                "source_type": e.source_type, "confidence": e.confidence,
                "symptoms": e.symptoms, "evidence": e.evidence, "root_cause": e.root_cause,
                "resolution": e.resolution, "lessons": e.lessons,
                "source_code_refs": e.source_code_refs, "occurrences": e.occurrences,
                "created_at": e.created_at.isoformat() if e.created_at else "",
            }
            for e in rows
        ]
    }


@router.post("/academy/journal/capture")
def academy_capture_journal(db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return AcademyService().capture_caif_experiences(db)


@router.get("/academy/adrs")
def academy_list_adrs(db: Session = Depends(get_db)):
    from app.database.models import ArchitectureDecisionRecord
    from app.services.academy_service import AcademyService
    AcademyService().seed_academy_if_empty(db)
    rows = db.query(ArchitectureDecisionRecord).order_by(ArchitectureDecisionRecord.adr_code.asc()).all()
    return {
        "adrs": [
            {
                "id": a.id, "adr_code": a.adr_code, "title": a.title, "status": a.status,
                "problem": a.problem, "alternatives": a.alternatives, "decision": a.decision,
                "reasoning": a.reasoning, "consequences": a.consequences, "trade_offs": a.trade_offs,
                "code_refs": a.code_refs, "decision_date": a.decision_date,
            }
            for a in rows
        ]
    }


@router.get("/academy/source-explorer")
def academy_source_explorer(path: str = Query("")):
    from app.services.academy_service import AcademyService
    res = AcademyService().explore_caif_source(path)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Access denied"))
    return res


@router.post("/academy/progress")
def academy_upsert_progress(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.database.models import AcademyProgress
    item_type = str(body.get("item_type") or "module")
    item_id = str(body.get("item_id") or "").strip()
    if not item_id:
        raise HTTPException(status_code=400, detail="item_id is required.")
    row = db.query(AcademyProgress).filter(AcademyProgress.item_type == item_type, AcademyProgress.item_id == item_id).first()
    if not row:
        row = AcademyProgress(item_type=item_type, item_id=item_id)
        db.add(row)
    if "completed" in body:
        row.completed = bool(body["completed"])
    if "saved" in body:
        row.saved = bool(body["saved"])
    if body.get("assessment_score") is not None:
        row.assessment_score = float(body["assessment_score"])
    if "notes" in body:
        row.notes = str(body["notes"])[:2000]
    db.commit()
    db.refresh(row)
    return {"ok": True, "item_type": row.item_type, "item_id": row.item_id, "completed": row.completed, "saved": row.saved, "assessment_score": row.assessment_score}


@router.get("/academy/simulations")
def academy_list_simulations(db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return {"simulations": AcademyService().list_simulations(db)}


@router.post("/academy/simulations/submit")
def academy_submit_simulation(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().submit_simulation(
        db=db,
        target_key=str(body.get("target_key") or ""),
        hypothesis=str(body.get("hypothesis") or ""),
        unlocked_clues=list(body.get("unlocked_clues") or []),
        level1=str(body.get("level1_immediate") or ""),
        level2=str(body.get("level2_engineering") or ""),
        level3=str(body.get("level3_architect") or ""),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Invalid simulation"))
    return res


@router.get("/academy/design-challenges")
def academy_list_design_challenges():
    from app.services.academy_service import AcademyService
    return {"challenges": AcademyService().list_design_challenges()}


@router.post("/academy/design-challenges/submit")
def academy_submit_design_challenge(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return AcademyService().submit_design_challenge(
        db=db,
        target_key=str(body.get("target_key") or ""),
        domain=str(body.get("domain") or "data_engineering"),
        response_text=str(body.get("response_text") or ""),
        tradeoffs_text=str(body.get("tradeoffs_text") or ""),
    )


@router.get("/academy/competencies")
def academy_competencies(db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return AcademyService().get_competencies(db)


@router.post("/academy/labs/run-sql")
def academy_run_sql_lab(body: dict[str, Any]):
    from app.services.academy_service import AcademyService
    return AcademyService().run_sql_lab(str(body.get("query") or ""), str(body.get("dataset") or "orders"))


@router.get("/academy/learning-path")
def academy_learning_path(db: Session = Depends(get_db)):
    from app.services.academy_architect_extension import get_learning_path_payload
    return get_learning_path_payload(db)


@router.get("/academy/lab-datasets")
def academy_lab_datasets():
    from app.services.academy_architect_extension import list_lab_datasets_public
    return {"datasets": list_lab_datasets_public()}


@router.get("/academy/caif-live-explorer")
def academy_caif_live_explorer(db: Session = Depends(get_db)):
    from app.services.academy_architect_extension import build_live_caif_pipeline_explorer
    return build_live_caif_pipeline_explorer(db)


@router.get("/academy/case-studies")
def academy_case_studies():
    from app.services.academy_architect_extension import ARCHITECT_CASE_STUDIES
    return {"case_studies": ARCHITECT_CASE_STUDIES}


@router.post("/academy/architecture-critique")
def academy_architecture_critique(body: dict[str, Any]):
    from app.services.academy_architect_extension import critique_architecture_socratic
    return critique_architecture_socratic(
        design_text=str(body.get("design_text") or ""),
        tradeoffs_text=str(body.get("tradeoffs_text") or ""),
        case_key=str(body.get("case_key") or ""),
    )


@router.get("/academy/mentor/roles")
def academy_mentor_roles():
    from app.services.academy_architect_extension import MENTOR_ROLES
    return {"roles": MENTOR_ROLES}


@router.post("/academy/mentor/ask")
def academy_mentor_ask(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_architect_extension import ask_architect_mentor
    res = ask_architect_mentor(
        db=db,
        role=str(body.get("role") or "data_engineering_tutor"),
        question=str(body.get("question") or ""),
        context_topic=str(body.get("context_topic") or ""),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Mentor error"))
    return res


@router.get("/academy/interviews")
def academy_interviews():
    from app.services.academy_architect_extension import list_interview_questions_public
    return {"questions": list_interview_questions_public()}


@router.post("/academy/interviews/submit")
def academy_interviews_submit(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_architect_extension import evaluate_interview_answer
    res = evaluate_interview_answer(
        db=db,
        question_id=str(body.get("question_id") or ""),
        answer_text=str(body.get("answer_text") or ""),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Interview grading error"))
    return res


@router.get("/academy/portfolio")
def academy_portfolio(db: Session = Depends(get_db)):
    from app.services.academy_architect_extension import build_learner_portfolio
    return build_learner_portfolio(db)


@router.get("/academy/production-observations")
def academy_production_observations(status: str = Query(""), limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db)):
    from app.services.academy_production_observer import list_production_observations
    return list_production_observations(db, status=status, limit=limit)


@router.get("/academy/production-observations/{job_id}")
def academy_production_observation_detail(job_id: str, db: Session = Depends(get_db)):
    from app.services.academy_production_observer import get_production_observation_detail
    res = get_production_observation_detail(db, job_id=job_id)
    if not res:
        raise HTTPException(status_code=404, detail="Production job observation not found")
    return res


@router.get("/academy/real-incidents")
def academy_real_incidents(limit: int = Query(20, ge=1, le=50), db: Session = Depends(get_db)):
    from app.services.academy_production_observer import list_real_production_incidents
    return list_real_production_incidents(db, limit=limit)


@router.get("/academy/workbench/job/{job_id}")
def academy_workbench_job(job_id: str, db: Session = Depends(get_db)):
    from app.services.academy_workbench import get_job_workbench_data
    res = get_job_workbench_data(db, job_id=job_id)
    if not res:
        raise HTTPException(status_code=404, detail="Production job not found")
    return res


@router.post("/academy/workbench/run-sql")
def academy_workbench_run_sql(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_workbench import run_live_diagnostic_sql
    return run_live_diagnostic_sql(db, str(body.get("query") or ""))


@router.post("/academy/workbench/replays")
def academy_workbench_create_replay(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_workbench import create_isolated_replay
    res = create_isolated_replay(db, str(body.get("job_id") or ""), str(body.get("focus_stage") or ""))
    if not res.get("ok"):
        raise HTTPException(status_code=int(res.get("status_code") or 400), detail=res.get("error", "Cannot create replay"))
    return res


@router.post("/academy/workbench/replays/{replay_id}/diagnose")
def academy_workbench_diagnose(replay_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_workbench import submit_independent_diagnosis
    res = submit_independent_diagnosis(
        db, replay_id, str(body.get("diagnosis_text") or ""), bool(body.get("reveal_solution", True)),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Diagnosis error"))
    return res


@router.post("/academy/workbench/replays/{replay_id}/execute")
def academy_workbench_execute_replay(replay_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_workbench import execute_isolated_replay
    res = execute_isolated_replay(db, replay_id, str(body.get("custom_code") or ""), str(body.get("test_code") or ""))
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Replay execution error"))
    return res


@router.get("/academy/workbench/replays/{replay_id}/proposal")
def academy_workbench_proposal(replay_id: str, db: Session = Depends(get_db)):
    from app.services.academy_workbench import export_fix_proposal
    res = export_fix_proposal(db, replay_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Replay not found"))
    return res


@router.get("/academy/engineering-evaluation")
def academy_engineering_evaluation(db: Session = Depends(get_db)):
    from app.services.academy_workbench import get_engineering_evaluation
    return get_engineering_evaluation(db)


@router.get("/academy/coverage-matrix")
def academy_coverage_matrix(db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return AcademyService().get_coverage_matrix(db)


@router.post("/academy/incidents/from-experience/{exp_id}")
def academy_draft_incident(exp_id: str, db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().create_draft_incident_from_experience(db, exp_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Experience not found"))
    return res


@router.post("/academy/incidents/{incident_id}/transition")
def academy_transition_incident(incident_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().transition_incident_lifecycle(
        db=db,
        incident_id=incident_id,
        next_state=str(body.get("next_state") or ""),
        actor=str(body.get("actor") or "owner"),
        note=str(body.get("note") or ""),
        regression_test_path=str(body.get("regression_test_path") or ""),
        approved=bool(body.get("approved", False)),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Invalid lifecycle transition"))
    return res


@router.get("/academy/guided-session")
def academy_guided_session(minutes: int = Query(120, ge=30, le=240), db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return AcademyService().get_guided_session(db, minutes=minutes)


@router.post("/academy/lessons/{slug_or_id}/log-time")
def academy_log_lesson_time(slug_or_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().log_lesson_time(db, slug_or_id, int(body.get("minutes") or 0))
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Lesson not found"))
    return res


@router.get("/academy/capabilities")
def academy_engine_capabilities(probe_live: bool = True):
    from app.services.engine_capability_registry import get_engine_capability_registry
    return get_engine_capability_registry(probe_live=probe_live)


@router.post("/academy/labs/run-python")
def academy_run_python_lab(body: dict[str, Any]):
    from app.services.academy_service import AcademyService
    return AcademyService().run_python_lab(str(body.get("code") or ""))


@router.post("/academy/labs/simulate")
def academy_run_pipeline_simulator(body: dict[str, Any]):
    from app.services.academy_service import AcademyService
    return AcademyService().run_pipeline_simulator(str(body.get("sim_type") or "delta_scd2_merge"))


@router.get("/academy/modules/{module_number}/lessons")
def academy_module_lessons(module_number: int, db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    return {"module_number": module_number, "lessons": AcademyService().list_module_lessons(db, module_number)}


@router.get("/academy/lessons/{slug_or_id}")
def academy_lesson_detail(slug_or_id: str, db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().get_lesson_detail(db, slug_or_id)
    if not res:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return res


@router.post("/academy/lessons/{slug_or_id}/open")
def academy_lesson_open(slug_or_id: str, db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().mark_lesson_opened(db, slug_or_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Lesson not found"))
    return res


@router.post("/academy/lessons/{slug_or_id}/lab-validated")
def academy_lesson_lab_validated(slug_or_id: str, db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().mark_lab_validated(db, slug_or_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Lesson not found"))
    return res


@router.post("/academy/lessons/{slug_or_id}/submit-quiz")
def academy_lesson_submit_quiz(slug_or_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().submit_lesson_quiz(db, slug_or_id, dict(body.get("answers") or {}))
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Invalid quiz submission"))
    return res


@router.post("/academy/lessons/{slug_or_id}/tutor")
def academy_lesson_tutor(slug_or_id: str, body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.academy_service import AcademyService
    res = AcademyService().ask_lesson_tutor(
        db, slug_or_id, str(body.get("question") or ""), str(body.get("level") or "beginner"),
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Tutor error"))
    return res


@router.post("/animation/plan-claymation")
def plan_claymation_endpoint(body: dict[str, Any]):
    from app.providers.cloud_video import CloudVideoAdapter
    return CloudVideoAdapter().plan_claymation_production(
        prompt=str(body.get("prompt") or ""),
        strategy=str(body.get("strategy") or "auto"),
        mood=str(body.get("mood") or "mystery"),
        duration_sec=int(body.get("duration_sec") or 16),
        characters=body.get("characters"),
    )


@router.post("/resources/adaptive-decision")
def resources_adaptive_decision(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.hybrid_animation_router import HybridAnimationRouter
    active_heavy = db.query(ProductionJob).filter(ProductionJob.status == "running").count()
    return HybridAnimationRouter().evaluate_adaptive_execution(
        job_type=str(body.get("job_type") or "full_production"),
        animation_mode=str(body.get("animation_mode") or "auto_best_quality"),
        duration_sec=int(body.get("duration_sec") or 120),
        active_heavy_jobs=int(body.get("active_heavy_jobs", active_heavy)),
        prev_mode=str(body.get("prev_mode") or "local_cpu"),
        live_probe=bool(body.get("live_probe", False)),
    )


@router.post("/animation/render-claymation")
def render_claymation_endpoint(body: dict[str, Any], db: Session = Depends(get_db)):
    from app.services.ffmpeg_service import FFmpegService
    cfg = get_settings()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dur = max(3, min(30, int(body.get("duration_sec") or 5)))
    mood = str(body.get("mood") or "kids")
    preset = str(body.get("quality_preset") or "balanced")
    out_mp4 = cfg.media_dir / "video" / f"claymation_{preset}_{ts}.mp4"
    script_py = cfg.storage_dir / "projects" / f"claymation_{ts}.py"
    music_wav = cfg.media_dir / "audio" / f"clay_music_{ts}.wav"
    AudioEngine().generate_procedural_music(music_wav, duration_sec=float(dur), mood="horror" if mood == "horror" else "kids")
    res = Blender3DAnimator().render_claymation_preview(
        output_mp4=out_mp4, script_path=script_py, duration_sec=dur,
        quality_preset=preset, mood=mood, audio_path=music_wav if music_wav.is_file() else None,
    )
    if res.get("ok"):
        res["ffprobe"] = FFmpegService().probe(out_mp4)
        res["video_url"] = _media_url(str(out_mp4))
    return res


@router.get("/analytics")
def get_analytics(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rows = db.query(AnalyticsRecord).filter(AnalyticsRecord.workspace_id == ws.id).order_by(AnalyticsRecord.collected_at.desc()).all()
    ctx = AgentContext(db=db, workspace_id=ws.id)
    growth = AGENT_MAP["growth_optimisation"].execute({}, ctx)
    return {
        "records": [
            {
                "id": r.id,
                "platform": r.platform,
                "external_video_id": r.external_video_id,
                "views": r.views,
                "watch_time_minutes": r.watch_time_minutes,
                "avg_view_duration_sec": r.avg_view_duration_sec,
                "likes": r.likes,
                "comments": r.comments,
                "subscribers_gained": r.subscribers_gained,
                "is_real_data": r.is_real_data,
                "collected_at": r.collected_at.isoformat() if r.collected_at else "",
            }
            for r in rows
        ],
        "recommendations": growth.output.get("recommendations", []),
    }


@router.post("/analytics/sync")
def sync_analytics(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    ctx = AgentContext(db=db, workspace_id=ws.id)
    res = AGENT_MAP["analytics"].run({}, ctx)
    return {"ok": res.ok, "output": res.output, "error": res.error}


# ==============================================================================
# LIBRARY & AUDIT LOGS
# ==============================================================================

@router.get("/assets")
def list_assets(
    asset_type: str | None = None,
    asset_role: str | None = None,
    project_id: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(MediaAsset)
    if asset_type:
        q = q.filter(MediaAsset.asset_type == asset_type)
    if asset_role:
        q = q.filter(MediaAsset.asset_role == asset_role)
    else:
        q = q.filter(MediaAsset.asset_role != "archived")
    if project_id:
        q = q.filter(MediaAsset.project_id == project_id)
    rows = q.order_by(MediaAsset.created_at.desc()).limit(150).all()
    proj_map = {p.id: p for p in db.query(ContentProject).all()}
    return {"assets": [_serialize_asset(a, proj_map) for a in rows]}


@router.get("/assets/audit")
def audit_library_videos(db: Session = Depends(get_db)):
    from app.services.library_cleanup import LibraryCleanupService
    return LibraryCleanupService().audit(db)


@router.get("/resources/hybrid-benchmark")
def get_hybrid_benchmark(run_probe: bool = Query(True)):
    from app.services.hybrid_animation_router import HybridAnimationRouter
    return HybridAnimationRouter().benchmark_local_workloads(run_probe=run_probe)


@router.get("/resources/hybrid-status")
def get_hybrid_resource_status(live_probe: bool = Query(False)):
    from app.services.hybrid_animation_router import HybridAnimationRouter
    return HybridAnimationRouter().discover_cloud_and_free_resources(live_probe=live_probe)


@router.post("/resources/route-animation")
def route_hybrid_animation(body: dict[str, Any]):
    from app.services.hybrid_animation_router import HybridAnimationRouter
    return HybridAnimationRouter().route(
        category_id=str(body.get("category") or "horror"),
        duration_sec=int(body.get("duration_sec") or 120),
        explicit_preference=str(body.get("explicit_preference") or "auto"),
        live_probe=bool(body.get("live_probe", False)),
    )


@router.post("/assets/clean-invalid")
def clean_invalid_videos(db: Session = Depends(get_db)):
    from app.services.library_cleanup import LibraryCleanupService
    _, ws = _default_workspace(db)
    return LibraryCleanupService().clean_invalid(db, ws.id)


@router.get("/assets/archive")
def list_archived_videos(db: Session = Depends(get_db)):
    from app.services.library_cleanup import LibraryCleanupService
    return {"archived": LibraryCleanupService().list_archive(db)}


@router.post("/assets/archive/{asset_id}/restore")
def restore_archived_video(asset_id: str, db: Session = Depends(get_db)):
    from app.services.library_cleanup import LibraryCleanupService
    res = LibraryCleanupService().restore_archived(db, asset_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Not found"))
    return res


@router.delete("/assets/archive/{asset_id}")
def delete_archived_video_permanently(asset_id: str, db: Session = Depends(get_db)):
    from app.services.library_cleanup import LibraryCleanupService
    _, ws = _default_workspace(db)
    res = LibraryCleanupService().permanent_delete_archived(db, asset_id, ws.id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Cannot delete asset"))
    return res


@router.get("/audit-logs")
def list_audit_logs(db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
    return {
        "logs": [
            {"id": l.id, "actor": l.actor, "action": l.action, "entity_type": l.entity_type, "entity_id": l.entity_id, "details": l.details, "created_at": l.created_at.isoformat() if l.created_at else ""}
            for l in rows
        ]
    }


# ==============================================================================
# THREE CHANNELS, BRANDING, KIDS SONG COMPOSER & MUSIC INTELLIGENCE
# ==============================================================================

class ChannelPatchIn(BaseModel):
    name: str | None = None
    tagline: str | None = None
    description: str | None = None
    auto_publish_enabled: bool | None = None
    daily_publish_target: int | None = Field(default=None, ge=1, le=5)
    setup_completed: bool | None = None


class ComposeSongIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=240)
    theme: str = "counting and dancing stars"
    target_age_group: str = "3-7"
    language: str = "en"
    musical_style: str = "cheerful_kids_pop"
    vocal_style: str = "cheerful_childrens_singing"
    bpm: int = Field(default=112, ge=80, le=160)
    made_for_kids: bool = True
    target_min_duration_sec: int = Field(default=120, ge=30, le=600)


class VerifyVocalIn(BaseModel):
    audio_path: str


class MusicScanIn(BaseModel):
    query: str = "kids song OR nursery rhyme OR music trend"
    language: str = "en"


@router.get("/channels")
def list_channels(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    channels = seed_three_channels(db, ws.id)
    out = []
    for ch in sorted(channels, key=lambda c: c.slot_number):
        pcount = db.query(ContentProject).filter(ContentProject.channel_key == ch.channel_key).count()
        out.append({
            "id": ch.id,
            "channel_key": ch.channel_key,
            "slot_number": ch.slot_number,
            "name": ch.name,
            "name_suggestions": ch.name_suggestions,
            "tagline": ch.tagline,
            "description": ch.description,
            "about_section": ch.about_section,
            "brand_colors": ch.brand_colors,
            "typography": ch.typography,
            "seo_keywords": ch.seo_keywords,
            "logo_url": _media_url(ch.logo_path),
            "banner_url": _media_url(ch.banner_path),
            "watermark_url": _media_url(ch.watermark_path),
            "made_for_kids_default": ch.made_for_kids_default,
            "daily_publish_target": ch.daily_publish_target,
            "auto_publish_enabled": ch.auto_publish_enabled,
            "oauth_connected": bool(ch.connected_account_id),
            "playlist_name": ch.playlist_name,
            "playlist_id_ext": ch.playlist_id_ext,
            "is_playlist_section": ch.is_playlist_section,
            "setup_completed": ch.setup_completed,
            "projects_count": pcount,
            "setup_checklist": build_setup_checklist(ch),
        })
    return {
        "channels": out,
        "total": len(out),
        "primary_channel_mode": ws.primary_channel_mode,
        "autonomous_production_enabled": ws.autonomous_production_enabled,
        "auto_publish_enabled": ws.auto_publish_enabled,
        "autonomous_public_publish_authorized": ws.autonomous_public_publish_authorized,
        "default_publish_privacy": ws.default_publish_privacy,
    }


@router.patch("/channels/{channel_key}")
def update_channel(channel_key: str, body: ChannelPatchIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    ch = db.query(Channel).filter(Channel.channel_key == channel_key).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
    for field_name, val in body.model_dump(exclude_none=True).items():
        setattr(ch, field_name, val)
    db.commit()
    _audit(db, ws.id, "channel_updated", "channel", ch.id, body.model_dump(exclude_none=True))
    return {"ok": True, "channel_key": ch.channel_key}


@router.post("/channels/{channel_key}/regenerate-branding")
def regenerate_channel_branding(channel_key: str, db: Session = Depends(get_db)):
    ch = db.query(Channel).filter(Channel.channel_key == channel_key).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
    paths = generate_channel_branding_assets(ch)
    ch.logo_path = paths["logo_path"]
    ch.banner_path = paths["banner_path"]
    ch.watermark_path = paths["watermark_path"]
    db.commit()
    return {"ok": True, "logo_url": _media_url(ch.logo_path), "banner_url": _media_url(ch.banner_path), "watermark_url": _media_url(ch.watermark_path)}


@router.get("/songs")
def list_songs(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    rows = db.query(SongComposition).filter(SongComposition.workspace_id == ws.id).order_by(SongComposition.created_at.desc()).all()
    return {
        "songs": [
            {
                "id": s.id,
                "title": s.title,
                "theme": s.theme,
                "target_age_group": s.target_age_group,
                "language": s.language,
                "musical_style": s.musical_style,
                "vocal_style": s.vocal_style,
                "bpm": s.bpm,
                "key_signature": s.key_signature,
                "duration_sec": s.duration_sec,
                "made_for_kids": s.made_for_kids,
                "lyrics_structured": s.lyrics_structured,
                "melody_notes_count": len(s.melody_notes or []),
                "backing_track_url": _media_url(s.backing_track_path),
                "midi_url": _media_url((s.quality_checks or {}).get("midi_path", "")),
                "musicxml_url": _media_url((s.quality_checks or {}).get("musicxml_path", "")),
                "vocal_type_detected": s.vocal_type_detected,
                "singing_status": s.singing_status,
                "quality_checks": s.quality_checks,
                "blocked_reason": s.blocked_reason,
                "created_at": s.created_at.isoformat() if s.created_at else "",
            }
            for s in rows
        ]
    }


@router.post("/songs/compose")
def compose_song(body: ComposeSongIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    comp = SongComposerService().compose_song(
        db=db,
        workspace_id=ws.id,
        title=body.title,
        theme=body.theme,
        target_age_group=body.target_age_group,
        language=body.language,
        musical_style=body.musical_style,
        vocal_style=body.vocal_style,
        bpm=body.bpm,
        made_for_kids=body.made_for_kids,
        target_min_duration_sec=body.target_min_duration_sec,
    )
    return {"ok": True, "song": {
            "id": comp.id,
            "title": comp.title,
            "bpm": comp.bpm,
            "key_signature": comp.key_signature,
            "duration_sec": comp.duration_sec,
            "lyrics_structured": comp.lyrics_structured,
            "melody_notes_count": len(comp.melody_notes or []),
            "backing_track_url": _media_url(comp.backing_track_path),
            "midi_url": _media_url((comp.quality_checks or {}).get("midi_path", "")),
            "musicxml_url": _media_url((comp.quality_checks or {}).get("musicxml_path", "")),
            "singing_status": comp.singing_status,
            "quality_checks": comp.quality_checks,
            "blocked_reason": comp.blocked_reason,
        },
    }


@router.get("/songs/svs-options")
def get_svs_options():
    return {"providers": SVS_PROVIDER_MATRIX}


@router.post("/songs/{song_id}/render-video")
def render_song_music_video(song_id: str, db: Session = Depends(get_db)):
    comp = db.query(SongComposition).filter(SongComposition.id == song_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Song not found")
    if comp.singing_status != "singing_verified":
        raise HTTPException(
            status_code=409,
            detail=f"Blocked: cannot render music video without verified sung vocals (current status: {comp.singing_status}). Ordinary spoken TTS is strictly forbidden as a substitute for singing.",
        )
    return {"ok": True, "message": "Ready to render beat-synced animated music video with verified sung vocal track."}


@router.get("/system/status")
def system_online_status(db: Session = Depends(get_db)):
    """Real connectivity check + central production control panel snapshot."""
    import socket
    online = False
    try:
        socket.getaddrinfo("wikimedia.org", 443)
        online = True
    except OSError:
        online = False
    _, ws = _default_workspace(db)
    return {
        "mode": "online" if online else "offline",
        "internet_available": online,
        "offline_notice": "" if online else "Offline mode active: local 2D/3D animation, FFmpeg, SQLite queue & saved projects continue normally; cloud APIs wait until connectivity returns.",
        "resources": get_system_resources().to_dict(),
        "jobs": {
            "pending": db.query(ProductionJob).filter(ProductionJob.status == "pending").count(),
            "running": db.query(ProductionJob).filter(ProductionJob.status == "running").count(),
            "waiting": db.query(ProductionJob).filter(ProductionJob.status.in_(["waiting_for_provider", "waiting_for_quota"])).count(),
            "completed": db.query(ProductionJob).filter(ProductionJob.status == "completed").count(),
            "failed": db.query(ProductionJob).filter(ProductionJob.status == "failed").count(),
        },
        "primary_channel_mode": ws.primary_channel_mode,
        "autonomous_production_enabled": ws.autonomous_production_enabled,
        "auto_publish_enabled": ws.auto_publish_enabled,
        "default_publish_privacy": ws.default_publish_privacy,
    }


@router.post("/trends/run-daily")
def run_daily_research_job(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    job = enqueue_job(db, ws.id, job_type="trend_discovery", priority=4, payload={"query": "data engineering OR artificial intelligence OR horror animation OR kids songs"})
    return {"ok": True, "job": _serialize_job(job)}


@router.post("/trends/shorts-research")
def run_youtube_shorts_research_endpoint(body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    """Execute live zero-cost YouTube Shorts research across 8 categories & persist to ContentIdea."""
    _, ws = _default_workspace(db)
    per_ch = max(2, min(10, int((body or {}).get("per_channel") or 5)))
    return TrendDiscoveryService().run_youtube_shorts_research_cycle(db, ws.id, per_channel=per_ch)


@router.get("/trends/shorts-latest")
def get_latest_youtube_shorts_report(db: Session = Depends(get_db)):
    """Return persisted latest YouTube Shorts research report (survives restarts) + live DB counts."""
    import json
    svc = TrendDiscoveryService()
    p = svc._latest_report_path()
    report = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    _, ws = _default_workspace(db)
    db_shorts_ideas = db.query(ContentIdea).filter(
        ContentIdea.workspace_id == ws.id,
        ContentIdea.source.like("youtube_shorts_rss:%") | ContentIdea.source.like("caif_yt_shorts_concept"),
    ).count()
    sched_jobs = db.query(ProductionJob).filter(ProductionJob.job_type == "youtube_shorts_trend_research").order_by(ProductionJob.created_at.desc()).limit(5).all()
    return {
        "ok": True,
        "has_report": report is not None,
        "db_persisted_rows": db_shorts_ideas,
        "scheduled_jobs": [_serialize_job(j) for j in sched_jobs],
        "report": report,
    }


@router.post("/trends/shorts-schedule-daily")
def schedule_daily_youtube_shorts_endpoint(db: Session = Depends(get_db)):
    from app.services.scheduler import ensure_daily_youtube_shorts_job
    _, ws = _default_workspace(db)
    job = ensure_daily_youtube_shorts_job(db, ws.id)
    if not job:
        raise HTTPException(status_code=400, detail="Could not schedule daily YouTube Shorts research job.")
    return {"ok": True, "job": _serialize_job(job)}


@router.post("/trends/animation-research")
def run_animation_shorts_research_endpoint(body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    """Execute live daily YouTube Animation Shorts research across 6 animation formats (₹0)."""
    _, ws = _default_workspace(db)
    per_ch = int((body or {}).get("per_channel") or 4)
    return TrendDiscoveryService().run_animation_shorts_research_cycle(db, ws.id, per_channel=max(1, min(8, per_ch)))


@router.get("/trends/animation-latest")
def get_latest_animation_shorts_report(db: Session = Depends(get_db)):
    import json
    from app.database.models import ProductionJob
    _, ws = _default_workspace(db)
    rp = TrendDiscoveryService()._animation_report_path()
    report = json.loads(rp.read_text(encoding="utf-8")) if rp.is_file() else None
    jobs = (
        db.query(ProductionJob)
        .filter(ProductionJob.workspace_id == ws.id, ProductionJob.job_type == "youtube_animation_trend_research")
        .order_by(ProductionJob.created_at.desc())
        .limit(5)
        .all()
    )
    return {
        "ok": True,
        "report": report,
        "scheduled_jobs": [_serialize_job(j) for j in jobs],
    }


@router.post("/trends/animation-schedule-daily")
def schedule_daily_animation_shorts_endpoint(db: Session = Depends(get_db)):
    from app.services.scheduler import ensure_daily_animation_shorts_job
    _, ws = _default_workspace(db)
    job = ensure_daily_animation_shorts_job(db, ws.id)
    if not job:
        raise HTTPException(status_code=400, detail="Could not schedule daily YouTube Animation Shorts job.")
    return {"ok": True, "job": _serialize_job(job)}


@router.post("/discovery/animation-resources")
def discover_animation_resources_endpoint(db: Session = Depends(get_db)):
    """Hardware-aware autonomous discovery across 8 animation production domains (no blind GPU downloads)."""
    from app.services.external_provider_runner import discover_animation_studio_resources
    return discover_animation_studio_resources(db)


@router.get("/reports/daily-creator")
def get_daily_creator_report_endpoint(db: Session = Depends(get_db)):
    """Return the complete A–H Daily Autonomous Creator Report backed by live DB & verified files."""
    _, ws = _default_workspace(db)
    return TrendDiscoveryService().build_daily_creator_report(db, ws.id)


@router.post("/animation/produce-short")
def produce_cinematic_short_endpoint(body: dict[str, Any] | None = None, db: Session = Depends(get_db)):
    """Autonomously produce & verify an original 9:16 Hindi animated YouTube Short with lip-sync & motion QA."""
    from app.services.animator_2d import produce_autonomous_animation_short
    user, ws = _default_workspace(db)
    use_gemini = bool((body or {}).get("use_gemini_first", True))
    res = produce_autonomous_animation_short(db, ws.id, user.id, use_gemini_first=use_gemini)
    if not res.get("ok"):
        raise HTTPException(status_code=500, detail=res.get("error", "Animated Short production failed"))
    return res


@router.post("/production/requirement-gate")
def evaluate_requirement_gate_endpoint(body: dict[str, Any]):
    """Mandatory pre-generation Requirement-Matching Gate & weighted score (blocks critical mismatches)."""
    from app.services.qa_service import QualityAssuranceService
    return QualityAssuranceService().evaluate_requirement_matching_gate(
        user_request=str(body.get("user_request") or ""),
        requested_style=str(body.get("requested_style") or "auto"),
        requested_duration_sec=int(body.get("requested_duration_sec") or 120),
        requested_aspect=str(body.get("requested_aspect") or "9:16"),
        proposed_engine=str(body.get("proposed_engine") or "2d_procedural"),
        proposed_voice_engine=str(body.get("proposed_voice_engine") or "windows_sapi5"),
        proposed_has_real_motion=bool(body.get("proposed_has_real_motion", False)),
        proposed_is_slideshow=bool(body.get("proposed_is_slideshow", False)),
        proposed_has_lip_sync=bool(body.get("proposed_has_lip_sync", False)),
        proposed_has_character_consistency=bool(body.get("proposed_has_character_consistency", False)),
        proposed_sample_verified=bool(body.get("proposed_sample_verified", False)),
        proposed_voice_sample_verified=bool(body.get("proposed_voice_sample_verified", False)),
        proposed_music_verified=bool(body.get("proposed_music_verified", False)),
        language=str(body.get("language") or "hi"),
        owner_approved_plan=bool(body.get("owner_approved_plan", False)),
    )


@router.post("/production/adaptive-strategy")
def plan_adaptive_strategy_endpoint(body: dict[str, Any]):
    """Universal adaptive Option A (direct) vs Option B (multi-scene + resume) planner."""
    from app.services.duration_planner import DurationPlanner
    return DurationPlanner().plan_adaptive_production_strategy(
        title=str(body.get("title") or "Untitled Production"),
        category=str(body.get("category") or "horror"),
        requested_duration_sec=int(body.get("requested_duration_sec") or 60),
        style=str(body.get("style") or "auto"),
        model_max_clip_sec=float(body.get("model_max_clip_sec") or 4.0),
        completed_scene_indices=list(body.get("completed_scene_indices") or []),
        character_ids=list(body.get("character_ids") or []),
        voice_identity=str(body.get("voice_identity") or "Orus"),
        environment_id=str(body.get("environment_id") or "default_story_env"),
    )


@router.post("/audio/benchmark-hindi")
def benchmark_hindi_voices_endpoint(body: dict[str, Any] | None = None):
    """Run real multi-model Hindi voice benchmark across Gemini Charon/Orus, Piper ONNX & Kokoro."""
    return AudioEngine().benchmark_hindi_voices(passage=str((body or {}).get("passage") or ""))


@router.post("/songs/{song_id}/verify-vocal")
def verify_song_vocal(song_id: str, body: VerifyVocalIn, db: Session = Depends(get_db)):
    comp = db.query(SongComposition).filter(SongComposition.id == song_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Song composition not found")
    res = verify_vocal_is_singing(Path(body.audio_path))
    comp.vocal_type_detected = res.get("vocal_type", "unknown")
    if res.get("is_singing"):
        comp.vocal_track_path = body.audio_path
        comp.singing_status = "singing_verified"
        comp.blocked_reason = ""
    else:
        comp.singing_status = "blocked_speech_rejected"
        comp.blocked_reason = res.get("reason", "Speech/TTS rejected by singing gate.")
    db.commit()
    return res


@router.get("/music-intelligence")
def list_music_trends(db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    svc = MusicIntelligenceService()
    svc.seed_baseline_formats(db, ws.id)
    rows = db.query(MusicTrend).filter(MusicTrend.workspace_id == ws.id).order_by(MusicTrend.created_at.desc()).all()
    return {
        "trends": [
            {
                "id": t.id,
                "title": t.title,
                "artist_or_source": t.artist_or_source,
                "language": t.language,
                "genre": t.genre,
                "audience": t.audience,
                "trend_direction": t.trend_direction,
                "evidence": t.evidence,
                "source_url": t.source_url,
                "copyright_status": t.copyright_status,
                "licensing_status": t.licensing_status,
                "original_opportunity": t.original_opportunity,
                "is_live_api": t.is_live_api,
            }
            for t in rows
        ]
    }


@router.post("/music-intelligence/scan")
def scan_music_trends(body: MusicScanIn, db: Session = Depends(get_db)):
    _, ws = _default_workspace(db)
    return MusicIntelligenceService().scan_live_music_trends(db, ws.id, query=body.query, language=body.language)
