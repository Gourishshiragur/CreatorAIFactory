# Creator AI Factory (CAIF) — Phase 1 Inspection Report

**Inspection Date:** 2026-12-27  
**Phase:** Phase 1 — Inspection and Architecture Validation Only  
**Status:** Complete — awaiting owner review and approval before Phase 2  
**Budget Policy Verified:** INR 0 (no packages installed, no accounts connected, no billing enabled, no existing files modified)

---

## 1. Repository Structure Inspection

### 1.1 Git State
- **Branch:** `main`
- **Working tree:** Clean prior to creating Phase 1 documentation deliverables.
- **Latest commit:** `6aad842b5a482659e4a0268757702fddaaf7cfcb` (`docs: establish CAIF constitution and architecture`, 2026-12-27 23:28:30 +0530)
- **Tracked files at inspection time:**
  - `AGENTS.md` (5,112 bytes, 145 lines)
  - `docs/ARCHITECTURE.md` (4,154 bytes, 196 lines)
  - `docs/ROADMAP.md` (2,278 bytes, 83 lines)

### 1.2 Directory Tree
All code and storage directories exist as empty scaffolding:

```text
D:\projects\CreatorAIFactory\
├── .git/
├── AGENTS.md
├── backend/
│   ├── app/
│   │   ├── agents/          (empty)
│   │   ├── api/             (empty)
│   │   ├── database/        (empty)
│   │   ├── models/          (empty)
│   │   ├── providers/       (empty)
│   │   ├── services/        (empty)
│   │   └── workflows/       (empty)
│   └── tests/               (empty)
├── config/                  (empty)
├── deploy/                  (empty)
├── docs/
│   ├── ARCHITECTURE.md
│   └── ROADMAP.md
├── frontend/                (empty)
├── media/
│   ├── audio/               (empty)
│   ├── images/              (empty)
│   ├── thumbnails/          (empty)
│   └── video/               (empty)
├── orchestration/           (empty)
├── scripts/                 (empty)
├── storage/
│   ├── exports/             (empty)
│   ├── jobs/                (empty)
│   └── projects/            (empty)
```

### 1.3 Structural Observations & Documentation Gaps
1. **Missing `.gitignore`:** No `.gitignore` exists at the repository root. Before Phase 2 begins, a `.gitignore` must be added to prevent accidental commits of `.venv/`, `node_modules/`, `.env`, SQLite `*.db`/`*.db-wal`/`*.db-shm` files, OAuth tokens, and generated files under `media/` and `storage/`.
2. **Phase Numbering Mismatch:**
   - `AGENTS.md` Section 11 lists **8 phases** (merging Research + Media into Phase 4, FFmpeg + QA into Phase 5, Publishing into Phase 6, Analytics into Phase 7, Security/Cloud into Phase 8).
   - `docs/ROADMAP.md` lists **9 phases** (splitting Research/Content Creation into Phase 4 and Media Production into Phase 5, Video Production into Phase 6, Publishing into Phase 7, Analytics into Phase 8, Production Readiness into Phase 9).
   - **Recommendation:** Align `AGENTS.md` and `docs/ROADMAP.md` during the next owner-approved doc update (recommend adopting the 9-phase `docs/ROADMAP.md` numbering because separating content generation from media provider adapters reduces risk).
3. **`orchestration/` vs `backend/app/workflows/`:** Both directories exist and are empty. Their boundary should be clarified before Phase 3 so workflow logic is not duplicated across two locations (see `docs/TECHNICAL_DECISIONS.md`).
4. **No Existing Application Code or Credentials:** Clean greenfield repository. Isolated completely from DataDoctorAI and any external Google AI Studio app.

---

## 2. Development Environment & Toolchain Inspection

