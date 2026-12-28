# Creator AI Factory (CAIF) — Technical Decisions & Dependency Plan

**Date:** 2026-12-27  
**Phase:** Phase 1 — Architecture Decisions (No Code / No Installs Yet)  
**Target Environment:** Windows 11 laptop (`i5-8350U`, 16 GiB RAM, `Intel UHD Graphics 620`, `D:\` 158.60 GiB free), strict INR 0 budget.

---

## 1. Key Architectural Decisions (ADRs)

### ADR-001: Pin Python 3.12 Explicitly (Bypass `py` Launcher Trap)
- **Context:** `python` on `PATH` is `3.12.10` (`C:\Users\Gourish\AppData\Local\Programs\Python\Python312\python.exe`), while the Windows `py` launcher only registers Python `3.14` (`D:\Python\python.exe`). `py -3.12` fails.
- **Decision:** Always create and run the backend virtual environment at `D:\projects\CreatorAIFactory\backend\.venv` using the explicit Python 3.12 executable path. Never rely on bare `py` or `python3` in Windows scripts or documentation.
- **Verification rule:** Every setup script must assert `sys.version_info[:2] == (3, 12)`.

### ADR-002: Zero-Cost Hybrid Compute Strategy (Local Media + Free Cloud LLMs + Local 3B Fallback)
- **Context:** The laptop has no dedicated GPU (Intel UHD Graphics 620) and limited free RAM (~2.90 GB observed under multitasking), making local image/video generation infeasible and 7B–8B local LLMs memory-pressured.
- **Decision:**
  - **Orchestration, DB, media editing, TTS, QA:** Run **locally** on Windows CPU.
  - **LLM reasoning/scripts:** Use **provider-neutral adapters** routing across free tiers (**Gemini API Free Tier**, **Groq Free Plan**) with **Ollama local (`llama3.2:3b` / `qwen2.5:3b`)** as offline fallback.
  - **Visuals & Video:** Stock-first (**Pexels + Pixabay APIs**) + **Cloudflare Workers AI (`flux-1-schnell`)** for limited stills/thumbnails + **FFmpeg programmatic video assembly** (Ken Burns, transitions, `libass` subtitles, audio ducking).
  - **Hard ₹0 Guardrail:** Every paid-only provider adapter must remain explicitly flagged `enabled = False` in config; no silent fallback to paid providers is allowed. A `ProviderUsage` ledger logs every API call and blocks calls when configured local daily soft caps are reached.

### ADR-003: SQLite (WAL Mode) with PostgreSQL-Compatible SQLAlchemy 2.x Schema
- **Context:** `AGENTS.md` and `docs/ARCHITECTURE.md` require SQLite initially with clean future migration to PostgreSQL and multi-user isolation.
- **Decision:**
  - Use **SQLAlchemy 2.x** + **Alembic** migrations + **Pydantic v2** schemas.
  - Store all IDs as portable string UUIDs (e.g., `String(36)`), timestamps as UTC ISO-8601 / timezone-aware `DateTime(timezone=True)`, and structured payloads as generic `JSON`.
  - Enable SQLite `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;`, and `PRAGMA busy_timeout=5000;` on every connection to safely coordinate API reads and background worker writes.
  - Include `user_id` and `workspace_id` foreign keys on all tenant-scoped tables from day one (defaulting to a single local owner user/workspace in Phase 2) so multi-user support does not require destructive migrations later.

### ADR-004: Async LangGraph Checkpointing (`AsyncSqliteSaver`) + Strict Serialization
- **Context:** FastAPI uses an async ASGI event loop; synchronous `SqliteSaver` blocks request handling. LangGraph also documents deserialization safety controls.
- **Decision:**
  - Use `langgraph-checkpoint-sqlite` with **`AsyncSqliteSaver`** (`aiosqlite`-backed) initialized inside FastAPI's `lifespan` context manager (or inside the dedicated worker process).
  - Set `LANGGRAPH_STRICT_MSGPACK=true` by default to enforce safe checkpoint deserialization.
  - Keep checkpoint storage in a dedicated SQLite file (`storage/checkpoints.db`) separate from the core domain database (`storage/caif.db`) to minimize lock contention and keep domain schema clean for future PostgreSQL migration.
  - **Directory boundary decision:** Place LangGraph state definitions, graph builders, and approval-interrupt nodes under `backend/app/workflows/`; reserve `orchestration/` for cross-cutting CLI/worker entrypoints, scripts, or future container orchestration docs (avoid splitting Python import roots across two directories).

### ADR-005: Background Worker Architecture (No Redis / No Celery)
- **Context:** On Windows, Celery has limited/deprecated official support and Redis adds an unnecessary external service dependency for single-creator local development.
- **Decision:** Use a **DB-backed job queue** inside `storage/caif.db` (`ProductionJobs` table with `status`, `locked_by`, `locked_at`, `attempts`, `max_attempts`, `next_run_at`, `cancel_requested`) executed by a **single standalone Python worker process** (`asyncio` loop, bounded concurrency `1` for FFmpeg/heavy jobs to protect CPU & RAM!). This supports retries, timeouts, crash recovery, human approval pauses, and cancellation cleanly without extra infrastructure.

### ADR-006: Subprocess FFmpeg/FFprobe Wrapper (No Heavy Video Framework)
- **Context:** FFmpeg `9.1-full_build` is already installed on the machine. FFmpeg 9.1 (`libavcodec 63`) is newer than many Python C-binding wrappers.
- **Decision:** Call `ffmpeg` and `ffprobe` directly via Python `subprocess.run` / `asyncio.create_subprocess_exec` with **explicit argument lists** (never `shell=True`), strict timeout guards, stdout/stderr capture to job logs, and temp files written inside `storage/jobs/<job_id>/tmp/` on `D:\`.
  - Default video codec: `libx264` (`-preset veryfast -pix_fmt yuv420p -movflags +faststart`). Test `h264_qsv` in Phase 6 as an optional accelerator.
  - Audio loudness normalization via `loudnorm` / `amix` / `sidechaincompress` filters.
  - Subtitles burned cleanly via `libass` (`.ass` / `.srt` generated from timed narration segments).
  - Do **not** install `moviepy` or `PyAV` unless a concrete gap appears.

### ADR-007: Local TTS Licensing Isolation (`Kokoro-ONNX` Primary, `Piper` Isolated)
- **Context:** `Kokoro-82M` is Apache-2.0; active `OHF-Voice/piper1-gpl` (`piper-tts`) is **GPL-3.0-or-later**; `edge-tts` is unofficial and carries ToS/breakage risk.
- **Decision:**
  - Design a `TTSProvider` adapter interface returning WAV/FLAC files + duration + provenance/license metadata.
  - Prefer **`kokoro-onnx`** (Apache-2.0, CPU-friendly) as the primary local TTS engine in Phase 5, benchmarking latency and memory on i5-8350U first.
  - If `piper-tts` is added as a faster fallback, invoke it as an isolated CLI subprocess (avoiding GPL library linking inside CAIF Python modules) and document voice-specific checkpoint licenses.
  - Keep `edge-tts` out of core dependencies unless the owner explicitly approves it for non-critical experiments.

### ADR-008: Publishing Safety, Token Security & Instagram Public-URL Constraint
- **Context:** Official YouTube and Instagram APIs have distinct auth/hosting requirements.
- **Decision:**
  - **YouTube first** (Phase 7): Official Data API v3 (`videos.insert` dedicated 100/day bucket) with **default `privacyStatus = "private"`**. Warn the owner in setup docs that Google OAuth apps in *Testing* mode expire refresh tokens every **7 days** (for `youtube.upload` scope).
  - **Idempotency / Duplicate Prevention:** Compute a SHA-256 content hash + `(workspace_id, platform, project_id, version_id)` unique constraint in `PublishingRecords` before calling any upload endpoint; persist platform `external_id` immediately upon response.
  - **Token Storage:** Store OAuth access/refresh tokens encrypted at rest (e.g., Windows DPAPI / `keyring` or Fernet key sourced from OS keychain / env var outside Git). Never send tokens to the frontend.
  - **Instagram Deferral Check:** Instagram Graph API requires a **Professional account** and either a **publicly accessible HTTPS media URL** or supported resumable upload (`rupload.facebook.com`). Because a local Windows laptop has no public HTTPS server, implement Instagram publishing only after verifying a legitimate ₹0 hosting/resumable-upload path in Phase 7; provide **manual export package** (video + cover + caption + hashtags) in the interim.

### ADR-009: Privacy & Provenance Guardrails
- Record source URL, provider ID, model name, license type (`CC0`, `CC-BY`, `Pexels`, `Apache-2.0`, `Generated`, etc.), and required attribution string on every `MediaAssets` row.
- Block publishing any project whose Quality & Safety check detects missing license metadata or non-commercial-only assets when the target channel is marked `monetized = True`.
- Never send `.env` secrets, OAuth tokens, or personal credentials inside LLM prompts (especially critical on Gemini API free tier, where data may be used to improve Google products).

### ADR-010: Align Phase Numbering (Doc Harmonization Recommendation)
- **Observation:** `AGENTS.md` defines 8 phases; `docs/ROADMAP.md` defines 9 phases.
- **Recommendation (awaiting owner approval):** Adopt the **9-phase** roadmap from `docs/ROADMAP.md` as canonical (separating Content Research/Creation from Media Provider Integrations), and update `AGENTS.md` Section 11 accordingly in Phase 2's first commit.

---

## 2. Recommended Zero-Cost Local Development Architecture

```text
[React + TypeScript + Vite]  (http://localhost:5173, Node 26 LTS)
            │
            │  REST / SSE (localhost only)
            ▼
[FastAPI Backend]            (http://127.0.0.1:8000, Python 3.12 .venv)
   ├── API Layer             (projects, jobs, approvals, assets, providers, settings)
   ├── Domain DB             (storage/caif.db — SQLite WAL, SQLAlchemy 2.x + Alembic)
   ├── LangGraph Checkpoints (storage/checkpoints.db — AsyncSqliteSaver, strict msgpack)
   └── Secrets / Auth        (.env outside Git + OS keyring/Fernet encryption)
            │
            │  Job Lease Polling (SQLite WAL)
            ▼
[Python Background Worker]   (standalone Python 3.12 process, concurrency=1 for media)
   ├── LangGraph Workflows   (Lead Orchestrator + typed agents + human approval interrupts)
   ├── Provider Adapters     (free-only guardrails + ProviderUsage ledger)
   │    ├── LLMs: Gemini Free / Groq Free / Ollama 3B (local) / CF Workers AI (opt)
   │    ├── Trends: YouTube v3 / Wikimedia / GDELT / RSS
   │    ├── Visuals: Pexels / Pixabay / CF FLUX Schnell
   │    ├── Audio: Kokoro-ONNX (local) / Local CC0 Music & SFX / FFmpeg lavfi
   │    └── Video Gen: DISABLED (paid-only stub)
   └── FFmpeg 9.1 / FFprobe  (subprocess, temp dir on D:\storage\jobs\<id>\tmp\)
```

**Memory & Disk Budget Rules for This Laptop:**
- Keep all project files, `.venv`, `node_modules`, temp renders, and exports on **`D:\`** (158.60 GiB free).
- Run at most **1 FFmpeg render** and **0 local 7B+ LLM models** concurrently.
- Auto-clean `storage/jobs/<id>/tmp/` after successful render (configurable retention for debugging).
- Bind FastAPI to `127.0.0.1` (not `0.0.0.0`) during local development.

---

## 3. Technical Risks & Mitigations

| Risk | Severity | Likelihood | Mitigation |
| --- | --- | --- | --- |
| **RAM exhaustion** (`2.90 GB` free observed) | High | High | Use cloud free LLMs by default; cap Ollama fallback to 3B models; limit worker heavy-job concurrency to 1; close unused browser tabs during renders. |
| **Free-tier quota volatility / model deprecation** (Gemini, Groq, OpenRouter, CF) | High | High | Provider-neutral adapters, strict configurable rate limiters, response-header tracking (`x-ratelimit-*`), cached results, and zero paid fallback. |
| **Silent non-compliance with non-commercial licenses** (Freesound, Jamendo, ElevenLabs, MusicGen) | High | Medium | Mandatory license/attribution fields on `MediaAssets`; Quality & Safety gate blocks unattributed or NC-only assets on monetized channels. |
| **Instagram public HTTPS requirement** blocks local publishing | Medium | High | Validate `rupload.facebook.com` or zero-cost hosting in Phase 7; keep YouTube private upload as primary MVP and manual export kit for Instagram. |
| **Google OAuth 7-day refresh token expiry** in Testing mode | Medium | High | Document exact switch to *In Production* (personal unverified) or graceful re-auth prompt when `invalid_grant` occurs. |
| **Python 3.14 accidentally used via `py`** | Medium | High | Explicit Python 3.12 path in setup docs & runtime version assertion in backend startup. |
| **SQLite locking between API & worker** | Medium | Medium | WAL mode, `busy_timeout=5000`, short write transactions, separate `checkpoints.db`, single writer worker process. |
| **CPU-slow rendering on i5-8350U** | Medium | Medium | Start with short-form target (1080×1920 / 1280×720, 30–60s, `libx264 -preset veryfast`); test `h264_qsv` later; keep previews low-res. |
| **Missing `.gitignore` leaking secrets/media** | High | Low (early) | Create comprehensive `.gitignore` as the very first file in Phase 2 before creating `.venv`, `.env`, or DB files. |
| **Provider data retention / privacy on free LLM tiers** | Medium | High | Never send secrets, tokens, or private user PII to free cloud LLMs; redact logs before prompt inclusion. |

---

## 4. Proposed Dependency Installation Plan (DO NOT EXECUTE YET)

All packages below are **free and open-source**. Install incrementally **only when entering the corresponding phase**, after owner approval.

### Phase 2 — Application Foundation
**Environment setup (Windows PowerShell, explicit Python 3.12):**
```powershell
& "C:\Users\Gourish\AppData\Local\Programs\Python\Python312\python.exe" -m venv backend\.venv
```

**Backend (`backend/requirements.txt` — minimal core):**
- `fastapi` + `uvicorn[standard]` (ASGI web framework + server)
- `pydantic` + `pydantic-settings` (typed config & validation)
- `sqlalchemy>=2.0` + `alembic` (PostgreSQL-compatible ORM & migrations)
- `httpx` (async HTTP client for future providers & tests)
- `python-dotenv` (local `.env` loading)
- `pytest` + `pytest-asyncio` (dev/test dependency — `requirements-dev.txt`)
- `ruff` (optional lightweight linter/formatter — `requirements-dev.txt`)

**Frontend (`frontend/package.json` via `npm` on Node `v26.15.1`):**
- `react` + `react-dom`
- `typescript` + `@types/react` + `@types/react-dom`
- `vite` + `@vitejs/plugin-react`
- Lightweight icon library (e.g., `lucide-react`) — defer heavy UI kits until needed
- Testing: `vitest` (optional minimal unit setup in Phase 2/3)

*(Do NOT install LangGraph, AI SDKs, TTS models, or OAuth SDKs in Phase 2.)*

### Phase 3 — Agentic Orchestration
- `langgraph`
- `langgraph-checkpoint-sqlite`
- `aiosqlite`
- *(Keep `LANGGRAPH_STRICT_MSGPACK=true` configured.)*

### Phase 4 — Research & Content Creation
- `feedparser` (RSS/Atom trend feeds)
- `google-genai` (official Gemini API SDK — verify free-tier-only model allowlist)
- Direct `httpx` adapters for Groq (OpenAI-compatible REST), Ollama (`http://127.0.0.1:11434`), Cloudflare Workers AI, Wikimedia Pageviews, GDELT DOC 2.0 (avoids bloated SDKs!)

### Phase 5 — Media Production
- `kokoro-onnx` + `soundfile` + `numpy` (primary local Apache-2.0 TTS; verify Python 3.12 Windows wheels + model download size ~300 MB on `D:\`)
- Optional isolated CLI install of `piper-tts` only if Kokoro proves too slow on i5-8350U (respect GPL-3.0 isolation)
- Direct `httpx` adapters for Pexels API, Pixabay API, Cloudflare `flux-1-schnell`, and optional Freesound API v2 (non-commercial flag)
- `Pillow` (thumbnail compositing / text overlays / image validation)

### Phase 6 — Video Production & QA
- **Zero new heavy Python video packages needed!** Use installed `ffmpeg 9.1` & `ffprobe 9.1` via `subprocess`.
- Optional: `faster-whisper` (CPU `tiny`/`base` int8) **only** if FFmpeg 9.1's built-in `--enable-whisper` proves unusable or forced-alignment timestamps are insufficient.

### Phase 7 — Publishing
- `google-api-python-client` + `google-auth-oauthlib` + `google-auth-httplib2` (YouTube Data API v3 & Analytics API v2)
- `cryptography` (Fernet token encryption) and/or `keyring` (Windows Credential Manager storage)
- Direct `httpx` adapter for Meta/Instagram Graph API (no heavy unofficial SDK)

### Phase 8 / 9 — Production Readiness
- `psycopg[binary]` (PostgreSQL driver — only when validating PostgreSQL compatibility / Docker)
- Dockerfiles + `docker-compose.yml` (owner installs Docker Desktop only when ready)
- Security audit tooling (`pip-audit`, `npm audit`)

---

## 5. Next Action Required
Owner review and approval of:
1. `docs/PHASE1_INSPECTION.md`
2. `docs/FREE_PROVIDER_MATRIX.md`
3. `docs/TECHNICAL_DECISIONS.md`
4. Confirmation to harmonize `AGENTS.md` phase numbering with the 9-phase `docs/ROADMAP.md` (optional first commit of Phase 2).
5. Explicit go-ahead to begin **Phase 2 — Application Foundation** (`.gitignore`, FastAPI + SQLite + Alembic foundation, React + TypeScript + Vite foundation, project/job models, initial automated tests).
