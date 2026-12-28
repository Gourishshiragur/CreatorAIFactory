# Creator AI Factory (CAIF)

A strict **₹0 budget**, hybrid local + free-cloud, genuinely agentic AI content creation, animation, and publishing platform built on **Python 3.12 + FastAPI + LangGraph + SQLite WAL (PostgreSQL-compatible) + FFmpeg + React + TypeScript + Vite**.

## Key Implemented Capabilities
- **Strict ₹0 Policy:** Paid-only APIs (`runway_api`, `luma_api`, `kling_api`, `gemini_image_paid`, `gemini_video_paid`, `huggingface_inference`, `suno_udio`) are hard-disabled in runtime config and provider registry.
- **All 30 Specialized Executable Agents:** Coordinated via **LangGraph** (`backend/app/agents/registry.py`, `backend/app/workflows/orchestrator.py`) with persistent execution logging in `agent_executions`.
- **Real Procedural 2D Character & Scene Animation:** Frame-by-frame articulated rigs (torso, head, blinking eyes, eyebrows, audio-envelope lip-sync mouth, arms/legs for walk/wave/dance/explain), parallax horizons, particles, and animated **Data Engineering pipeline DAG + code walkthroughs** piped straight into FFmpeg 9.1 (`backend/app/services/animator_2d.py`).
- **Blender Procedural 3D Animation (`bpy`):** Generates executable 3D mascot rig scripts with keyframes, lighting, and orbiting camera (`backend/app/services/animator_3d.py`). Reports `missing_binary` honestly until Blender is installed (`winget install BlenderFoundation.Blender`).
- **Local Audio Production:** Built-in Windows SAPI5 offline TTS + RMS lip-sync envelope extraction + original procedural mood-matched music & SFX + FFmpeg `loudnorm` audio mixing (`backend/app/services/audio_engine.py`).
- **Persistent SQLite WAL Job Scheduler:** Priority queue, retries with exponential backoff, resource guards (RAM/disk), `waiting_for_provider` / `waiting_for_quota` queueing, cancellation, idempotency, and crash recovery on restart (`backend/app/services/scheduler.py`, `orchestration/worker.py`).
- **Real Quality Assurance & Copyright/Safety Gate:** FFprobe inspection, resolution/aspect verification, black-frame & silence detection, asset license provenance & commercial-safe enforcement (`backend/app/services/qa_service.py`).
- **Data Engineering Academy:** Real GitHub REST API ingestion for your 4 repositories (`increment_batch_pipeline`, `banking-streaming-scd2-pipeline`, `micro-batch-pipeline`, `DataDoctor-AI`), source-grounded courses, code walkthroughs, quizzes, interview Q&A, and animated lecture video production (`backend/app/services/github_academy.py`).
- **Official Publishing:** YouTube Data API v3 OAuth 2.0 + private-first resumable upload + duplicate prevention + analytics read client; official Instagram Graph API eligibility check + compliant Manual Export Pack ZIP builder (`backend/app/services/publishing_service.py`).
- **12-Section React + TypeScript Studio UI:** Command Centre, AI Content Discovery, Production Studio, Animation Studio, Audio Studio, Agent Control (30), Job Scheduler, Data Eng Academy, Publishing Centre, Analytics & Growth, Providers & Resources, and Project Library.

## Quick Start (Windows PowerShell)
```powershell
# Optional: copy env template for free-tier API keys (Gemini Free, Groq Free, Pexels, Pixabay, YouTube OAuth)
Copy-Item .env.example .env

# Run both backend (http://127.0.0.1:8000) and frontend (http://localhost:5173)
.\scripts\start_caif.ps1
```

## Run Automated Tests
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_caif.py -v
```

## Architecture & Phase Docs
- Constitution: [AGENTS.md](AGENTS.md)
- System Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Phase 1 Inspection: [docs/PHASE1_INSPECTION.md](docs/PHASE1_INSPECTION.md)
- Free Provider Matrix: [docs/FREE_PROVIDER_MATRIX.md](docs/FREE_PROVIDER_MATRIX.md)
- Technical Decisions: [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md)
