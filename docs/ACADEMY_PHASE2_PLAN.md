# Architect Academy — Live Production Experience Audit & Implementation Plan

## 1. Real CAIF Video-Generation Path (Audited from Actual Source)

- **Queue Entry:** `backend/app/services/scheduler.py` → `enqueue_job()` (line 42) inserts/merges `ProductionJob` rows in SQLite WAL with idempotency & in-place edit revision merging (`_merge_latest_payload`).
- **Execution Worker:** `backend/app/services/scheduler.py` → `_claim_next_job()` (line 133) + `execute_single_job_sync(job_id)` (line 165) runs resource guards, executes jobs, saves resumable `checkpoint_state`, applies exponential backoff retries (`min(900, 15 * 2**attempts)`), and writes final status.
- **Multi-Agent Orchestrator:** `backend/app/workflows/orchestrator.py` → `CAIFOrchestrator.run_workflow()` (line 44) runs **LangGraph `StateGraph`** (`langgraph` confirmed installed in `backend\.venv`) across **19 real stages** for `full_production` (`lead_orchestrator` → `provider_intelligence` → `research` → `fact_check` → `content_strategist` → `scriptwriter_lyrics` → `duration_planning` → `storyboard` → `character_design` → `voice_tts` → `music` → `sound_design` → `animation_auto`/`2d`/`3d`/`ai_video_gen` → `video_director_editor` → `quality_assurance` → `copyright_safety` → `thumbnail` → `seo` → `publishing`), plus bounded QA self-repair retry.
- **Agent Implementations:** `backend/app/agents/registry.py` (all 30 typed `BaseAgent` classes; `AGENT_MAP`).
- **Live SQLite Snapshot (at audit time):** `67` `ProductionJob` rows (`58` `full_production`, `2` `ai_video`, `1` `cinematic_ai_video`, `4` `trend_discovery`, `1` `youtube_shorts_trend_research`, `1` `youtube_animation_trend_research`) — `14` completed, `6` waiting_for_provider, `3` failed (e.g. `1bfcb901` failed at `animation_3d`), `44` cancelled. `662` `AgentExecution` rows, `181` `MediaAsset` rows, `20` `QualityReport` rows, `7` `PublishingRecord` rows, `0` `AnalyticsRecord` rows.

## 2. Identified Gaps Addressed in This Upgrade

1. No automatic, non-blocking production observer recording every job's start, transitions, retries, failures, and completion into a dedicated Academy table.
2. Live CAIF Data Explorer only showed table counts and recent rows — no job-level interactive production journey, no per-stage code snippets with line references, and no **3-level engineering explanations** (Developer / Senior Engineer / Solution Architect).
3. Real failed jobs (`3` failed jobs, failed `agent_executions`, failed `quality_reports`) were not automatically surfaced as structured production incident reports.
4. AI Architect Mentor had 7 roles; user requested 11 distinct roles (`SQL`, `Python`, `GenAI`, `Agentic AI` separated explicitly) grounded in actual observed jobs & failures.
5. Official docs catalog lacked Apache Kafka, Python 3.12, PostgreSQL, and LangGraph entries.
6. Interview bank lacked GenAI, Agentic AI, Debugging, and Mock HR questions.

## 3. Non-Destructive Architecture

- **New table only:** `academy_production_observations` (`Base.metadata.create_all` — zero alterations to existing tables/rows/progress).
- **Observer isolation:** `observe_job_async()` fires a daemon thread with its own short-lived `SessionLocal()` inside a broad `try/except`. It reads production tables strictly read-only and **never** blocks, slows, or modifies production jobs.
- **Caching:** Code snippets and stage metadata are cached in-memory keyed by `(path, symbol, mtime)` and persisted per job in `learning_report`.
- **Zero-budget honesty:** Every concept tag distinguishes `IMPLEMENTED IN CAIF`, `OBSERVED IN CAIF`, `INDEPENDENT EXAMPLE`, or `PROPOSED IMPROVEMENT`.
