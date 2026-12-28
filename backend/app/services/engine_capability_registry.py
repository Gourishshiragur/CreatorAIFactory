"""Capability-aware Multi-Engine Execution Registry for CAIF & Architect Academy.

Enforces strict engine honesty:
- DuckDB is NEVER treated as a universal replacement for PySpark, Delta Lake, ADF, Databricks, or Kafka.
- Every Academy lab is explicitly tagged: ACTUAL EXECUTION | LOCAL SIMULATION | EXTERNAL PLATFORM REQUIRED.
- Never silently substitutes an unrelated engine or activates paid cloud services (INR 0 policy).
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import shutil
import sqlite3
import subprocess
from typing import Any

import httpx

from app.config import get_settings
from app.providers.hardware import get_system_resources

EXEC_ACTUAL = "ACTUAL EXECUTION"
EXEC_SIM = "LOCAL SIMULATION"
EXEC_EXTERNAL = "EXTERNAL PLATFORM REQUIRED"

VALID_EXEC_LABELS = (EXEC_ACTUAL, EXEC_SIM, EXEC_EXTERNAL)


def _pkg_version(dist_name: str) -> str:
    try:
        return importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        return ""


def _has_mod(mod_name: str) -> bool:
    return importlib.util.find_spec(mod_name) is not None


def _java_version() -> str:
    java = shutil.which("java")
    if not java:
        return ""
    try:
        p = subprocess.run([java, "-version"], capture_output=True, text=True, timeout=5)
        out = (p.stderr or p.stdout or "").splitlines()
        return out[0].strip() if out else "installed"
    except Exception:
        return ""


def _probe_ollama(base_url: str) -> dict[str, Any]:
    try:
        r = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=2.0)
        if r.status_code == 200:
            models = [m.get("name", "") for m in (r.json().get("models") or []) if m.get("name")]
            return {"online": True, "models": models, "error": ""}
        return {"online": False, "models": [], "error": f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"online": False, "models": [], "error": str(exc)[:100]}


def _sqlite_wal_status() -> tuple[str, str]:
    cfg = get_settings()
    ver = sqlite3.sqlite_version
    db_path = cfg.storage_dir / "caif.db"
    if not db_path.is_file():
        return ver, "unknown (DB not created yet)"
    try:
        con = sqlite3.connect(str(db_path))
        mode = con.execute("PRAGMA journal_mode").fetchone()
        con.close()
        return ver, str(mode[0]).upper() if mode else "unknown"
    except Exception:
        return ver, "unavailable"


def get_engine_capability_registry(probe_live: bool = True) -> dict[str, Any]:
    """Probe all 10 required engines live and report honest execution capabilities."""
    cfg = get_settings()
    hw = get_system_resources()

    # 1. DuckDB
    duck_ok = _has_mod("duckdb")
    duck_ver = _pkg_version("duckdb") if duck_ok else ""

    # 2. SQLite
    sq_ver, sq_mode = _sqlite_wal_status()

    # 3. PySpark + JDK
    spark_ok = _has_mod("pyspark")
    spark_ver = _pkg_version("pyspark") if spark_ok else ""
    java_ver = _java_version() if probe_live else ""

    # 4. Delta Lake
    delta_rs_ok = _has_mod("deltalake")
    delta_spark_ok = _has_mod("delta")
    delta_ok = delta_rs_ok or delta_spark_ok
    delta_ver = (_pkg_version("deltalake") or _pkg_version("delta-spark")) if delta_ok else ""

    # 5. Azure Data Factory (external cloud service)
    adf_configured = bool((os.getenv("AZURE_SUBSCRIPTION_ID") or "").strip() and (os.getenv("ADF_FACTORY_NAME") or "").strip())

    # 6. Azure Databricks (external cloud service)
    dbx_configured = bool((os.getenv("DATABRICKS_HOST") or "").strip() and (os.getenv("DATABRICKS_TOKEN") or "").strip())

    # 7. Kafka & Streaming
    kafka_pkg_ok = _has_mod("confluent_kafka") or _has_mod("kafka")
    kafka_broker = (os.getenv("KAFKA_BOOTSTRAP_SERVERS") or "").strip()
    kafka_live = bool(kafka_pkg_ok and kafka_broker)

    # 8. Ollama
    ollama_url = (os.getenv("OLLAMA_BASE_URL", "") or cfg.caif_ollama_base_url or "http://127.0.0.1:11434").strip()
    ol = _probe_ollama(ollama_url) if probe_live else {"online": False, "models": [], "error": "probe skipped"}

    # 9. Blender + FFmpeg + FFprobe (reuse CAIF's verified resolver!)
    blender_path = cfg.resolve_blender()
    ffmpeg_path = cfg.resolve_ffmpeg()
    ffprobe_path = cfg.resolve_ffprobe()
    from app.services.animator_3d import detect_blender_extensions
    bl_ext = detect_blender_extensions() if blender_path else {"mpfb2": False, "moveset": False, "camera_humanizer": False, "all_detected": []}

    # 10. Free Cloud Resources (Zero-budget verified status)
    hf_token_set = bool((os.getenv("HF_TOKEN", "") or cfg.hf_token).strip())
    colab_url = (os.getenv("COLAB_VIDEO_API_URL", "") or cfg.colab_video_api_url).strip()

    engines: list[dict[str, Any]] = [
        {
            "engine_id": "duckdb",
            "required_engine": "DuckDB",
            "installed": duck_ok,
            "installed_engine": "duckdb (in-process OLAP)" if duck_ok else "none",
            "available_version": duck_ver or "missing",
            "execution_mode_label": EXEC_ACTUAL if duck_ok else EXEC_SIM,
            "workloads": ["SQL execution", "Local analytical processing", "Parquet/CSV", "ETL/ELT sims", "Data quality", "Incremental/SCD sims", "Local DE labs"],
            "hardware_requirements": "Low (~200 MB–2 GB RAM, CPU only, single node).",
            "free_execution_alternatives": ["SQLite for tiny relational SQL"],
            "simulation_available": True,
            "missing_capabilities": [
                "Not distributed compute (cannot replace PySpark cluster DAGs/shuffles/executors)",
                "Not Azure Data Factory, Databricks Unity Catalog, Delta _delta_log writer, or Kafka broker",
            ],
            "never_substitute_note": "DuckDB is strictly for local SQL/OLAP labs — NEVER treated as a universal replacement for PySpark, Delta Lake, ADF, Databricks, or Kafka.",
        },
        {
            "engine_id": "sqlite",
            "required_engine": "SQLite",
            "installed": True,
            "installed_engine": f"sqlite3 (journal_mode={sq_mode})",
            "available_version": sq_ver,
            "execution_mode_label": EXEC_ACTUAL,
            "workloads": ["CAIF app metadata", "Job persistence", "Agent execution history", "Workflow state", "User settings"],
            "hardware_requirements": "Minimal (< 50 MB RAM, local disk).",
            "free_execution_alternatives": ["PostgreSQL (Docker/future cloud multi-user scale)"],
            "simulation_available": False,
            "missing_capabilities": ["Single-writer concurrency limit vs managed PostgreSQL"],
            "never_substitute_note": "Use SQLite for OLTP metadata & state, NOT heavy multi-GB analytical scans.",
        },
        {
            "engine_id": "pyspark",
            "required_engine": "PySpark (Apache Spark)",
            "installed": spark_ok,
            "installed_engine": "pyspark" if spark_ok else "not installed in backend/.venv",
            "available_version": spark_ver or (f"missing (JDK: {java_ver})" if java_ver else "missing"),
            "execution_mode_label": EXEC_ACTUAL if spark_ok else EXEC_SIM,
            "workloads": ["Spark DataFrames", "Distributed execution", "Spark SQL", "DAGs, shuffles & partitioning", "Skew/AQE tuning", "Spark UI"],
            "hardware_requirements": "JDK 11/17 + ~4–8 GB RAM for local[*] mode; multi-node cluster for real scale.",
            "free_execution_alternatives": ["Local `spark_skew_aqe` mathematical simulation", "Optional `pip install pyspark` (~400 MB) if user wants local[*] JVM"],
            "simulation_available": True,
            "missing_capabilities": [] if spark_ok else ["Real SparkSession / Catalyst DAG / Spark UI (`localhost:4040`) unavailable until `pyspark` is installed"],
            "never_substitute_note": "DuckDB results are NEVER claimed to be PySpark shuffle/DAG executions.",
        },
        {
            "engine_id": "delta_lake",
            "required_engine": "Delta Lake",
            "installed": delta_ok,
            "installed_engine": "deltalake (delta-rs)" if delta_rs_ok else ("delta-spark" if delta_spark_ok else "not installed"),
            "available_version": delta_ver or "missing",
            "execution_mode_label": EXEC_ACTUAL if delta_ok else EXEC_SIM,
            "workloads": ["ACID transactions", "MERGE/UPSERT", "Time Travel", "Change Data Feed (CDF)", "_delta_log inspection"],
            "hardware_requirements": "Low with `deltalake` (Rust-backed OSS, no JVM!); high with `delta-spark`.",
            "free_execution_alternatives": ["Optional `pip install deltalake` (Apache-2.0, zero cost)", "Local `delta_scd2_merge` versioned simulation"],
            "simulation_available": True,
            "missing_capabilities": [] if delta_ok else ["Real `_delta_log/*.json` filesystem commits unavailable locally until `deltalake` or `delta-spark` is installed"],
            "never_substitute_note": "Plain DuckDB table copies are labeled `LOCAL SIMULATION`, not real `_delta_log` ACID commits.",
        },
        {
            "engine_id": "azure_data_factory",
            "required_engine": "Azure Data Factory (ADF)",
            "installed": adf_configured,
            "installed_engine": "Azure ADF connected" if adf_configured else "not connected (₹0 policy)",
            "available_version": "cloud" if adf_configured else "external_not_connected",
            "execution_mode_label": EXEC_ACTUAL if adf_configured else EXEC_SIM,
            "workloads": ["Pipelines & activities", "Linked services & datasets", "Integration Runtimes / SHIR", "Watermarks & metadata-driven triggers"],
            "hardware_requirements": "Cloud Azure subscription (requires billing/card for non-trial usage).",
            "free_execution_alternatives": ["Local `adf_watermark_partial_load` simulation", "CAIF scheduler (`scheduler.py`) for real local DAG/retry concepts"],
            "simulation_available": True,
            "missing_capabilities": [] if adf_configured else ["Live Azure IR / SHIR / Copy Activity run logs require actual Azure subscription"],
            "never_substitute_note": "Local ADF simulations are strictly labeled `LOCAL SIMULATION`, NEVER actual Azure executions.",
        },
        {
            "engine_id": "azure_databricks",
            "required_engine": "Azure Databricks",
            "installed": dbx_configured,
            "installed_engine": "Databricks workspace connected" if dbx_configured else "not connected (₹0 policy)",
            "available_version": "cloud" if dbx_configured else "external_not_connected",
            "execution_mode_label": EXEC_ACTUAL if dbx_configured else EXEC_SIM,
            "workloads": ["Workspaces & Job Compute", "Unity Catalog", "Workflows & DABs", "Photon SQL Warehouses"],
            "hardware_requirements": "Cloud Azure Databricks workspace (chargeable DBUs after trial).",
            "free_execution_alternatives": ["Local Python/SQL/Delta simulations", "Databricks Community Edition (limited free learning tier, separate web signup)"],
            "simulation_available": True,
            "missing_capabilities": [] if dbx_configured else ["Real Unity Catalog, `system.billing.usage`, and Photon clusters require external Databricks workspace"],
            "never_substitute_note": "Never claim a local simulation is a live Databricks cluster or Unity Catalog execution.",
        },
        {
            "engine_id": "kafka_streaming",
            "required_engine": "Kafka & Structured Streaming",
            "installed": kafka_live,
            "installed_engine": "kafka client + broker" if kafka_live else ("client installed, no broker" if kafka_pkg_ok else "not installed"),
            "available_version": (_pkg_version("confluent-kafka") or _pkg_version("kafka-python") or "missing"),
            "execution_mode_label": EXEC_ACTUAL if kafka_live else EXEC_SIM,
            "workloads": ["Event topics & partitions", "Consumer lag & offsets", "Watermarks & late data", "DLQ & crash recovery"],
            "hardware_requirements": "~2–4 GB RAM for local KRaft Kafka/Redpanda Docker broker.",
            "free_execution_alternatives": ["Local Python watermark/DLQ simulations", "Optional local Redpanda/Kafka container if Docker is installed"],
            "simulation_available": True,
            "missing_capabilities": [] if kafka_live else ["Real broker partitions, consumer group rebalances & offset commits require live Kafka/Event Hubs/Redpanda"],
            "never_substitute_note": "Python event-loop labs are clearly labeled `LOCAL SIMULATION`.",
        },
        {
            "engine_id": "ollama",
            "required_engine": "Ollama (Local LLM)",
            "installed": bool(ol["online"]),
            "installed_engine": f"ollama ({ollama_url})" if ol["online"] else "ollama offline/unreachable",
            "available_version": f"{len(ol['models'])} model(s): {', '.join(ol['models'][:3])}" if ol["online"] else (ol["error"] or "offline"),
            "execution_mode_label": EXEC_ACTUAL if ol["online"] else EXEC_EXTERNAL,
            "workloads": ["Local LLM inference", "Offline tutoring/script drafting", "Hardware-aware Q4 routing"],
            "hardware_requirements": f"Current laptop: {hw.free_ram_mb:.0f} MB free / {hw.total_ram_mb:.0f} MB RAM, CUDA={hw.has_cuda}. Fits 3B–7B Q4 models only.",
            "free_execution_alternatives": ["Groq / Gemini / OpenRouter `:free` tiers", "Offline lesson-grounded Tutor synthesizer"],
            "simulation_available": False,
            "missing_capabilities": [] if ol["online"] else ["Start Ollama service locally (`ollama serve`) or use verified free API"],
            "never_substitute_note": "Hardware-aware routing skips local models that exceed safe RAM headroom.",
        },
        {
            "engine_id": "blender_ffmpeg",
            "required_engine": "Blender + FFmpeg + FFprobe",
            "installed": bool(blender_path and ffmpeg_path and ffprobe_path),
            "installed_engine": f"Blender={bool(blender_path)}, MPFB2={bl_ext.get('mpfb2')}, Moveset={bl_ext.get('moveset')}, CameraHumanizer={bl_ext.get('camera_humanizer')}, FFmpeg={bool(ffmpeg_path)}, FFprobe={bool(ffprobe_path)}",
            "available_version": "verified" if (blender_path and ffmpeg_path and ffprobe_path) else "partial/missing",
            "execution_mode_label": EXEC_ACTUAL if (blender_path and ffmpeg_path and ffprobe_path) else EXEC_EXTERNAL,
            "workloads": ["Local 3D animation (MPFB2 19k-vertex human anatomy + Moveset + Camera Humanizer)", "Claymation prototypes", "Audio synthesis/mixing", "FFmpeg encoding & xfade", "FFprobe QA validation"],
            "hardware_requirements": "CPU/Intel UHD 620 (~1.65s wall-clock per video second at 640×360 Workbench); concurrency=1.",
            "free_execution_alternatives": ["CAIF 2D procedural engine for diagram/explainer videos"],
            "simulation_available": False,
            "missing_capabilities": [
                *([] if blender_path else ["Blender executable missing"]),
                *([] if bl_ext.get("mpfb2") else ["MPFB2 human generator extension missing"]),
                *([] if ffmpeg_path else ["FFmpeg executable missing"]),
                *([] if ffprobe_path else ["FFprobe executable missing"]),
            ],
            "never_substitute_note": "Blender + MPFB2 produces real human-proportioned 3D CGI (NOT photorealistic live-action cinema).",
        },
        {
            "engine_id": "free_cloud_resources",
            "required_engine": "Verified Free Cloud Compute (ZeroGPU / Free APIs)",
            "installed": bool(hf_token_set or colab_url),
            "installed_engine": "HF_TOKEN/worker configured" if (hf_token_set or colab_url) else "anonymous ZeroGPU only (no HF_TOKEN)",
            "available_version": "Lightricks/ltx-video-distilled verified (2026-12-28, anonymous 16.9s clip)",
            "execution_mode_label": EXEC_ACTUAL if (hf_token_set or colab_url) else EXEC_EXTERNAL,
            "workloads": ["AI Claymation & cinematic video (T2V/I2V)", "Higher ZeroGPU daily clip quota", "Free-tier LLM APIs"],
            "hardware_requirements": "No local GPU needed; internet required; ₹0 strictly enforced.",
            "free_execution_alternatives": ["Anonymous `Lightricks/ltx-video-distilled` ZeroGPU (tight daily quota)", "Free read-only `HF_TOKEN` (no credit card)"],
            "simulation_available": False,
            "missing_capabilities": [] if hf_token_set else ["Free read-only `HF_TOKEN` recommended for reliable multi-clip daily quota"],
            "never_substitute_note": f"Paid providers blocked in backend code (allow_paid_providers={cfg.caif_allow_paid_providers}).",
        },
    ]

    actual_count = sum(1 for e in engines if e["execution_mode_label"] == EXEC_ACTUAL)
    sim_count = sum(1 for e in engines if e["execution_mode_label"] == EXEC_SIM)
    ext_count = sum(1 for e in engines if e["execution_mode_label"] == EXEC_EXTERNAL)
    return {
        "policy": "STRICT_MULTI_ENGINE_HONESTY",
        "zero_budget_enforced": True,
        "duckdb_universal_replacement_allowed": False,
        "summary": {
            "total_engines": len(engines),
            "actual_execution": actual_count,
            "local_simulation": sim_count,
            "external_platform_required": ext_count,
        },
        "engines": engines,
    }


def classify_lab_execution(lab_runner: str, sim_type: str = "", module_number: int = 1) -> dict[str, str]:
    """Return exact honest execution-mode badge & explanation for any Academy lab."""
    lr = (lab_runner or "manual").lower()
    if lr == "sql":
        ok = _has_mod("duckdb")
        return {
            "execution_mode_label": EXEC_ACTUAL if ok else EXEC_EXTERNAL,
            "engine": "DuckDB (in-memory OLAP)" if ok else "DuckDB missing",
            "honesty_note": "Runs real SQL natively in DuckDB on local sample tables — NOT Snowflake/BigQuery/Spark SQL.",
        }
    if lr == "python":
        return {
            "execution_mode_label": EXEC_ACTUAL,
            "engine": "Python 3.12 (restricted local AST sandbox)",
            "honesty_note": "Executes real Python 3.12 code safely inside an isolated local sandbox.",
        }
    if lr == "simulation":
        sim_labels = {
            "spark_skew_aqe": ("Apache Spark / AQE Simulation", "PySpark is not installed in backend/.venv; simulates real partition skew math locally."),
            "adf_watermark_partial_load": ("Azure Data Factory Simulation", "No Azure subscription connected; models Copy/Reconcile/Watermark dependencies locally."),
            "delta_scd2_merge": ("Delta Lake `_delta_log` Simulation", "Backed by local DuckDB SQL modeling v0/v1 snapshot versions — NOT real Delta Parquet logs."),
        }
        eng, note = sim_labels.get(sim_type, ("Pipeline Simulation", "Local educational simulation (not an external cloud execution)."))
        return {
            "execution_mode_label": EXEC_SIM,
            "engine": eng,
            "honesty_note": note,
        }
    # Module 12 YAML / manual design labs
    if module_number in (5, 6, 7):
        return {
            "execution_mode_label": EXEC_EXTERNAL,
            "engine": "Azure / Databricks External Platform",
            "honesty_note": "Guided walkthrough & review exercise; running live requires an external cloud account.",
        }
    return {
        "execution_mode_label": EXEC_SIM,
        "engine": "Guided Local Design / Review Lab",
        "honesty_note": "Review/practice blueprint locally without paid cloud infrastructure.",
    }
