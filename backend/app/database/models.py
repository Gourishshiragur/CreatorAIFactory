from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_owner: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    monetized_channel: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    autonomous_production_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_publish_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    autonomous_public_publish_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    default_publish_privacy: Mapped[str] = mapped_column(String(20), default="private", nullable=False)
    primary_channel_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    daily_publish_limit: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    default_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)  # youtube, instagram
    account_handle: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    account_id_ext: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    account_type: Mapped[str] = mapped_column(String(60), default="unknown", nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, default="", nullable=False)
    encrypted_refresh_token: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scopes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="disconnected", nullable=False)
    extra_meta: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class ContentIdea(Base):
    __tablename__ = "content_ideas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    channel_key: Mapped[str] = mapped_column(String(60), default="tech_data_eng", nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    opportunity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_real_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="recommended", nullable=False)  # recommended, approved, rejected, promoted
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ContentProject(Base):
    __tablename__ = "content_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    idea_id: Mapped[str | None] = mapped_column(ForeignKey("content_ideas.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    topic: Mapped[str] = mapped_column(Text, default="", nullable=False)
    screenplay_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    channel_key: Mapped[str] = mapped_column(String(60), default="tech_data_eng", nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    format_profile: Mapped[str] = mapped_column(String(40), default="youtube_short", nullable=False)  # youtube_short, instagram_reel, youtube_long
    aspect_ratio: Mapped[str] = mapped_column(String(20), default="9:16", nullable=False)
    resolution: Mapped[str] = mapped_column(String(20), default="720x1280", nullable=False)
    duration_target_sec: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    animation_mode: Mapped[str] = mapped_column(String(40), default="blender_bpy", nullable=False)  # blender_bpy, 3d_blender, 2d_procedural, ai_video_cloud, hybrid_de_diagram
    visual_style: Mapped[str] = mapped_column(String(60), default="vibrant_cartoon", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="draft", nullable=False, index=True)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    owner_approved_publish: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    seo_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    final_video_asset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    thumbnail_asset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class ResearchRecord(Base):
    __tablename__ = "research_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("content_projects.id"), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    claims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    fact_check_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    fact_check_notes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CharacterProfile(Base):
    __tablename__ = "character_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("content_projects.id"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    archetype: Mapped[str] = mapped_column(String(60), default="mascot", nullable=False)
    style_spec: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # skin/coat/shirt/pants/eyes/hair/props
    voice_profile: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    consistency_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Script(Base):
    __tablename__ = "scripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("content_projects.id"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    script_type: Mapped[str] = mapped_column(String(40), default="story", nullable=False)  # story, lyrics, lecture, explainer
    hook: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cta: Mapped[str] = mapped_column(Text, default="", nullable=False)
    segments: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Storyboard(Base):
    __tablename__ = "storyboards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("content_projects.id"), nullable=False, index=True)
    script_id: Mapped[str | None] = mapped_column(ForeignKey("scripts.id"), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    total_duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    scenes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class MediaAsset(Base):
    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("content_projects.id"), nullable=True, index=True)
    job_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    version_id: Mapped[str] = mapped_column(String(40), default="v1", nullable=False)
    asset_role: Mapped[str] = mapped_column(String(30), default="intermediate", nullable=False, index=True)  # final, preview, intermediate, superseded, failed
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False)  # video, audio, music, sfx, image, thumbnail, subtitle, blender_script, export_pack
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), default="application/octet-stream", nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(80), default="local", nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    source_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    license_type: Mapped[str] = mapped_column(String(80), default="original_local_generated", nullable=False)
    attribution: Mapped[str] = mapped_column(Text, default="", nullable=False)
    commercial_safe: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    extra_meta: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ProductionJob(Base):
    __tablename__ = "production_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("content_projects.id"), nullable=True, index=True)
    job_type: Mapped[str] = mapped_column(String(60), nullable=False)  # full_production, trend_discovery, render_2d, render_3d, ai_video, de_course, publish_youtube
    priority: Mapped[int] = mapped_column(Integer, default=5, nullable=False, index=True)  # 1=highest, 10=lowest
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False, index=True)
    # statuses: pending, running, waiting_for_quota, waiting_for_provider, waiting_for_approval, completed, failed, cancelled
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_stage: Mapped[str] = mapped_column(String(120), default="queued", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    checkpoint_state: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    waiting_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    blocked_provider: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("production_jobs.id"), nullable=True, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("content_projects.id"), nullable=True, index=True)
    agent_number: Mapped[int] = mapped_column(Integer, nullable=False)
    agent_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="running", nullable=False)  # running, completed, failed, skipped, waiting
    execution_mode: Mapped[str] = mapped_column(String(60), default="local_tool", nullable=False)  # llm_cloud, llm_ollama, local_tool, local_rule_engine, api_external
    provider_used: Mapped[str] = mapped_column(String(80), default="local", nullable=False)
    input_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    tool_calls: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QualityReport(Base):
    __tablename__ = "quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("content_projects.id"), nullable=False, index=True)
    video_asset_id: Mapped[str | None] = mapped_column(ForeignKey("media_assets.id"), nullable=True)
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    checks: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    defects: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    copyright_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    safety_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    revision_stage: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PublishingRecord(Base):
    __tablename__ = "publishing_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "platform", "content_hash", name="uq_publish_idempotency"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("content_projects.id"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)  # youtube, instagram
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    privacy_status: Mapped[str] = mapped_column(String(20), default="private", nullable=False)
    approval_status: Mapped[str] = mapped_column(String(40), default="pending_approval", nullable=False)  # pending_approval, approved, rejected
    publish_status: Mapped[str] = mapped_column(String(40), default="staged", nullable=False)  # staged, uploading, published, export_pack_ready, failed
    title: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    external_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    external_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    export_pack_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    platform_response: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AnalyticsRecord(Base):
    __tablename__ = "analytics_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("content_projects.id"), nullable=True, index=True)
    publishing_record_id: Mapped[str | None] = mapped_column(ForeignKey("publishing_records.id"), nullable=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    external_video_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    watch_time_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_view_duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    retention_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    ctr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    subscribers_gained: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_real_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    raw_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ProviderUsage(Base):
    __tablename__ = "provider_usage"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    capability: Mapped[str] = mapped_column(String(60), nullable=False)
    usage_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # YYYY-MM-DD UTC
    request_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unit_count: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remaining_header: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class ProviderBenchmark(Base):
    """Persisted real benchmark & health evaluation results for providers."""
    __tablename__ = "provider_benchmarks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    capability: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), default="DISCOVERING", nullable=False)
    # DISCOVERING, AVAILABLE, UNAVAILABLE, QUEUED, GENERATING, VERIFYING, FAILED, COMPLETED
    execution_location: Mapped[str] = mapped_column(String(20), default="LOCAL", nullable=False)  # LOCAL, ONLINE
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fallback_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class GitHubRepo(Base):
    __tablename__ = "github_repos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    default_branch: Mapped[str] = mapped_column(String(80), default="main", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    primary_language: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    topics: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    readme_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tree_summary: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    analyzed_files: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    detected_stack: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sync_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)  # pending, synced, error
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    repo_id: Mapped[str | None] = mapped_column(ForeignKey("github_repos.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    level: Mapped[str] = mapped_column(String(40), default="beginner_to_advanced", nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_grounded: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    modules_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CourseLesson(Base):
    __tablename__ = "course_lessons"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    module_name: Mapped[str] = mapped_column(String(140), default="Module 1", nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    learning_objectives: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_files: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    diagram_spec: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    quiz_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    exercise_prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    interview_qa: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    linked_project_id: Mapped[str | None] = mapped_column(ForeignKey("content_projects.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(100), default="owner", nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Channel(Base):
    """Exactly 3 initial YouTube channels with isolated OAuth, branding & publishing settings."""
    __tablename__ = "channels"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    channel_key: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)  # tech_data_eng, stories_entertainment, kids_songs_music
    slot_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    name_suggestions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tagline: Mapped[str] = mapped_column(Text, default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    about_section: Mapped[str] = mapped_column(Text, default="", nullable=False)
    brand_colors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    typography: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    seo_keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    logo_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    banner_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    watermark_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    made_for_kids_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    daily_publish_target: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    auto_publish_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    connected_account_id: Mapped[str | None] = mapped_column(ForeignKey("connected_accounts.id"), nullable=True)
    playlist_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    playlist_id_ext: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    is_playlist_section: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    setup_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SongComposition(Base):
    """Dedicated Kids & Music song pipeline enforcing REAL singing (never spoken TTS)."""
    __tablename__ = "song_compositions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    channel_key: Mapped[str] = mapped_column(String(60), default="kids_songs_music", nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    theme: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    target_age_group: Mapped[str] = mapped_column(String(40), default="3-7", nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    musical_style: Mapped[str] = mapped_column(String(80), default="cheerful_kids_pop", nullable=False)
    vocal_style: Mapped[str] = mapped_column(String(80), default="cheerful_childrens_singing", nullable=False)
    bpm: Mapped[int] = mapped_column(Integer, default=112, nullable=False)
    key_signature: Mapped[str] = mapped_column(String(20), default="C major", nullable=False)
    duration_sec: Mapped[float] = mapped_column(Float, default=32.0, nullable=False)
    made_for_kids: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    lyrics_structured: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    melody_notes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    backing_track_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    vocal_track_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    vocal_type_detected: Mapped[str] = mapped_column(String(40), default="none", nullable=False)  # none, speech_rejected, singing_verified
    singing_status: Mapped[str] = mapped_column(String(60), default="waiting_for_singing_provider", nullable=False)  # waiting_for_singing_provider, blocked_speech_rejected, singing_verified
    quality_checks: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    blocked_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class MusicTrend(Base):
    """Dedicated Music & Song Trend Intelligence (never reproduces copyrighted works)."""
    __tablename__ = "music_trends"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    artist_or_source: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    genre: Mapped[str] = mapped_column(String(80), default="kids", nullable=False)
    audience: Mapped[str] = mapped_column(String(80), default="family", nullable=False)
    trend_direction: Mapped[str] = mapped_column(String(40), default="rising", nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    copyright_status: Mapped[str] = mapped_column(String(80), default="format_trend_only_do_not_copy", nullable=False)
    licensing_status: Mapped[str] = mapped_column(String(80), default="requires_original_composition", nullable=False)
    original_opportunity: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_live_api: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DiscoverySource(Base):
    """Configurable dynamic discovery sources (GitHub repos/queries, HF Space searches, official docs)."""
    __tablename__ = "discovery_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)  # github_repo, github_search, hf_space_search, official_docs
    target: Mapped[str] = mapped_column(String(300), nullable=False)
    label: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trust_level: Mapped[str] = mapped_column(String(40), default="seed_directory", nullable=False)  # official, seed_directory, community_discovered
    check_interval_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str] = mapped_column(String(80), default="never_checked", nullable=False)
    items_found_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DiscoveredResource(Base):
    """Persistent dynamic catalogue of free AI resources — never auto-trusted without verification."""
    __tablename__ = "discovered_resources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    resource_key: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(220), nullable=False)
    adapter_type: Mapped[str] = mapped_column(String(60), default="openai_compatible", nullable=False)  # openai_compatible, gradio_space, local_binary, rest_public, manual_only
    endpoint_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    model_id: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    capabilities: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    classification: Mapped[str] = mapped_column(String(40), default="UNSAFE_OR_UNVERIFIED", nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="pending_verification", nullable=False, index=True)
    # verification_status: pending_verification, verified, degraded, discontinued, unsafe, paid_blocked
    production_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    card_required: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    commercial_safe: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    license: Mapped[str] = mapped_column(String(160), default="unknown", nullable=False)
    rate_limits: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    limitations: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    auto_discovered: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    extra_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class AcademyModule(Base):
    """Structured Enterprise DE + GenAI + Agentic AI curriculum modules (Modules 1-24)."""
    __tablename__ = "academy_modules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    module_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    track: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # data_engineering, genai, agentic_ai
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    level: Mapped[str] = mapped_column(String(40), default="foundation", nullable=False)  # foundation, intermediate, advanced, architect
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    topics: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    lesson_content: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    source_docs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    verified_date: Mapped[str] = mapped_column(String(20), default="2026-12-28", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AcademyIncident(Base):
    """Searchable Production Incident Library teaching root-cause reasoning & troubleshooting."""
    __tablename__ = "academy_incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    incident_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(60), nullable=False, index=True)  # ingestion, adf, spark, delta, sql, streaming, genai, agentic, ops
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="high", nullable=False)
    source_type: Mapped[str] = mapped_column(String(60), default="verified_industry_case", nullable=False)  # actual_caif_execution, verified_industry_case, educational_simulation
    confidence: Mapped[str] = mapped_column(String(30), default="confirmed", nullable=False)  # confirmed, strongly_suspected, unconfirmed, unknown
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # all 16 structured diagnostic fields
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class EngineeringExperience(Base):
    """Autonomous Engineering Experience Journal fed directly from CAIF's existing execution tables."""
    __tablename__ = "engineering_experiences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    fingerprint: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    execution_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    agent_or_component: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    technology: Mapped[str] = mapped_column(String(80), default="caif", nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    outcome: Mapped[str] = mapped_column(String(40), default="failure", nullable=False)  # failure, optimization, recovery, info
    source_type: Mapped[str] = mapped_column(String(60), default="actual_caif_execution", nullable=False)
    confidence: Mapped[str] = mapped_column(String(30), default="confirmed", nullable=False)
    symptoms: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    root_cause: Mapped[str] = mapped_column(Text, default="", nullable=False)
    resolution: Mapped[str] = mapped_column(Text, default="", nullable=False)
    lessons: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_code_refs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    occurrences: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ArchitectureDecisionRecord(Base):
    """Real ADRs explaining CAIF's engineering decisions, alternatives & trade-offs."""
    __tablename__ = "architecture_decision_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    adr_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="accepted", nullable=False)
    problem: Mapped[str] = mapped_column(Text, default="", nullable=False)
    alternatives: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    decision: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, default="", nullable=False)
    consequences: Mapped[str] = mapped_column(Text, default="", nullable=False)
    trade_offs: Mapped[str] = mapped_column(Text, default="", nullable=False)
    code_refs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    decision_date: Mapped[str] = mapped_column(String(20), default="2026-12-28", nullable=False)


class AcademyProgress(Base):
    """Persistent learner progress, saved lessons & competency tracking (never fake certificates)."""
    __tablename__ = "academy_progress"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    item_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # module, incident, adr
    item_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    saved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    assessment_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class SimulationAttempt(Base):
    """Persistent learner submissions for interactive Production Incident Simulations & Design Challenges."""
    __tablename__ = "academy_simulation_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    attempt_type: Mapped[str] = mapped_column(String(40), default="incident_simulation", nullable=False, index=True)  # incident_simulation, design_challenge
    target_key: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(60), default="ops", nullable=False)
    unlocked_clues: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, default="", nullable=False)
    level1_immediate: Mapped[str] = mapped_column(Text, default="", nullable=False)
    level2_engineering: Mapped[str] = mapped_column(Text, default="", nullable=False)
    level3_architect: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evaluation_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    feedback: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AcademyLesson(Base):
    """Deep structured teaching lesson (Lessons A–G) belonging to an AcademyModule (1–24)."""
    __tablename__ = "academy_lessons"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    module_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    lesson_number: Mapped[int] = mapped_column(Integer, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(40), default="foundation", nullable=False)  # foundation, intermediate, advanced, architect
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=35, nullable=False)
    lesson_a_foundation: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lesson_b_internal: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lesson_c_handson: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lesson_d_enterprise: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lesson_e_troubleshooting: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lesson_f_architect: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lesson_g_assessment: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    caif_source_refs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    references: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    content_version: Mapped[str] = mapped_column(String(20), default="2.0", nullable=False)
    verified_date: Mapped[str] = mapped_column(String(20), default="2026-12-28", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AcademyLessonProgress(Base):
    """Persistent lesson-level progression gated by validated assessment/lab completion."""
    __tablename__ = "academy_lesson_progress"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    lesson_slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    module_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), default="not_started", nullable=False)
    # status: not_started, in_progress, completed, assessment_passed, revision_required
    quiz_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    quiz_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_answers: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    lab_validated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class AcademyProductionObservation(Base):
    """Read-only automatic observation of actual CAIF ProductionJob runs for Architect Academy.

    Strictly isolated from production execution: observing/analyzing a job NEVER modifies
    ProductionJob, ContentProject, AgentExecution, MediaAsset, QualityReport, or PublishingRecord.
    """
    __tablename__ = "academy_production_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    job_type: Mapped[str] = mapped_column(String(60), default="full_production", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False, index=True)
    engine_name: Mapped[str] = mapped_column(String(60), default="langgraph", nullable=False)
    code_fingerprint: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    observation_events: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    stage_snapshots: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    linked_assets: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    qa_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    publishing_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    learning_report: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class AcademyEngineeringReplay(Base):
    """Isolated sandbox replay/fix experiments derived from real captured production snapshots.

    Safety rule: NEVER mutates active or historical ProductionJob / ContentProject / MediaAsset rows.
    """
    __tablename__ = "academy_engineering_replays"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_job_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    source_job_status: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    focus_stage: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    baseline_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    diagnosis_submitted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    learner_diagnosis: Mapped[str] = mapped_column(Text, default="", nullable=False)
    diagnosis_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    solution_revealed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    custom_code: Mapped[str] = mapped_column(Text, default="", nullable=False)
    test_code: Mapped[str] = mapped_column(Text, default="", nullable=False)
    last_replay_result: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    replay_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)