| Tool / Runtime | Status | Version | Path / Source | Notes |
| --- | --- | --- | --- | --- |
| **Git** | Installed | `2.55.0.windows.3` | On `PATH` | Ready |
| **Python (`python`)** | Installed | `3.12.10` (64-bit, MSC v.1943) | `C:\Users\Gourish\AppData\Local\Programs\Python\Python312\python.exe` | Matches `AGENTS.md` Python 3.12 requirement |
| **pip (Python 3.12)** | Installed | `26.2.1` | Inside `Python312\Lib\site-packages\pip` | 14 packages currently installed (light/clean global env) |
| **SQLite (Python 3.12)** | Built-in | `3.49.1` | Python stdlib `sqlite3` | Modern SQLite with WAL & JSON support |
| **Python (`python3`)** | Missing | — | Not found | Do not hardcode `python3` in Windows scripts |
| **Python Launcher (`py`)** | Installed (Mismatch!) | `3.14` launcher | `C:\Windows\py.exe` & `AppData\Local\Programs\Python\Launcher\py.exe` | **Risk:** `py -0p` lists ONLY `-V:3.14 * D:\Python\python.exe`; `py -3.12` fails! |
| **Other Python folders** | Present | Unknown (no `python.exe` in `AppData\Local\Programs\Python\Python313/314` verified) | `Python313`, `Python314` folders under `AppData\Local\Programs\Python\`; `D:\Python\python.exe` listed by `py -0p` | Multiple Python installs present — venv must explicitly target Python 3.12 path |
| **Node.js** | Installed | `v26.15.1` | `C:\Program Files\nodejs\node.exe` | Active LTS (codename *Lithium*, entered LTS Oct 2026, supported through Apr 2029) |
| **npm** | Installed | `11.21.3` | `C:\Program Files\nodejs\npm.ps1` / `npm.cmd` | Ready |
| **FFmpeg** | Installed | `9.1-full_build-www.gyan.dev` | `C:\Users\Gourish\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_...\ffmpeg-9.1-full_build\bin\ffmpeg.exe` | `libavutil 61.19.100`, `libavcodec 63.24.100`, `libavformat 63.16.100`, `libavfilter 12.8.100` |
| **FFprobe** | Installed | `9.1-full_build-www.gyan.dev` | Same WinGet package bin folder | Ready |
| **Ollama** | Installed (Stopped) | Client `0.40.22` | `C:\Users\Gourish\AppData\Local\Programs\Ollama\ollama.exe` | Could not connect to a running server during inspection |
| **Docker** | Missing | — | Not found | Not required until Phase 8/9 (Production Readiness) |
| **uv / pnpm / yarn** | Missing | — | Not found | Optional; standard `venv` + `pip` and `npm` suffice |
| **whisper / piper / espeak / espeak-ng / yt-dlp** | Missing | — | Not found | FFmpeg 9.1 build does include `--enable-whisper` flag (untested) |
| **nvidia-smi** | Missing | — | Not found | No NVIDIA GPU / CUDA environment detected |

### 2.1 Existing Local Ollama Models Discovered
Manifest files found under `%USERPROFILE%\.ollama\models\manifests\registry.ollama.ai\library\`:
- `llama3:latest`
- `llama3.2:3b`
- `mistral:latest`
- `phi:latest`
- `phi3:latest`
- `qwen2.5:3b`

*(Note: Actual disk size, quantization, and runtime speed of these models on CPU were not benchmarked because Ollama was not running.)*

### 2.2 FFmpeg 9.1 Capabilities
Notable enabled libraries/flags in the installed build:
- **Codecs:** `libx264`, `libx265`, `libvpx`, `libsvtav1`, `libaom`, `libwebp`, `libmp3lame`, `libopus`, `libvorbis`, `libshine`
- **Subtitles/Graphics:** `libass`, `libfreetype`, `libharfbuzz`, `libfribidi`, `fontconfig`, `cairo`, `frei0r`, `libvidstab`
- **Audio/Speech:** `libsoxr`, `librubberband`, `libflite`, `whisper` (`--enable-whisper`)
- **Quality/Filters:** `libvmaf`, `libzimg`, `libplacebo`
- **Listed `-hwaccels`:** `cuda`, `vaapi`, `dxva2`, `qsv`, `d3d11va`, `opencl`, `vulkan`, `d3d12va`, `amf`  
  *(Build-time flags include non-present GPU backends like `cuda` and `amf`; only Intel-compatible backends like `qsv`, `d3d11va`, `dxva2`, `opencl` are relevant to this laptop.)*
- **License note:** This is a `--enable-gpl --enable-version3` full build. Invoking `ffmpeg.exe` / `ffprobe.exe` as an external subprocess is standard for local personal use; avoid bundling/redistributing this binary inside proprietary Docker images or closed-source distributions without reviewing GPLv3 obligations.

---

## 3. Windows Hardware Inspection

| Component | Detected Value | Source / Caveat |
| --- | --- | --- |
| **OS** | Windows 11 (`10.0.26300`, `x64`) | Verified via Node `os` and Python `platform` |
| **CPU** | `Intel(R) Core(TM) i5-8350U CPU @ 1.70GHz` (8 logical processors / 4 cores, 8 threads) | Verified via Node `os.cpus()` (8th-gen laptop ultrabook U-series CPU) |
| **RAM** | **17.01 GB decimal (~16 GiB total)**; **2.90 GB free** at inspection time | Verified via Node `os.totalmem()` / `os.freemem()` — memory pressure was high during inspection |
| **GPU** | `Intel(R) UHD Graphics 620` (driver `31.0.101.2135`) | Verified via Windows registry display adapter key; CIM query was blocked by sandbox |
| **Disk `C:\`** | 194.19 GiB total / 152.95 GiB used / **41.25 GiB free** | Verified via Python `shutil.disk_usage` |
| **Disk `D:\`** | 281.63 GiB total / 123.03 GiB used / **158.60 GiB free** | Repository drive — plenty of room for local media/temp files |

### Hardware Reality Check
1. **No dedicated GPU (No CUDA/ROCm):** Local AI image generation (SD/SDXL/FLUX) and local AI video generation (Wan/CogVideoX/LTX-Video) are **impractical / infeasible** on Intel UHD Graphics 620 + 16 GiB shared RAM.
2. **Tight available RAM during multitasking:** With only ~2.90 GB free RAM observed while dev tools/browsers run, running local 7B–8B LLMs (`llama3:latest`, `mistral:latest`) alongside Vite, FastAPI, browser, and FFmpeg will cause heavy swapping. Smaller quantized models (`llama3.2:3b`, `qwen2.5:3b`) are far safer when Ollama is used locally.
3. **CPU-only video rendering:** Software `libx264` encoding on a 4-core/8-thread 15W ultrabook CPU (i5-8350U) handles 1080p short-form videos (30–90s) reasonably well (typically 1–5× real-time depending on filters/subtitles), while complex transitions or 4K renders will be slow. Intel Quick Sync (`h264_qsv`) may accelerate encoding if supported by driver `31.0.101.2135`, but requires live testing.
4. **Disk placement:** Keep `.venv`, `node_modules`, generated media (`media/`), project exports (`storage/`), and temp render files on `D:\` (158.60 GiB free) rather than `C:\` (41.25 GiB free). Note that Ollama models are currently stored on `C:\Users\Gourish\.ollama\models`.

---

## 4. Compatibility Risk Assessment

| Stack Area | Compatibility Status | Key Risks & Mitigations |
| --- | --- | --- |
| **Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.x** | Compatible | **Windows Launcher Trap:** `py -m venv` would silently pick Python `3.14` (`D:\Python\python.exe`). Always invoke `C:\Users\Gourish\AppData\Local\Programs\Python\Python312\python.exe -m venv .venv` explicitly, then verify `.venv\Scripts\python.exe --version` returns `3.12.10`. |
| **LangGraph + SQLite (`langgraph-checkpoint-sqlite`)** | Compatible | FastAPI is async — LangChain's official docs strongly recommend `AsyncSqliteSaver` (`langgraph.checkpoint.sqlite.aio`, backed by `aiosqlite`) instead of synchronous `SqliteSaver` to avoid blocking the ASGI event loop. Set `LANGGRAPH_STRICT_MSGPACK=true` per LangGraph security guidance. Enable SQLite WAL mode and busy timeouts to reduce lock contention between FastAPI API handlers and background worker processes. |
| **React + TypeScript + Vite + Node `v26.15.1`** | Compatible | Node.js 26 entered Active LTS in October 2026 (supported through April 2029) and exceeds Vite's minimum requirements (Node `20.19+` / `22.12+`). Minor risk: some older npm transitive plugins may emit engine warnings or assume Node 20/22 native behavior — pin current Vite/React/TypeScript versions in Phase 2. |
| **FFmpeg 9.1 / FFprobe 9.1 + Python** | Compatible (via `subprocess`) | `libavcodec 63` / FFmpeg 9.1 is very recent; Python C-binding wrappers like `PyAV` or `moviepy` often lag behind major FFmpeg releases. Use Python's `subprocess.run` directly with argument lists (never `shell=True`) against `ffmpeg` and `ffprobe` binaries for maximum stability, zero extra wrapper bloat, and command-injection safety. Verify `--enable-whisper` and `h264_qsv` before relying on them. |
| **Background Workers on Windows** | Needs Care | `fork()` does not exist on Windows (`spawn` only). Starting with an in-process asyncio worker pool or a single separate Python worker script managed via DB-backed job queue (`SQLite` with WAL + atomic status leasing) avoids Celery/Redis complexity and Windows multiprocessing pitfalls. |
| **Local TTS (`kokoro-onnx` / `piper-tts`)** | Compatible (CPU) | Both run on CPU without CUDA. Check `onnxruntime` wheel availability for Python 3.12 Windows x64 before pinning. Note license differences (`OHF-Voice/piper1-gpl` is GPL-3.0-or-later; `Kokoro-82M` is Apache-2.0). |
| **Future PostgreSQL Migration** | Compatible (by design) | Use SQLAlchemy 2.x ORM types compatible with both SQLite and PostgreSQL (avoid SQLite-only SQL functions; use UUID strings or portable UUID types, UTC timezone-aware timestamps, Alembic migrations). Keep LangGraph checkpointer behind an interface so `AsyncSqliteSaver` can swap to `AsyncPostgresSaver` later. |

---

## 5. Items Requiring Further Verification

The following items could **not** be confirmed directly in this sandboxed Phase 1 inspection and should be verified by the owner or during the appropriate phase:

1. **Full GPU & CIM Hardware Details:** `Get-CimInstance` was blocked by the sandbox. Confirm total physical RAM type/speed and whether any secondary GPU exists via Task Manager or `dxdiag` (registry confirmed `Intel(R) UHD Graphics 620`).
2. **Ollama Runtime & Model Footprint:** Ollama server was not running. Verify `ollama list` and free disk on `C:\` vs model sizes, and optionally set `OLLAMA_MODELS` to `D:\` if pulling new models later.
3. **Intel Quick Sync (`h264_qsv`) Support:** Confirm whether `ffmpeg -f lavfi -i testsrc=duration=2:size=1280x720:rate=30 -c:v h264_qsv ...` succeeds on driver `31.0.101.2135` (Phase 6).
4. **Live Provider Quotas & Account Eligibility:** Exact per-project quotas for Gemini API (`aistudio.google.com/rate-limit`), Groq (`console.groq.com/settings/limits`), YouTube Data API v3 quota buckets in the owner's Google Cloud Console, and Meta Developer account eligibility (whether the owner has an Instagram Professional account linked to a Facebook Page if using Facebook Login vs Instagram Login).
5. **Other Python Installations:** Confirm whether `D:\Python\python.exe` (3.14) and `Python313`/`Python314` directories are needed by unrelated projects; do **not** modify or delete them.
6. **FFmpeg 9.1 `--enable-whisper` Filter:** Verify whether the built-in Whisper filter requires manually downloaded GGML model files and check CPU latency vs `faster-whisper`.

---

## 6. Official References Consulted
- Node.js Release Schedule & LTS Status: `https://nodejs.org`
- Vite Getting Started / Supported Node Versions: `https://vite.dev`
- LangChain / LangGraph `langgraph-checkpoint-sqlite` Docs: Official LangChain documentation (`AsyncSqliteSaver` and `LANGGRAPH_STRICT_MSGPACK`)
- FFmpeg Build Configuration: Observed directly from local `ffmpeg -version` (`www.gyan.dev` 9.1-full_build)
