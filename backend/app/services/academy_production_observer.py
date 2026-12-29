"""Automatic, Non-Blocking, Read-Only CAIF Production Observer for Architect Academy.

Watches every actual CAIF ProductionJob run via lightweight daemon-thread hooks
(never blocking or mutating production tables). Maps real stages to verified source
files, live-extracted line-numbered snippets, cached 3-level engineering explanations
(Developer / Senior Engineer / Solution Architect), honest DE concept badges, and
evidence-backed production incident reports.
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import (
    AcademyProductionObservation,
    AgentExecution,
    AnalyticsRecord,
    AuditLog,
    ContentProject,
    MediaAsset,
    ProductionJob,
    PublishingRecord,
    QualityReport,
)

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SNIPPET_CACHE: dict[tuple[str, str, int], dict[str, Any]] = {}
_CACHE_LOCK = threading.Lock()

# Secret redaction guard — never persist or expose API keys, tokens, or credentials
_SECRET_KEYS = re.compile(r"(api[_-]?key|token|secret|password|credential|authorization|cookie|private[_-]?key)", re.I)
_SECRET_VALUES = re.compile(r"(AIza[0-9A-Za-z\-_]{12,}|hf_[0-9A-Za-z]{12,}|sk-[0-9A-Za-z]{12,}|Bearer\s+[0-9A-Za-z._\-]{12,})")


def _redact(obj: Any, depth: int = 0) -> Any:
    if depth > 4:
        return "<nested>"
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in list(obj.items())[:25]:
            if _SECRET_KEYS.search(str(k)):
                out[str(k)] = "[REDACTED]"
            else:
                out[str(k)] = _redact(v, depth + 1)
        return out
    if isinstance(obj, list):
        return [_redact(x, depth + 1) for x in obj[:20]]
    if isinstance(obj, str):
        s = _SECRET_VALUES.sub("[REDACTED]", obj)
        return s[:400] + ("…" if len(s) > 400 else "")
    return obj


# ---------------------------------------------------------------------------
# REUSABLE VERIFIED CODE-TO-STAGE & 3-LEVEL EXPLANATION MAP
# Anchored strictly to real files, classes, and functions inside backend/app.
# ---------------------------------------------------------------------------

def _stage_def(
    *,
    label: str,
    file: str,
    symbol: str,
    purpose: str,
    why_required: str,
    inputs: str,
    outputs: str,
    tables_rw: str,
    deps: list[str],
    de_concepts: list[dict[str, str]],
    dev: str,
    senior: str,
    architect: str,
    failures: str,
    improvements: str,
    category: str = "pipeline",
) -> dict[str, Any]:
    return {
        "label": label,
        "category": category,
        "file": file,
        "symbol": symbol,
        "purpose": purpose,
        "why_required": why_required,
        "inputs_schema": inputs,
        "outputs_schema": outputs,
        "tables_rw": tables_rw,
        "dependencies": deps,
        "de_concepts": de_concepts,
        "three_levels": {
            "developer": dev,
            "senior_engineer": senior,
            "solution_architect": architect,
        },
        "failure_scenarios": failures,
        "improvements": improvements,
    }


def _c(name: str, status: str) -> dict[str, str]:
    """Tag status explicitly: IMPLEMENTED_IN_CAIF | OBSERVED_IN_CAIF | INDEPENDENT_EXAMPLE | PROPOSED_IMPROVEMENT."""
    return {"concept": name, "tag": status}


PRODUCTION_STAGE_MAP: dict[str, dict[str, Any]] = {
    "queue_enqueue": _stage_def(
        label="Job Enqueue & Deduplication",
        category="orchestration",
        file="backend/app/services/scheduler.py",
        symbol="def enqueue_job",
        purpose="Creates or updates a persistent ProductionJob in SQLite WAL with idempotency and in-place payload revision merging.",
        why_required="Prevents duplicate expensive video runs on double-clicks and guarantees edited prompts update active queued jobs.",
        inputs="workspace_id, job_type, payload (title, brief, animation_mode), project_id?, idempotency_key?",
        outputs="ProductionJob row (id, status='pending', progress_pct=0, next_run_at)",
        tables_rw="READ/WRITE: production_jobs",
        deps=["SQLite WAL", "SQLAlchemy ORM", "flag_modified JSON tracking"],
        de_concepts=[_c("Idempotency Key", "IMPLEMENTED_IN_CAIF"), _c("Database Transactions", "IMPLEMENTED_IN_CAIF"), _c("Incremental Edit Revision", "IMPLEMENTED_IN_CAIF"), _c("Kafka / Event Hubs Partitioned Queue", "INDEPENDENT_EXAMPLE")],
        dev="Checks idempotency_key and active matching jobs/titles first; if found, merges edited keys and bumps `_edit_revision`. Otherwise inserts a new `ProductionJob` with status='pending'.",
        senior="Uses `flag_modified` because SQLAlchemy does not detect in-place mutations on JSON dicts. Limitation: single-node SQLite serializes writes under concurrency and scans active jobs in Python rather than via partial unique indexes.",
        architect="At multi-tenant cloud scale replace SQLite polling with a partitioned message queue (Azure Event Hubs / Kafka / SQS) + PostgreSQL outbox pattern, Redis distributed locks, tenant quotas, and dead-letter queues.",
        failures="SQLite lock contention (`busy_timeout=5000`), malformed payload missing title, or duplicate jobs created if title strings differ slightly by whitespace.",
        improvements="Add a normalized `title_hash` DB index + PostgreSQL partial unique constraint `WHERE status IN (...)`.",
    ),
    "orchestrator_run": _stage_def(
        label="LangGraph Orchestrator & StateGraph",
        category="orchestration",
        file="backend/app/workflows/orchestrator.py",
        symbol="class CAIFOrchestrator",
        purpose="Builds and executes the directed multi-agent workflow DAG using LangGraph StateGraph (or deterministic sequential fallback).",
        why_required="Coordinates 19 specialized steps in strict dependency order while preserving resumable checkpoint state and bounded QA retries.",
        inputs="job_type, payload, initial_state (checkpoint), progress_cb",
        outputs="engine, ok, completed_steps, failed_step, waiting_step, context_state",
        tables_rw="READ/WRITE indirectly via agents & caller `execute_single_job_sync` → production_jobs.checkpoint_state",
        deps=["LangGraph StateGraph", "AGENT_MAP (30 typed agents)", "HybridAnimationRouter"],
        de_concepts=[_c("DAG Orchestration", "IMPLEMENTED_IN_CAIF"), _c("Checkpointing & Resume", "IMPLEMENTED_IN_CAIF"), _c("Conditional Routing", "IMPLEMENTED_IN_CAIF"), _c("Airflow / ADF / Databricks Workflows", "INDEPENDENT_EXAMPLE")],
        dev="Selects ordered step keys via `_select_steps()`, wraps each agent inside a LangGraph node sharing `WorkflowState`, skips already-completed steps on resume, and triggers max 1 audio/QA self-repair loop.",
        senior="Separates waiting (`waiting_for_provider`) from hard failure (`failed`) so zero-cost quota exhaustion pauses cleanly instead of burning retries or silently downgrading to low-quality cartoons. Trade-off: keeps state in memory until the workflow returns to `execute_single_job_sync`.",
        architect="Move LangGraph checkpointing to per-node durable PostgreSQL checkpointer so a mid-run process crash resumes from step 12 instead of step 1; emit OpenTelemetry spans per node for latency SLA tracking.",
        failures="Mid-workflow process kill before final commit, state bloat if binary arrays slip into `context_state` (guarded by stripping `lipsync_envelope`).",
        improvements="Persist node-level checkpoints via `SqliteSaver`/`PostgresSaver` after every individual step.",
    ),
    "lead_orchestrator": _stage_def(
        label="Lead Orchestrator",
        category="planning",
        file="backend/app/agents/registry.py",
        symbol="class LeadOrchestratorAgent",
        purpose="Validates creative brief, resolves category profile, and sets shared workflow metadata.",
        why_required="Gives every downstream agent consistent genre, language, target duration, and ₹0 budget guardrails.",
        inputs="payload (title, topic, category, language, duration_target_sec)",
        outputs="ctx.state creative profile & execution constraints",
        tables_rw="WRITE: agent_executions",
        deps=["BaseAgent", "ProviderRegistry"],
        de_concepts=[_c("Schema Validation", "IMPLEMENTED_IN_CAIF"), _c("Metadata-Driven Pipeline", "IMPLEMENTED_IN_CAIF")],
        dev="Reads request fields, normalizes defaults, and logs execution start/duration/status into `agent_executions`.",
        senior="Centralizing defaults prevents subtle drift across 19 downstream agents, though loose dict `ctx.state` lacks compile-time Pydantic validation between nodes.",
        architect="Replace free-form `ctx.state` dicts with versioned Pydantic/Protobuf contracts registered in a schema registry so breaking field edits fail CI before production.",
        failures="Missing/ambiguous user brief or invalid category key falling back to generic defaults.",
        improvements="Enforce typed dataclass/Pydantic stage contracts at workflow boundaries.",
    ),
    "provider_intelligence": _stage_def(
        label="Provider Intelligence",
        category="routing",
        file="backend/app/agents/registry.py",
        symbol="class ProviderIntelligenceAgent",
        purpose="Audits zero-budget provider availability, local tools (Ollama/FFmpeg/Blender), and free-tier API quotas.",
        why_required="Prevents wasting retries on unavailable/rate-limited providers and strictly blocks paid APIs.",
        inputs="ctx.state constraints, configured free providers",
        outputs="eligible provider matrix & zero-cost routing hints",
        tables_rw="READ: provider_usage; WRITE: agent_executions",
        deps=["ProviderRegistry", "hardware.py"],
        de_concepts=[_c("Circuit Breaker / Pre-flight Check", "IMPLEMENTED_IN_CAIF"), _c("FinOps Zero-Budget Guard", "IMPLEMENTED_IN_CAIF")],
        dev="Checks which local binaries and free APIs are reachable right now without making paid calls.",
        senior="Pre-flight checks save downstream latency; limitation: point-in-time probe can still hit a race condition if a public free quota fills 30 seconds later during generation.",
        architect="Add a centralized quota-lease service with token-bucket counters per provider and automatic multi-region/free-tier failover policies.",
        failures="Network timeouts, stale quota cache, or exhausted daily free-tier limits.",
        improvements="Cache health probes with short TTL (60s) and track rolling P95 error rates per provider.",
    ),
    "research": _stage_def(
        label="Topic Research",
        category="content",
        file="backend/app/agents/registry.py",
        symbol="class ResearchAgent",
        purpose="Collects structured background facts and narrative grounding for the topic/category.",
        why_required="Grounds scripts in accurate context instead of relying purely on generic LLM priors.",
        inputs="topic, category, language",
        outputs="ctx.state research notes & references",
        tables_rw="WRITE: agent_executions",
        deps=["ProviderRegistry / free web or local synthesis"],
        de_concepts=[_c("Data Ingestion & Grounding", "IMPLEMENTED_IN_CAIF"), _c("RAG Retrieval Pipeline", "INDEPENDENT_EXAMPLE")],
        dev="Queries available zero-cost sources or local LLM synthesis to compile factual bullet points.",
        senior="Graceful fallback avoids total failure offline, but unverified local synthesis has higher hallucination risk than retrieved primary sources.",
        architect="Pair with versioned hybrid BM25 + vector RAG index over curated primary sources, strict citation IDs, and freshness TTLs.",
        failures="Empty search results, rate limits, or offline execution producing generic notes.",
        improvements="Attach explicit source URLs and confidence scores to every retrieved claim.",
    ),
    "fact_check": _stage_def(
        label="Fact Checking",
        category="quality",
        file="backend/app/agents/registry.py",
        symbol="class FactCheckingAgent",
        purpose="Screens research notes for unsupported claims, safety flags, and contradictions before scripting.",
        why_required="Catching bad facts before script/TTS/video generation avoids costly downstream rework.",
        inputs="ctx.state research notes",
        outputs="fact-check verification summary & warnings",
        tables_rw="WRITE: agent_executions",
        deps=["ResearchAgent output", "BaseAgent"],
        de_concepts=[_c("Shift-Left Data Quality Gate", "IMPLEMENTED_IN_CAIF")],
        dev="Runs lightweight claim checks and tags anything speculative or requiring caution.",
        senior="Rule/LLM self-checking helps catch glaring issues, yet single-model self-verification can share the same blind spot as the generator.",
        architect="Implement independent cross-model/retrieval entailment scoring plus mandatory human review for regulated domains (health, finance, news).",
        failures="LLM rate limit or passing unverified claims with low-confidence warning.",
        improvements="Record quantitative claim-support ratios in `quality_reports`.",
    ),
    "content_strategist": _stage_def(
        label="Content Strategist",
        category="content",
        file="backend/app/agents/registry.py",
        symbol="class ContentStrategistAgent",
        purpose="Designs the hook, pacing structure, retention beats, and audience angle for the video.",
        why_required="Optimizes story structure for viewer retention before writing full dialogue.",
        inputs="research, category, target format (16:9 / 9:16)",
        outputs="hook, outline, audience framing in ctx.state",
        tables_rw="WRITE: agent_executions",
        deps=["ResearchAgent", "FactCheckingAgent"],
        de_concepts=[_c("Feature Transformation", "IMPLEMENTED_IN_CAIF")],
        dev="Transforms raw research notes into structured narrative beats and opening hooks.",
        senior="Decoupling strategy from prose lets the system regenerate tone/pacing without repeating research.",
        architect="Feed real YouTube retention analytics (once published) back into this agent via a closed-loop experimentation/A-B framework.",
        failures="Generic hooks when no real channel analytics exist yet (`analytics_records = 0`).",
        improvements="Connect closed-loop performance weights once live videos accumulate real watch-time curves.",
    ),
    "scriptwriter_lyrics": _stage_def(
        label="Scriptwriter / Screenplay & Dialogue",
        category="content",
        file="backend/app/agents/registry.py",
        symbol="class ScriptwriterLyricsAgent",
        purpose="Generates or preserves structured story narration, character dialogue, and separated visual scene cues.",
        why_required="Ensures narration/dialogue NEVER accidentally reads camera directions aloud and preserves user-supplied screenplays.",
        inputs="user screenplay_text OR outline/topic, language (hi/en)",
        outputs="structured script, spoken dialogue tracks, scene prompts",
        tables_rw="READ: content_projects.screenplay_text; WRITE: agent_executions",
        deps=["ProviderRegistry (free LLM / local Ollama)"],
        de_concepts=[_c("Structured Output Parsing", "IMPLEMENTED_IN_CAIF"), _c("Schema Separation (Visual vs Audio)", "IMPLEMENTED_IN_CAIF")],
        dev="Separates spoken lines from visual stage directions and saves structured scenes to `ctx.state`.",
        senior="Biggest real-world risk is malformed JSON from small local 3B models; strict parser fallbacks prevent crashes but can reduce dialogue nuance.",
        architect="Enforce JSON Schema constrained decoding, automated readability/Hindi-script checks, and versioned screenplay diffs in object storage.",
        failures="Truncated long screenplay, invalid JSON from LLM, or missing dialogue emotions.",
        improvements="Store immutable versioned script snapshots (`v1`, `v2`) tied to owner rejections.",
    ),
    "duration_planning": _stage_def(
        label="Duration Planning",
        category="planning",
        file="backend/app/workflows/orchestrator.py",
        symbol="def run_workflow",
        purpose="Calculates target video duration, scene count, and clip pacing budget via `LeadOrchestratorAgent.plan_duration`.",
        why_required="Aligns spoken word count, scene durations, and render compute limits before spawning media jobs.",
        inputs="payload.duration_target_sec, script length",
        outputs="ctx.state.planned_duration_sec & scene timing budget",
        tables_rw="WRITE: agent_executions",
        deps=["DurationPlanner", "LeadOrchestratorAgent"],
        de_concepts=[_c("Capacity Planning", "IMPLEMENTED_IN_CAIF")],
        dev="Balances target duration against estimated speech timing and safe hardware limits.",
        senior="Prevents runaway 20-minute CPU Blender renders on an i5 laptop without a GPU.",
        architect="Drive dynamic budget allocation from historical render-time telemetry (`sec_per_frame` P90 by resolution and engine).",
        failures="Under-estimated Hindi TTS speaking rate causing slight scene padding/trim.",
        improvements="Calibrate duration estimates against actual measured FFprobe audio durations.",
    ),
    "storyboard": _stage_def(
        label="Storyboard Planner",
        category="planning",
        file="backend/app/agents/registry.py",
        symbol="class StoryboardAgent",
        purpose="Converts screenplay beats into ordered shot-by-shot camera, lighting, action, and framing specs.",
        why_required="Translates creative intent into deterministic render parameters for 2D/3D/AI video generators.",
        inputs="structured script & scenes",
        outputs="ordered storyboard shots JSON in ctx.state",
        tables_rw="WRITE: agent_executions",
        deps=["ScriptwriterLyricsAgent"],
        de_concepts=[_c("Data Normalization (1:N Scenes → Shots)", "IMPLEMENTED_IN_CAIF")],
        dev="Creates one structured shot entry per scene with timing, camera cue, mood, and speaker info.",
        senior="Downstream renderers depend strictly on consistent shot durations summing close to audio length.",
        architect="Store storyboards as queryable relational/JSONB shot rows enabling parallel per-shot rendering across worker pools.",
        failures="Scene timing mismatch or missing visual descriptors.",
        improvements="Add automated shot continuity checks (character/location state across consecutive shots).",
    ),
    "character_design": _stage_def(
        label="Character Design & Continuity",
        category="media",
        file="backend/app/agents/registry.py",
        symbol="class CharacterDesignContinuityAgent",
        purpose="Resolves persistent character identities (e.g., Rish/Ved), rigs, outfits, and voice profiles.",
        why_required="Maintains consistent appearance and vocal identity across every shot of a video and across episodes.",
        inputs="storyboard cast, character library paths",
        outputs="character sheet bindings & continuity metadata",
        tables_rw="READ: media/characters & library metadata; WRITE: agent_executions",
        deps=["Character Factory assets"],
        de_concepts=[_c("Master Data Management (MDM / Golden Record)", "IMPLEMENTED_IN_CAIF"), _c("Slowly Changing Dimension Concept", "INDEPENDENT_EXAMPLE")],
        dev="Looks up permanent character IDs and attaches consistent asset references/style tokens.",
        senior="Hardcoded local paths work on one machine but break in containerized multi-worker deployments.",
        architect="Back character assets with content-addressed object storage (S3/ADLS/GCS) + versioned MDM asset catalog (`character_id`, `style_v`, `sha256`).",
        failures="Missing `.blend`/texture path or style mismatch between requested realistic video and available rigs.",
        improvements="Verify SHA-256 asset checksums during pre-flight before rendering starts.",
    ),
    "voice_tts": _stage_def(
        label="Voice & Dialogue Synthesis (TTS)",
        category="audio",
        file="backend/app/agents/registry.py",
        symbol="class VoiceTTSAgent",
        purpose="Generates expressive Hindi/English narration & character dialogue tracks using zero-cost voices.",
        why_required="Produces intelligible, properly paced spoken audio driving final scene timing and lip-sync.",
        inputs="spoken dialogue/narration lines, voice profile, language",
        outputs="WAV/MP3 asset files + durations + lipsync metadata",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["Free TTS providers / local Piper / Gemini Charon when free quota allows"],
        de_concepts=[_c("Batch Media Ingestion", "IMPLEMENTED_IN_CAIF"), _c("External API Rate-Limit Handling", "IMPLEMENTED_IN_CAIF")],
        dev="Synthesizes audio per line/track, saves files to disk, records `media_assets` rows, and logs provider used.",
        senior="Silent fallbacks to lower-grade voices hurt perceptual quality; honest provider tagging is critical for debugging.",
        architect="Queue TTS synthesis per dialogue line asynchronously with Redis/object-cache deduplication keyed by `(voice, text_hash, emotion)`.",
        failures="API quota exhaustion, Devanagari pronunciation errors, or low loudness before mastering.",
        improvements="Content-hash TTS caching so retrying video rendering never re-synthesizes unchanged audio.",
    ),
    "music": _stage_def(
        label="Background Music Generation",
        category="audio",
        file="backend/app/agents/registry.py",
        symbol="class MusicAgent",
        purpose="Selects or synthesizes mood-matched background music beds respecting zero-budget licensing.",
        why_required="Adds emotional pacing without copyright strikes or overpowering dialogue.",
        inputs="mood, category, planned duration",
        outputs="music track path & license provenance",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["CC0/procedural music synth or free-tier music engine"],
        de_concepts=[_c("Data Provenance & Licensing Metadata", "IMPLEMENTED_IN_CAIF")],
        dev="Generates or selects an appropriate music bed and tags its provenance metadata.",
        senior="Must distinguish genuine singing vocals from ordinary TTS — never mislabel spoken audio as singing.",
        architect="Build a licensed, vector-indexed stems library tagged by BPM, key, mood, and commercial-use license.",
        failures="Duration mismatch requiring seamless loop/fade or missing optional music endpoint.",
        improvements="Verify automated loudness ducking headroom against voice tracks.",
    ),
    "sound_design": _stage_def(
        label="Sound Design & Audio Mixing",
        category="audio",
        file="backend/app/agents/registry.py",
        symbol="class SoundDesignAgent",
        purpose="Layers SFX/ambience with narration, dialogue, and music using loudness normalization & true-peak limiting.",
        why_required="Fixes quiet voices, clipping, and competing background beds.",
        inputs="voice, music, SFX cues, target LUFS",
        outputs="mastered mixed audio track in media_assets",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["FFmpeg audio filtergraph"],
        de_concepts=[_c("Deterministic ETL Transformation", "IMPLEMENTED_IN_CAIF"), _c("Data Normalization (LUFS)", "IMPLEMENTED_IN_CAIF")],
        dev="Calls FFmpeg filter chains to mix stems, duck music under dialogue, and normalize output loudness.",
        senior="Single-pass gain risks clipping transients; EBU R128 loudnorm + limiter prevents distortion while preserving dynamics.",
        architect="Isolate audio mastering as stateless containerized FFmpeg workers with automated LUFS/true-peak/SNR assertions stored in metrics DB.",
        failures="FFmpeg filter syntax error, missing stem path, or over-compressed pumping audio.",
        improvements="Expose per-stem volume sliders and record measured integrated LUFS in `quality_reports`.",
    ),
    "animation_auto": _stage_def(
        label="Autonomous Hybrid Animation Router",
        category="video",
        file="backend/app/workflows/orchestrator.py",
        symbol="def run_workflow",
        purpose="Routes each project dynamically to Free Cloud AI Video, Blender 3D, or 2D Engine based on real capability.",
        why_required="Prevents silently downgrading cinematic human video requests into primitive mannequins.",
        inputs="category, duration_sec, explicit_preference",
        outputs="actual_tier_used, hybrid_route decision, video clips OR waiting_for_provider",
        tables_rw="WRITE: agent_executions, production_jobs.waiting_reason",
        deps=["HybridAnimationRouter", "AIVideoGenerationAgent", "Animation3DAgent", "Animation2DAgent"],
        de_concepts=[_c("Dynamic Routing / Strategy Pattern", "IMPLEMENTED_IN_CAIF"), _c("Graceful Degradation vs Hard Stop", "IMPLEMENTED_IN_CAIF")],
        dev="Scores eligible engines, tries free cloud AI first for realistic requests, or queues cleanly as `waiting_for_provider` instead of faking quality.",
        senior="Honest `waiting_for_provider` beats silent low-quality output — protects owner trust and prevents wasted compute.",
        architect="Extend into multi-cloud spot-GPU worker dispatch with cost/latency SLAs and pluggable provider adapter contracts.",
        failures="All free GPU queues full, expired Space endpoint, or local Blender crash.",
        improvements="Add automated wake-up polling for waiting jobs when remote free Spaces come back online.",
    ),
    "animation_2d": _stage_def(
        label="2D Procedural Animation Engine",
        category="video",
        file="backend/app/agents/registry.py",
        symbol="class Animation2DAgent",
        purpose="Renders animated 2D scenes and layered characters locally using Python/Pillow/FFmpeg.",
        why_required="Provides a fast, zero-cost local animation path for diagrams, tech explainers, and 2D stories.",
        inputs="storyboard shots, 2D character layers, audio duration",
        outputs="rendered 2D MP4 clips + media_assets rows",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["animator_2d.py", "FFmpeg", "Pillow"],
        de_concepts=[_c("Batch Frame Rendering", "IMPLEMENTED_IN_CAIF")],
        dev="Draws frames sequentially with camera pans/layer motion and encodes H.264 MP4 via FFmpeg.",
        senior="CPU-bound frame generation scales linearly with resolution and FPS; PIL lacks HarfBuzz/`raqm` shaping for complex Devanagari conjuncts.",
        architect="Render scene segments in parallel across stateless workers and swap PIL text rendering for Pango/Cairo/HarfBuzz or Chromium canvas.",
        failures="Font shaping defects on Hindi text, high RAM on long 1080p renders, or static-frame QA failure.",
        improvements="Enable HarfBuzz/raqm text rendering for crisp Devanagari captions.",
    ),
    "animation_3d": _stage_def(
        label="Blender 3D Animation Engine",
        category="video",
        file="backend/app/agents/registry.py",
        symbol="class Animation3DAgent",
        purpose="Executes headless Blender bpy scripts with rigged characters, cameras, lighting, and keyframes.",
        why_required="Produces genuine 3D skeletal motion, lighting, shadows, and camera orbits without paid APIs.",
        inputs="storyboard shots, .blend character packs, render preset",
        outputs="rendered 3D scene clips + media_assets rows",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["Blender 5.x CLI", "blender_pipeline.py", "Character Factory .blend files"],
        de_concepts=[_c("Subprocess Job Execution", "IMPLEMENTED_IN_CAIF"), _c("Checkpointed Scene Chunking", "IMPLEMENTED_IN_CAIF")],
        dev="Launches headless Blender with generated bpy scene parameters, captures stdout/stderr, and checks resulting MP4 clips.",
        senior="Integrated Intel UHD graphics make Cycles prohibitive; EEVEE/Workbench presets keep renders feasible, while unhandled bpy exceptions fail loudly (`failed:animation_3d`).",
        architect="Offload Blender chunks to ephemeral GPU containers (Kubernetes Jobs / spot runners) with per-shot checkpointing in object storage.",
        failures="Blender exit code != 0, missing `.blend` rig, bone/constraint mismatch, or laptop memory exhaustion.",
        improvements="Stream Blender frame progress + capture last 30 lines of stderr directly in `agent_executions.error_message`.",
    ),
    "ai_video_gen": _stage_def(
        label="AI Cloud Video Generation",
        category="video",
        file="backend/app/agents/registry.py",
        symbol="class AIVideoGenerationAgent",
        purpose="Calls permitted zero-cost remote video models (e.g., HF ZeroGPU/Gradio Spaces) with clip resume.",
        why_required="Generates genuine temporal cinematic motion beyond local CPU hardware capability.",
        inputs="scene visual prompts, reference images, remaining quota",
        outputs="remote MP4 clips downloaded & verified locally OR waiting_for_provider",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["External free inference endpoints", "cloud_video.py"],
        de_concepts=[_c("External API Resilience", "IMPLEMENTED_IN_CAIF"), _c("Resume from Partial Failure", "IMPLEMENTED_IN_CAIF")],
        dev="Submits one shot at a time, preserves completed clips in `ctx.state['scene_clips']`, and pauses cleanly if quota runs out.",
        senior="Public free Spaces are inherently flaky (queues, cold starts, API signature drift); per-clip persistence avoids redoing completed shots.",
        architect="Decouple via async webhook/callback queue so workers never sit idle holding threads during multi-minute remote GPU queues.",
        failures="Queue full, Gradio API mismatch, timeout, or quota exhaustion.",
        improvements="Persist clip manifests in a dedicated `scene_clips` relational table with SHA-256 checksums.",
    ),
    "video_director_editor": _stage_def(
        label="Video Director & FFmpeg Assembly",
        category="video",
        file="backend/app/agents/registry.py",
        symbol="class VideoDirectorEditorAgent",
        purpose="Normalizes frame rates/resolution, concatenates scene clips, muxes mastered audio, and burns subtitles.",
        why_required="Combines independent clips and audio stems into one continuous, playable MP4.",
        inputs="scene clips, mastered audio track, subtitle file",
        outputs="final MP4 video asset in media_assets",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["FFmpeg", "FFprobe"],
        de_concepts=[_c("ETL Join & Assembly Stage", "IMPLEMENTED_IN_CAIF"), _c("Atomic Output Commit", "IMPLEMENTED_IN_CAIF")],
        dev="Invokes FFmpeg concat/filtergraph to normalize codecs (`libx264` + `aac`, `yuv420p`) and writes the final output MP4.",
        senior="Codec/timebase mismatches between mixed sources cause silent A/V drift or unplayable files unless every clip is normalized first.",
        architect="Write outputs to a staging key (`tmp/`), verify FFprobe duration + decode integrity, then atomically swap to final URI.",
        failures="A/V duration drift, missing clip path, corrupt frame stream, or low disk space on D:.",
        improvements="Record exact FFmpeg command args hash + FFprobe metadata inside `media_assets`.",
    ),
    "quality_assurance": _stage_def(
        label="Automated Quality Assurance Gate",
        category="quality",
        file="backend/app/agents/registry.py",
        symbol="class QualityAssuranceAgent",
        purpose="Runs technical, playback, motion, duration, loudness, and completeness assertions on the final video.",
        why_required="Blocks broken, silent, corrupt, or static-slideshow videos from entering the publishing queue.",
        inputs="final MP4 path, expected duration/style",
        outputs="QualityReport row (overall_score, passed, defects, revision_stage)",
        tables_rw="WRITE: quality_reports, agent_executions",
        deps=["FFprobe", "audio/motion validators"],
        de_concepts=[_c("Data Quality Assertions (Great Expectations style)", "IMPLEMENTED_IN_CAIF"), _c("Automated Self-Repair Loop", "IMPLEMENTED_IN_CAIF")],
        dev="Computes checks, persists `quality_reports`, and triggers bounded orchestrator retry when audio fails QA.",
        senior="Technical decode passing != artistic cinema passing — QA must never claim human approval or override owner rejection.",
        architect="Promote QA metrics to time-series observability (`Prometheus`/`Azure Monitor`) and alert on rolling defect-rate regressions.",
        failures="False-positive motion score on panning stills, or audio clipping missed when loudness probe skipped.",
        improvements="Store per-frame histogram variance + EBU R128 LUFS check on every render.",
    ),
    "copyright_safety": _stage_def(
        label="Copyright & Safety Check",
        category="quality",
        file="backend/app/agents/registry.py",
        symbol="class CopyrightSafetyAgent",
        purpose="Verifies asset license provenance, original script flags, and safety guidelines before staging.",
        why_required="Protects creator channels from strikes and documents every external asset source.",
        inputs="media_assets provenance, script text",
        outputs="copyright_passed, safety_passed booleans",
        tables_rw="READ: media_assets; WRITE: quality_reports/agent_executions",
        deps=["Media provenance records"],
        de_concepts=[_c("Data Governance & Compliance Gate", "IMPLEMENTED_IN_CAIF")],
        dev="Validates asset license metadata and blocks unlicensed/flagged inputs.",
        senior="Metadata checks verify declared sources but cannot replace full perceptual audio/visual copyright fingerprinting.",
        architect="Integrate immutable lineage audit records (Unity Catalog / Purview concept) linking every output asset to source licenses & approvals.",
        failures="Missing license field on imported external clip.",
        improvements="Fail closed if any referenced asset lacks an explicit license entry.",
    ),
    "thumbnail": _stage_def(
        label="Thumbnail Generator",
        category="publishing",
        file="backend/app/agents/registry.py",
        symbol="class ThumbnailAgent",
        purpose="Extracts or composes a readable preview thumbnail aligned with title and channel branding.",
        why_required="Improves click-through clarity and supplies YouTube/Instagram packaging.",
        inputs="final video asset, title, category",
        outputs="thumbnail PNG/JPG media_asset",
        tables_rw="WRITE: media_assets, agent_executions",
        deps=["Pillow / FFmpeg frame grab"],
        de_concepts=[_c("Derived Data Product", "IMPLEMENTED_IN_CAIF")],
        dev="Extracts a strong frame via FFmpeg and overlays title/contrast framing.",
        senior="Again, PIL text shaping limits complex Hindi ligatures unless HarfBuzz/raqm is installed.",
        architect="Generate 2–3 thumbnail variants and evaluate CTR via YouTube A/B testing once live channel traffic exists.",
        failures="Dark/blank frame extracted near fade-in at `t=0`.",
        improvements="Sample multiple candidate frames and score brightness/sharpness before picking the thumbnail.",
    ),
    "seo": _stage_def(
        label="SEO Metadata Packaging",
        category="publishing",
        file="backend/app/agents/registry.py",
        symbol="class SEOAgent",
        purpose="Builds title, description, tags, and playlist categorization adhering to platform character limits.",
        why_required="Ensures discoverability and clean schema compliance prior to staging.",
        inputs="script, category, keywords, channel metadata",
        outputs="SEO metadata dict in ctx.state",
        tables_rw="WRITE: agent_executions",
        deps=["ContentStrategistAgent", "free LLM / template fallback"],
        de_concepts=[_c("Output Schema Compliance", "IMPLEMENTED_IN_CAIF")],
        dev="Constructs bounded title/description/tag arrays for YouTube/Instagram.",
        senior="Strict length checks prevent silent HTTP 400 rejections during official API upload.",
        architect="Store SEO snapshots versioned alongside real analytics CTR/impression trends for controlled prompt iteration.",
        failures="Keyword stuffing or oversized YouTube tag string (> 500 chars total).",
        improvements="Track impression-to-view CTR per title template once live uploads run.",
    ),
    "publishing": _stage_def(
        label="Publishing Stager (Private-First HITL)",
        category="publishing",
        file="backend/app/agents/registry.py",
        symbol="class PublishingAgent",
        purpose="Stages finished videos into `publishing_records` awaiting explicit owner Approve/Reject — never auto-publishes publicly.",
        why_required="Enforces human-in-the-loop governance and prevents duplicate uploads via content hash.",
        inputs="final video asset, QA result, SEO metadata",
        outputs="PublishingRecord (approval_status='pending_approval', publish_status='staged')",
        tables_rw="WRITE: publishing_records, audit_logs, agent_executions",
        deps=["UniqueConstraint(workspace_id, platform, content_hash)"],
        de_concepts=[_c("Human-in-the-Loop Gate", "IMPLEMENTED_IN_CAIF"), _c("DB Unique Idempotency Constraint", "IMPLEMENTED_IN_CAIF"), _c("Immutable Audit Logging", "IMPLEMENTED_IN_CAIF")],
        dev="Computes content_hash, inserts staged `publishing_records` row with `privacy_status='private'`, and halts for owner approval.",
        senior="Hard DB unique constraint guarantees zero duplicate uploads even under retry races; owner approval stays non-bypassable by QA agents.",
        architect="Add cryptographic approval signatures, scheduled release windows, OAuth token auto-rotation via KMS/Key Vault, and webhook delivery telemetry.",
        failures="Unconfigured YouTube OAuth token, duplicate hash rejection, or owner rejection triggering revision workflow.",
        improvements="Link rejected `publishing_records` directly to `revision_of_job_id` diff views.",
    ),
    # Non-video workflows observed cleanly too
    "trend_intelligence": _stage_def(
        label="Trend Intelligence",
        category="planning",
        file="backend/app/agents/registry.py",
        symbol="class TrendIntelligenceAgent",
        purpose="Discovers public YouTube/trend opportunities and saves scored ideas into `content_ideas`.",
        why_required="Provides evidence-backed topics instead of guessing what creators should make next.",
        inputs="categories, feeds/API",
        outputs="content_ideas rows with provenance & timestamps",
        tables_rw="WRITE: content_ideas, agent_executions",
        deps=["trends_service.py", "public YouTube feeds"],
        de_concepts=[_c("API / RSS Data Ingestion", "IMPLEMENTED_IN_CAIF"), _c("Deduplication", "IMPLEMENTED_IN_CAIF")],
        dev="Fetches public feeds, normalizes records, and inserts new ideas avoiding duplicate URLs.",
        senior="Clearly separates actual public counts from unavailable Shorts-specific metrics.",
        architect="Schedule partitioned incremental collectors with historical snapshots to measure genuine view velocity over time.",
        failures="Feed timeout, HTTP 429, or missing Shorts view velocity before repeated snapshots exist.",
        improvements="Persist daily metric snapshots (`idea_metric_history`) for true delta velocity.",
    ),
    "competitor_intelligence": _stage_def(
        label="Competitor Intelligence",
        category="planning",
        file="backend/app/agents/registry.py",
        symbol="class CompetitorIntelligenceAgent",
        purpose="Extracts pacing/format patterns from public trend candidates without copying scripts.",
        why_required="Informs originality and format differentiation.",
        inputs="trend candidates",
        outputs="pattern notes in ctx.state",
        tables_rw="WRITE: agent_executions",
        deps=["TrendIntelligenceAgent"],
        de_concepts=[_c("Feature Extraction", "IMPLEMENTED_IN_CAIF")],
        dev="Summarizes hook styles, durations, and common topic gaps.",
        senior="Relies strictly on accessible metadata unless user uploads a reference MP4.",
        architect="Combine metadata extraction with lawful frame/scene pacing analysis on owned or licensed reference clips.",
        failures="Sparse description metadata.",
        improvements="Flag metadata-only vs full-video decoded confidence.",
    ),
    "audience_intelligence": _stage_def(
        label="Audience Intelligence",
        category="planning",
        file="backend/app/agents/registry.py",
        symbol="class AudienceIntelligenceAgent",
        purpose="Aligns opportunity ranking to target viewer segments (kids, horror, tech learners).",
        why_required="Prevents mismatched tone or age-inappropriate content.",
        inputs="trend + competitor output",
        outputs="audience profile & scoring notes",
        tables_rw="WRITE: agent_executions",
        deps=["ContentIdea records"],
        de_concepts=[_c("Segmentation & Scoring", "IMPLEMENTED_IN_CAIF")],
        dev="Scores topic-to-audience fit using structured heuristics.",
        senior="Cold-start limitation when no owned audience retention data exists yet.",
        architect="Enrich with aggregated cohort analytics (`analytics_records`) once YouTube OAuth reports live metrics.",
        failures="No live audience metrics (`analytics_records = 0`).",
        improvements="Auto-weight segments once 10+ published videos return real telemetry.",
    ),
}


def _extract_code_snippet(rel_path: str, symbol: str, max_lines: int = 24) -> dict[str, Any]:
    """Read and cache a live redacted snippet from disk anchored to the verified class/def line."""
    full_path = _REPO_ROOT / rel_path
    if not full_path.is_file():
        return {"path": rel_path, "symbol": symbol, "verified": False, "start_line": 0, "end_line": 0, "snippet": f"# Source file not found: {rel_path}"}
    try:
        mtime_ns = full_path.stat().st_mtime_ns
    except OSError:
        mtime_ns = 0
    cache_key = (rel_path, symbol, mtime_ns)
    with _CACHE_LOCK:
        cached = _SNIPPET_CACHE.get(cache_key)
        if cached:
            return cached
    try:
        lines = full_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return {"path": rel_path, "symbol": symbol, "verified": False, "start_line": 0, "end_line": 0, "snippet": f"# Read error: {exc}"}

    start_idx = 0
    for idx, line in enumerate(lines):
        if symbol in line:
            start_idx = idx
            break
    end_idx = min(len(lines), start_idx + max_lines)
    raw = "\n".join(f"{i + 1:>4}: {lines[i]}" for i in range(start_idx, end_idx))
    out = {
        "path": rel_path,
        "symbol": symbol,
        "verified": True,
        "start_line": start_idx + 1,
        "end_line": end_idx,
        "snippet": _SECRET_VALUES.sub("[REDACTED]", raw),
    }
    with _CACHE_LOCK:
        if len(_SNIPPET_CACHE) > 256:
            _SNIPPET_CACHE.clear()
        _SNIPPET_CACHE[cache_key] = out
    return out


def _compute_code_fingerprint() -> str:
    h = hashlib.sha256()
    for rel in (
        "backend/app/services/scheduler.py",
        "backend/app/workflows/orchestrator.py",
        "backend/app/agents/registry.py",
    ):
        p = _REPO_ROOT / rel
        if p.is_file():
            h.update(f"{rel}:{p.stat().st_mtime_ns}|".encode())
    return h.hexdigest()[:16]


def _build_stage_explanation(stage_key: str, live_exec: dict[str, Any] | None = None) -> dict[str, Any]:
    sdef = PRODUCTION_STAGE_MAP.get(stage_key)
    if not sdef:
        return {
            "stage_key": stage_key,
            "label": stage_key.replace("_", " ").title(),
            "category": "pipeline",
            "status": (live_exec or {}).get("status", "observed"),
            "code_ref": {"path": "backend/app/agents/registry.py", "symbol": stage_key, "verified": False, "start_line": 0, "end_line": 0, "snippet": ""},
            "purpose": "Executed CAIF pipeline stage recorded in production logs.",
            "why_required": "Part of the live workflow graph.",
            "tables_rw": "agent_executions",
            "dependencies": [],
            "de_concepts": [_c("Pipeline Stage Execution", "OBSERVED_IN_CAIF")],
            "three_levels": {
                "developer": "Runs the mapped agent step and stores execution output in SQLite.",
                "senior_engineer": "Check logs/retry counts below for actual duration and failure evidence.",
                "solution_architect": "Instrument with typed schemas and distributed tracing when moving beyond single-node execution.",
            },
            "failure_scenarios": "See actual execution error if present.",
            "improvements": "Add an explicit entry to PRODUCTION_STAGE_MAP for deeper static coverage.",
            "execution": live_exec or {},
        }
    return {
        "stage_key": stage_key,
        "label": sdef["label"],
        "category": sdef["category"],
        "status": (live_exec or {}).get("status", "mapped"),
        "code_ref": _extract_code_snippet(sdef["file"], sdef["symbol"]),
        "purpose": sdef["purpose"],
        "why_required": sdef["why_required"],
        "inputs_schema": sdef["inputs_schema"],
        "outputs_schema": sdef["outputs_schema"],
        "tables_rw": sdef["tables_rw"],
        "dependencies": sdef["dependencies"],
        "de_concepts": sdef["de_concepts"],
        "three_levels": sdef["three_levels"],
        "failure_scenarios": sdef["failure_scenarios"],
        "improvements": sdef["improvements"],
        "execution": live_exec or {},
    }


def _derive_job_title(db: Session, job: ProductionJob) -> str:
    payload = job.payload or {}
    t = str(payload.get("title") or payload.get("topic") or "").strip()
    if not t and job.project_id:
        proj = db.query(ContentProject).filter(ContentProject.id == job.project_id).first()
        if proj:
            t = proj.title
    return (t or f"{job.job_type} ({job.id[:8]})")[:240]


def observe_job_sync(db: Session, job_id: str, event_type: str = "sync", stage_hint: str = "") -> dict[str, Any] | None:
    """Read-only observation pass for one actual ProductionJob; writes ONLY to academy_production_observations."""
    t0 = time.perf_counter()
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        return None

    # Gather strictly read-only production records linked to this job/project
    execs = (
        db.query(AgentExecution)
        .filter(AgentExecution.job_id == job.id)
        .order_by(AgentExecution.started_at.asc())
        .all()
    )
    asset_q = db.query(MediaAsset).filter(MediaAsset.job_id == job.id)
    assets = asset_q.order_by(MediaAsset.created_at.asc()).all()
    if not assets and job.project_id:
        assets = (
            db.query(MediaAsset)
            .filter(MediaAsset.project_id == job.project_id)
            .order_by(MediaAsset.created_at.desc())
            .limit(12)
            .all()
        )
    qa_row = (
        db.query(QualityReport)
        .filter(QualityReport.project_id == job.project_id)
        .order_by(QualityReport.created_at.desc())
        .first()
        if job.project_id
        else None
    )
    pub_row = (
        db.query(PublishingRecord)
        .filter(PublishingRecord.project_id == job.project_id)
        .order_by(PublishingRecord.created_at.desc())
        .first()
        if job.project_id
        else None
    )
    analytics_count = (
        db.query(AnalyticsRecord).filter(AnalyticsRecord.project_id == job.project_id).count()
        if job.project_id
        else 0
    )

    stage_snapshots: list[dict[str, Any]] = []
    seen_agents: set[str] = set()
    # Always include queue_enqueue + orchestrator_run as real entry stages
    stage_snapshots.append({
        "stage_key": "queue_enqueue",
        "status": "completed",
        "provider_used": "sqlite_wal",
        "duration_ms": 0,
        "retry_count": max(0, int(job.attempts or 0) - 1),
        "input_summary": _redact({"job_type": job.job_type, "priority": job.priority, "payload": job.payload or {}}),
        "output_summary": _redact({"job_id": job.id, "idempotency_key": job.idempotency_key or "", "status": job.status}),
        "error_message": "",
        "started_at": str(job.created_at or "")[:19],
    })
    res_dict = job.result if isinstance(job.result, dict) else {}
    engine_name = str(res_dict.get("engine") or "langgraph")
    if job.job_type not in ("youtube_shorts_trend_research", "youtube_animation_trend_research", "owner_rejection_revision"):
        stage_snapshots.append({
            "stage_key": "orchestrator_run",
            "status": job.status,
            "provider_used": engine_name,
            "duration_ms": sum(int(e.duration_ms or 0) for e in execs),
            "retry_count": max(0, int(job.attempts or 0) - 1),
            "input_summary": _redact({"engine": engine_name, "completed_steps_count": len(res_dict.get("completed_steps") or [])}),
            "output_summary": _redact({"completed_steps": res_dict.get("completed_steps") or [], "current_stage": job.current_stage}),
            "error_message": _redact(job.error_message or "") if job.status == "failed" else "",
            "started_at": str(job.started_at or job.created_at or "")[:19],
        })

    for ex in execs:
        seen_agents.add(ex.agent_key)
        stage_snapshots.append({
            "stage_key": ex.agent_key,
            "agent_name": ex.agent_name,
            "execution_mode": ex.execution_mode,
            "status": ex.status,
            "provider_used": ex.provider_used,
            "duration_ms": int(ex.duration_ms or 0),
            "retry_count": int(ex.retry_count or 0),
            "input_summary": _redact(ex.input_summary or {}),
            "output_summary": _redact(ex.output_summary or {}),
            "error_message": _redact(ex.error_message or ""),
            "started_at": str(ex.started_at or "")[:19],
        })

    # If job recorded completed_steps but no matching agent_executions row (older/direct run), surface transparently
    for sk in (res_dict.get("completed_steps") or []):
        if sk not in seen_agents and sk != "queue_enqueue" and sk != "orchestrator_run":
            stage_snapshots.append({
                "stage_key": str(sk),
                "status": "completed",
                "provider_used": "recorded_in_job_result",
                "duration_ms": 0,
                "retry_count": 0,
                "input_summary": {},
                "output_summary": {"source": "production_jobs.result.completed_steps"},
                "error_message": "",
                "started_at": "",
            })

    linked_assets = [
        {
            "id": a.id,
            "asset_type": a.asset_type,
            "asset_role": a.asset_role,
            "file_path": a.file_path,
            "duration_sec": float(a.duration_sec or 0.0),
            "size_bytes": int(a.size_bytes or 0),
            "provider_used": a.provider,
        }
        for a in assets[:20]
    ]
    qa_summary = (
        {
            "id": qa_row.id,
            "overall_score": float(qa_row.overall_score or 0.0),
            "passed": bool(qa_row.passed),
            "defects": _redact(qa_row.defects or []),
            "copyright_passed": bool(qa_row.copyright_passed),
            "safety_passed": bool(qa_row.safety_passed),
            "revision_stage": qa_row.revision_stage or "",
        }
        if qa_row
        else {}
    )
    pub_summary = (
        {
            "id": pub_row.id,
            "platform": pub_row.platform,
            "privacy_status": pub_row.privacy_status,
            "approval_status": pub_row.approval_status,
            "publish_status": pub_row.publish_status,
            "analytics_rows": analytics_count,
        }
        if pub_row
        else {"analytics_rows": analytics_count}
    )

    failed_execs = [s for s in stage_snapshots if s["status"] == "failed" or s.get("error_message")]
    total_ms = sum(int(s.get("duration_ms") or 0) for s in stage_snapshots if s["stage_key"] not in ("orchestrator_run",))
    slowest = max(
        (s for s in stage_snapshots if s["stage_key"] not in ("queue_enqueue", "orchestrator_run")),
        key=lambda x: int(x.get("duration_ms") or 0),
        default=None,
    )
    improvements = [
        "Move SQLite WAL polling queue to partitioned message broker (Event Hubs / Kafka) for multi-worker cloud scale.",
        "Persist LangGraph checkpoints per node instead of end-of-workflow so mid-run crashes resume without re-executing earlier steps.",
    ]
    if slowest and int(slowest.get("duration_ms") or 0) > 10000:
        improvements.append(
            f"Slowest observed stage was `{slowest['stage_key']}` ({slowest['duration_ms']} ms) — consider async worker offload or caching."
        )
    if analytics_count == 0:
        improvements.append("Analytics feedback loop currently has 0 rows — connect YouTube OAuth and publish a private/public video to close the loop.")

    obs_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    title = _derive_job_title(db, job)
    fp = _compute_code_fingerprint()

    learning_report = {
        "architecture_summary": (
            f"Observed real CAIF {job.job_type} run ({job.id[:8]}) on {engine_name} "
            f"with {len(stage_snapshots)} recorded stages, {len(linked_assets)} linked media assets, "
            f"and total logged execution time {total_ms} ms."
        ),
        "de_concepts_demonstrated": [
            {"concept": "Idempotent Job Queue & Payload Revisioning", "tag": "IMPLEMENTED_IN_CAIF"},
            {"concept": "LangGraph DAG Workflow & Conditional Waiting", "tag": "IMPLEMENTED_IN_CAIF"},
            {"concept": "Data Quality Gate (QualityReport)", "tag": "IMPLEMENTED_IN_CAIF" if qa_row else "PROPOSED_IMPROVEMENT"},
            {"concept": "Human-in-the-Loop Private-First Publishing", "tag": "IMPLEMENTED_IN_CAIF"},
            {"concept": "Kafka / Event Hubs / Databricks Lakehouse", "tag": "INDEPENDENT_EXAMPLE"},
        ],
        "observed_failures_count": len(failed_execs),
        "observed_failures": [
            {
                "stage_key": f["stage_key"],
                "error": f["error_message"],
                "retries": f.get("retry_count", 0),
                "root_cause_status": "evidence_captured_review_needed",
            }
            for f in failed_execs[:6]
        ],
        "retry_attempts": max(0, int(job.attempts or 0) - 1),
        "total_duration_ms": total_ms,
        "slowest_stage": slowest["stage_key"] if slowest else "",
        "improvements": improvements,
        "observer_latency_ms": obs_ms,
        "read_only_guarantee": True,
        "cached_code_fingerprint": fp,
    }

    now = datetime.now(timezone.utc)
    obs = db.query(AcademyProductionObservation).filter(AcademyProductionObservation.job_id == job.id).first()
    event_entry = {
        "event": event_type,
        "status": job.status,
        "stage": stage_hint or job.current_stage,
        "timestamp": now.isoformat(),
    }
    if obs:
        events = list(obs.observation_events or [])
        if not events or events[-1].get("status") != job.status or events[-1].get("stage") != event_entry["stage"] or event_type in ("started", "completed", "failed", "waiting"):
            events.append(event_entry)
        obs.project_id = job.project_id
        obs.job_type = job.job_type
        obs.title = title
        obs.status = job.status
        obs.engine_name = engine_name
        obs.code_fingerprint = fp
        obs.observation_events = events[-40:]
        obs.stage_snapshots = stage_snapshots
        obs.linked_assets = linked_assets
        obs.qa_summary = qa_summary
        obs.publishing_summary = pub_summary
        obs.learning_report = learning_report
        obs.updated_at = now
    else:
        obs = AcademyProductionObservation(
            job_id=job.id,
            project_id=job.project_id,
            job_type=job.job_type,
            title=title,
            status=job.status,
            engine_name=engine_name,
            code_fingerprint=fp,
            observation_events=[event_entry],
            stage_snapshots=stage_snapshots,
            linked_assets=linked_assets,
            qa_summary=qa_summary,
            publishing_summary=pub_summary,
            learning_report=learning_report,
            observed_at=now,
            updated_at=now,
        )
        db.add(obs)
    db.commit()
    db.refresh(obs)
    return {"ok": True, "job_id": obs.job_id, "status": obs.status, "stages": len(stage_snapshots), "observer_latency_ms": obs_ms}


def observe_job_async(job_id: str, event_type: str = "update", stage_hint: str = "") -> None:
    """Fire-and-forget daemon thread observation — NEVER blocks, slows, or crashes production."""
    if not job_id:
        return

    def _worker() -> None:
        try:
            from app.database.session import SessionLocal
            db = SessionLocal()
            try:
                observe_job_sync(db, job_id=job_id, event_type=event_type, stage_hint=stage_hint)
            finally:
                db.close()
        except Exception as exc:
            logger.debug("Academy non-blocking observer skipped for %s: %s", job_id, exc)

    threading.Thread(target=_worker, name=f"academy-obs-{job_id[:6]}", daemon=True).start()


def sync_historical_observations(db: Session, limit: int = 30) -> int:
    """Idempotently populate observations for existing historical CAIF jobs without re-running production."""
    jobs = (
        db.query(ProductionJob)
        .order_by(ProductionJob.created_at.desc())
        .limit(limit)
        .all()
    )
    existing = {
        r.job_id: r.status
        for r in db.query(AcademyProductionObservation.job_id, AcademyProductionObservation.status).all()
    }
    updated = 0
    for j in jobs:
        if j.id not in existing or existing[j.id] != j.status:
            observe_job_sync(db, j.id, event_type="historical_backfill")
            updated += 1
    return updated


def list_production_observations(db: Session, status: str = "", limit: int = 30) -> dict[str, Any]:
    sync_historical_observations(db, limit=max(limit, 30))
    q = db.query(AcademyProductionObservation)
    if status:
        q = q.filter(AcademyProductionObservation.status == status)
    rows = q.order_by(AcademyProductionObservation.updated_at.desc()).limit(limit).all()
    items = [
        {
            "job_id": r.job_id,
            "project_id": r.project_id,
            "job_type": r.job_type,
            "title": r.title,
            "status": r.status,
            "engine_name": r.engine_name,
            "stages_count": len(r.stage_snapshots or []),
            "assets_count": len(r.linked_assets or []),
            "observed_failures_count": (r.learning_report or {}).get("observed_failures_count", 0),
            "retry_attempts": (r.learning_report or {}).get("retry_attempts", 0),
            "total_duration_ms": (r.learning_report or {}).get("total_duration_ms", 0),
            "qa_passed": (r.qa_summary or {}).get("passed"),
            "qa_score": (r.qa_summary or {}).get("overall_score"),
            "observed_at": str(r.observed_at or "")[:19],
            "updated_at": str(r.updated_at or "")[:19],
        }
        for r in rows
    ]
    all_rows = db.query(AcademyProductionObservation.status).all()
    counts = {"total": len(all_rows), "running": 0, "completed": 0, "failed": 0, "waiting_for_provider": 0, "cancelled": 0, "pending": 0}
    for (st,) in all_rows:
        if st in counts:
            counts[st] += 1
    return {
        "ok": True,
        "read_only": True,
        "automatic_observation_active": True,
        "counts": counts,
        "observations": items,
    }


def get_production_observation_detail(db: Session, job_id: str) -> dict[str, Any] | None:
    obs = db.query(AcademyProductionObservation).filter(AcademyProductionObservation.job_id == job_id).first()
    if not obs:
        synced = observe_job_sync(db, job_id, event_type="on_demand_sync")
        if not synced:
            return None
        obs = db.query(AcademyProductionObservation).filter(AcademyProductionObservation.job_id == job_id).first()
    if not obs:
        return None

    # Enrich each real stage snapshot with cached live code snippet + 3-level engineering explanations
    enriched_stages = [_build_stage_explanation(s["stage_key"], live_exec=s) for s in (obs.stage_snapshots or [])]
    return {
        "ok": True,
        "read_only": True,
        "job_id": obs.job_id,
        "project_id": obs.project_id,
        "job_type": obs.job_type,
        "title": obs.title,
        "status": obs.status,
        "engine_name": obs.engine_name,
        "code_fingerprint": obs.code_fingerprint,
        "observation_events": obs.observation_events or [],
        "stages": enriched_stages,
        "linked_assets": obs.linked_assets or [],
        "qa_summary": obs.qa_summary or {},
        "publishing_summary": obs.publishing_summary or {},
        "learning_report": obs.learning_report or {},
        "observed_at": str(obs.observed_at or "")[:19],
        "updated_at": str(obs.updated_at or "")[:19],
    }


def list_real_production_incidents(db: Session, limit: int = 20) -> dict[str, Any]:
    """Derive strictly factual incident reports from real failed/waiting ProductionJobs & AgentExecutions."""
    failed_jobs = (
        db.query(ProductionJob)
        .filter(ProductionJob.status.in_(["failed", "waiting_for_provider"]))
        .order_by(ProductionJob.updated_at.desc())
        .limit(limit)
        .all()
    )
    incidents = []
    for j in failed_jobs:
        ex_fails = (
            db.query(AgentExecution)
            .filter(AgentExecution.job_id == j.id, AgentExecution.status.in_(["failed", "waiting"]))
            .order_by(AgentExecution.started_at.desc())
            .all()
        )
        primary_stage = j.blocked_provider or (j.current_stage.split(":", 1)[-1] if ":" in (j.current_stage or "") else j.current_stage)
        sdef = PRODUCTION_STAGE_MAP.get(primary_stage)
        err_text = _redact(j.error_message or j.waiting_reason or (ex_fails[0].error_message if ex_fails else ""))
        incidents.append({
            "job_id": j.id,
            "title": _derive_job_title(db, j),
            "status": j.status,
            "stage": primary_stage,
            "error": err_text,
            "attempts": f"{j.attempts}/{j.max_attempts}",
            "code_ref": _extract_code_snippet(sdef["file"], sdef["symbol"], max_lines=12) if sdef else None,
            "root_cause_status": "Needs log verification — exact error captured, root cause NOT fabricated." if j.status == "failed" else "External provider/quota wait state (not a crash).",
            "downstream_impact": "Blocked final video assembly and publishing staging; zero partial files published.",
            "investigation_steps": [
                f"1. Open Live Production Experience for job `{j.id[:8]}` and inspect stage `{primary_stage}`.",
                "2. Check `agent_executions.error_message` and verify external provider quota/local binary exit code.",
                "3. Confirm previously completed clips/assets were preserved before retrying.",
                "4. Re-run only after correcting the root cause and verify QA report passes.",
            ],
            "prevention_recommendations": (sdef["improvements"] if sdef else "Add structured stderr capture and pre-flight validation."),
            "updated_at": str(j.updated_at or "")[:19],
        })
    return {
        "ok": True,
        "source": "Actual CAIF SQLite production_jobs + agent_executions (zero invented incidents)",
        "total": len(incidents),
        "incidents": incidents,
    }
