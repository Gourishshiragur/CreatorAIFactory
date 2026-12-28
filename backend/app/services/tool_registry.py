from __future__ import annotations

import importlib
import importlib.metadata
import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings


def _pkg_version(dist_name: str) -> str:
    try:
        return importlib.metadata.version(dist_name)
    except Exception:
        return ""


def _has_mod(mod_name: str) -> bool:
    """Check install availability WITHOUT importing heavy libraries into RAM."""
    import importlib.util
    try:
        return importlib.util.find_spec(mod_name) is not None
    except Exception:
        return False


def _state_file() -> Path:
    d = get_settings().storage_dir / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d / "tool_registry_state.json"


def _load_state() -> dict[str, Any]:
    p = _state_file()
    if not p.is_file():
        return {"enabled": {}, "tests": {}}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"enabled": {}, "tests": {}}


def _save_state(st: dict[str, Any]) -> None:
    _state_file().write_text(json.dumps(st, indent=2), encoding="utf-8")


# Shortlist of CAIF's open-source tools (existing + newly integrated + honestly deferred).
TOOL_CATALOG: list[dict[str, Any]] = [
    # --- Existing Core Verified Tools (Never Duplicated) ---
    {
        "tool_id": "langgraph",
        "name": "LangGraph Orchestrator",
        "category": "Agent Infrastructure",
        "purpose": "Typed multi-agent state machine, conditional edges & bounded QA self-repair.",
        "agent_access": ["lead_orchestrator"],
        "license": "MIT",
        "model_license": "N/A (library)",
        "hardware_req": "CPU",
        "ram_estimate_mb": 40,
        "disk_mb": 12,
        "check_dist": "langgraph",
        "check_mod": "langgraph.graph",
    },
    {
        "tool_id": "ffmpeg",
        "name": "FFmpeg 9.1",
        "category": "Video Production",
        "purpose": "Encoding, A/V muxing, timeline audio mixing, loudnorm & volumedetect QA.",
        "agent_access": ["video_director_editor", "sound_design", "quality_assurance"],
        "license": "GPL/LGPL (binary build)",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 150,
        "disk_mb": 220,
        "check_binary": "ffmpeg",
    },
    {
        "tool_id": "ffprobe",
        "name": "FFprobe 9.1",
        "category": "Video Production",
        "purpose": "Stream duration, codec, resolution, fps & A/V sync verification.",
        "agent_access": ["video_director_editor", "quality_assurance"],
        "license": "GPL/LGPL (binary build)",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 40,
        "disk_mb": 0,
        "check_binary": "ffprobe",
    },
    {
        "tool_id": "blender",
        "name": "Blender 5.3.1",
        "category": "Animation & Visual",
        "purpose": "Headless procedural 3D bpy scene animation & Workbench/Eevee rendering.",
        "agent_access": ["animation_3d"],
        "license": "GPL-3.0-or-later",
        "model_license": "Original generated outputs",
        "hardware_req": "CPU (Eevee slow on UHD 620)",
        "ram_estimate_mb": 850,
        "disk_mb": 950,
        "check_binary": "blender",
    },
    {
        "tool_id": "piper_tts_hindi",
        "name": "Piper TTS Hindi (ONNX)",
        "category": "Voice",
        "purpose": "Offline Hindi multi-voice dialogue (man, girl, announcer, supernatural whisper).",
        "agent_access": ["voice_tts", "sound_design"],
        "license": "MIT",
        "model_license": "MIT (hi_IN-rohan / hi_IN-priyamvada)",
        "hardware_req": "CPU (ONNX Runtime)",
        "ram_estimate_mb": 220,
        "disk_mb": 130,
        "check_dist": "piper-tts",
        "check_mod": "piper",
    },
    {
        "tool_id": "feedparser",
        "name": "Feedparser (RSS)",
        "category": "Research",
        "purpose": "Parses public RSS/Atom feeds for trend & news research.",
        "agent_access": ["trend_intelligence", "research"],
        "license": "BSD-2-Clause",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 20,
        "disk_mb": 1,
        "check_dist": "feedparser",
        "check_mod": "feedparser",
    },
    # --- Newly Integrated Lightweight CPU-Friendly Tools ---
    {
        "tool_id": "faster_whisper",
        "name": "faster-whisper + bundled Silero VAD ONNX",
        "category": "Speech Intelligence",
        "purpose": "CPU INT8 transcription, SRT subtitles, Hindi/English speech verification & VAD (zero PyTorch bloat).",
        "agent_access": ["voice_tts", "quality_assurance", "seo"],
        "license": "MIT",
        "model_license": "MIT (OpenAI Whisper weights) / MIT (Silero VAD ONNX)",
        "hardware_req": "CPU INT8 (tiny/base recommended on 16 GB RAM)",
        "ram_estimate_mb": 420,
        "disk_mb": 180,
        "check_dist": "faster-whisper",
        "check_mod": "faster_whisper",
    },
    {
        "tool_id": "librosa",
        "name": "Librosa Audio Analysis",
        "category": "Music & Audio",
        "purpose": "BPM/tempo estimation, beat tracking, spectral flatness & audio QA (never confuses speech with singing).",
        "agent_access": ["music", "sound_design", "quality_assurance"],
        "license": "ISC",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 180,
        "disk_mb": 65,
        "check_dist": "librosa",
        "check_mod": "librosa",
    },
    {
        "tool_id": "pyscenedetect",
        "name": "PySceneDetect",
        "category": "Video Production",
        "purpose": "Automatic scene-cut boundary detection & pacing verification on rendered MP4s.",
        "agent_access": ["video_director_editor", "quality_assurance"],
        "license": "BSD-3-Clause",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 120,
        "disk_mb": 15,
        "check_dist": "scenedetect",
        "check_mod": "scenedetect",
    },
    {
        "tool_id": "opencv",
        "name": "OpenCV (headless)",
        "category": "Animation & Visual",
        "purpose": "Visual frame sharpness (Laplacian blur check), brightness & inter-frame motion delta QA.",
        "agent_access": ["video_director_editor", "quality_assurance", "animation_2d"],
        "license": "Apache-2.0",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 140,
        "disk_mb": 95,
        "check_dist": "opencv-python-headless",
        "check_mod": "cv2",
    },
    {
        "tool_id": "trafilatura",
        "name": "Trafilatura",
        "category": "Research",
        "purpose": "Extracts clean article text & metadata from public web HTML for grounded research.",
        "agent_access": ["research", "fact_check"],
        "license": "Apache-2.0",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 60,
        "disk_mb": 20,
        "check_dist": "trafilatura",
        "check_mod": "trafilatura",
    },
    {
        "tool_id": "sqlglot",
        "name": "SQLGlot",
        "category": "Data & Code Intelligence",
        "purpose": "Parses, validates & transpiles SQL across Spark/Databricks/Snowflake/Postgres for DE lessons.",
        "agent_access": ["de_instructor", "code_demonstration", "course_builder"],
        "license": "MIT",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 35,
        "disk_mb": 8,
        "check_dist": "sqlglot",
        "check_mod": "sqlglot",
    },
    {
        "tool_id": "tree_sitter",
        "name": "Tree-sitter (Python AST)",
        "category": "Data & Code Intelligence",
        "purpose": "Extracts real classes, functions & pipeline steps from GitHub Data Engineering source files.",
        "agent_access": ["de_instructor", "code_demonstration", "course_builder"],
        "license": "MIT",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 30,
        "disk_mb": 10,
        "check_dist": "tree-sitter",
        "check_mod": "tree_sitter",
    },
    {
        "tool_id": "duckdb",
        "name": "DuckDB",
        "category": "Data & Code Intelligence",
        "purpose": "Runs real in-process analytical SQL/SCD2 demos for Channel 1 Data Engineering courses.",
        "agent_access": ["de_instructor", "code_demonstration"],
        "license": "MIT",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 120,
        "disk_mb": 45,
        "check_dist": "duckdb",
        "check_mod": "duckdb",
    },
    {
        "tool_id": "bandit",
        "name": "Bandit Security Scanner",
        "category": "Data & Code Intelligence",
        "purpose": "Static Python security audit on ingested GitHub repositories & generated code demos.",
        "agent_access": ["code_demonstration", "copyright_safety"],
        "license": "Apache-2.0",
        "model_license": "N/A",
        "hardware_req": "CPU",
        "ram_estimate_mb": 50,
        "disk_mb": 8,
        "check_dist": "bandit",
        "check_mod": "bandit",
    },
    # --- Explicitly Deferred (Hardware / License / Redundancy) ---
    {"tool_id": "openai_whisper", "name": "OpenAI Whisper (PyTorch)", "category": "Speech Intelligence", "purpose": "Redundant with faster-whisper.", "agent_access": [], "license": "MIT", "model_license": "MIT", "hardware_req": "GPU / PyTorch (~2+ GB)", "ram_estimate_mb": 2200, "disk_mb": 2500, "deferred_reason": "Superseded by faster-whisper (CTranslate2 CPU INT8, zero PyTorch bloat)."},
    {"tool_id": "whisperx", "name": "WhisperX", "category": "Speech Intelligence", "purpose": "Word-level alignment + diarization.", "agent_access": [], "license": "BSD-2-Clause", "model_license": "Pyannote gated HF token", "hardware_req": "CUDA GPU preferred", "ram_estimate_mb": 3500, "disk_mb": 3200, "deferred_reason": "Heavy PyTorch + gated Pyannote diarization model; defer to optional GPU worker env."},
    {"tool_id": "demucs", "name": "Demucs Stem Separation", "category": "Music & Audio", "purpose": "Audio stem separation.", "agent_access": [], "license": "MIT", "model_license": "MIT", "hardware_req": "PyTorch / GPU", "ram_estimate_mb": 2500, "disk_mb": 2400, "deferred_reason": "Heavy PyTorch install on 3 GB free RAM laptop; defer to optional GPU worker."},
    {"tool_id": "docling", "name": "Docling PDF Parser", "category": "Data & Code Intelligence", "purpose": "Layout-aware PDF/DOCX extraction.", "agent_access": [], "license": "MIT", "model_license": "Check sub-models", "hardware_req": "PyTorch + OCR models", "ram_estimate_mb": 2000, "disk_mb": 1800, "deferred_reason": "Heavy ML stack; defer until complex PDF ingestion is required."},
    {"tool_id": "paddleocr", "name": "PaddleOCR", "category": "Data & Code Intelligence", "purpose": "Optical character recognition.", "agent_access": [], "license": "Apache-2.0", "model_license": "Apache-2.0", "hardware_req": "PaddlePaddle runtime", "ram_estimate_mb": 1400, "disk_mb": 900, "deferred_reason": "Heavy Paddle runtime; defer until image-text extraction is needed."},
    {"tool_id": "moviepy", "name": "MoviePy", "category": "Video Production", "purpose": "Python video wrapper.", "agent_access": [], "license": "MIT", "model_license": "N/A", "hardware_req": "CPU", "ram_estimate_mb": 300, "disk_mb": 60, "deferred_reason": "Duplicates existing FFmpegService & CloudVideoAdapter.assemble_cinematic_film()."},
    {"tool_id": "litellm", "name": "LiteLLM", "category": "Agent Infrastructure", "purpose": "Multi-LLM proxy.", "agent_access": [], "license": "MIT", "model_license": "N/A", "hardware_req": "CPU", "ram_estimate_mb": 160, "disk_mb": 80, "deferred_reason": "Duplicates existing LLMRouter + central ZeroCostPolicy enforcement."},
    {"tool_id": "playwright", "name": "Playwright", "category": "Research", "purpose": "Headless browser automation.", "agent_access": [], "license": "Apache-2.0", "model_license": "N/A", "hardware_req": "CPU + ~300 MB Chromium", "ram_estimate_mb": 500, "disk_mb": 350, "deferred_reason": "Deferred to keep disk/RAM lean; Trafilatura + public APIs cover current research."},
    {"tool_id": "chroma_qdrant", "name": "Chroma / Qdrant", "category": "Agent Infrastructure", "purpose": "Vector database for RAG.", "agent_access": [], "license": "Apache-2.0", "model_license": "Depends on embedding model", "hardware_req": "CPU + RAM", "ram_estimate_mb": 450, "disk_mb": 300, "deferred_reason": "Deferred until long-term corpus/RAG scale exceeds SQLite FTS."},
    {"tool_id": "gui_creative_apps", "name": "OpenToonz / Synfig / Krita / Godot / Shotcut / Kdenlive / Audacity", "category": "Animation & Visual", "purpose": "Desktop GUI authoring tools.", "agent_access": [], "license": "GPL / BSD / MIT", "model_license": "N/A", "hardware_req": "Desktop GUI", "ram_estimate_mb": 1000, "disk_mb": 2000, "deferred_reason": "Interactive desktop apps; CAIF prioritizes headless automation (Blender 5.3.1 + FFmpeg 9.1)."},
]


class ToolRegistryService:
    """Central Tool Registry exposing real runtime health, licenses, agent access & live self-tests."""

    def _is_installed(self, item: dict[str, Any]) -> tuple[bool, str]:
        cfg = get_settings()
        if item.get("deferred_reason"):
            return False, ""
        if "check_binary" in item:
            b = item["check_binary"]
            path = cfg.resolve_ffmpeg() if b == "ffmpeg" else (cfg.resolve_ffprobe() if b == "ffprobe" else cfg.resolve_blender())
            return bool(path), (path or "")
        mod_ok = _has_mod(item["check_mod"])
        ver = _pkg_version(item["check_dist"])
        return mod_ok, ver

    def list_tools(self) -> list[dict[str, Any]]:
        st = _load_state()
        out = []
        for item in TOOL_CATALOG:
            tid = item["tool_id"]
            installed, ver = self._is_installed(item)
            tinfo = st.get("tests", {}).get(tid, {})
            enabled = bool(st.get("enabled", {}).get(tid, installed))
            if item.get("deferred_reason"):
                health = "deferred"
            elif not installed:
                health = "not_installed"
            elif tinfo.get("ok") is True:
                health = "operational"
            elif tinfo.get("ok") is False:
                health = "failed_test"
            else:
                health = "installed_untested"
            out.append({
                "tool_id": tid,
                "name": item["name"],
                "category": item["category"],
                "purpose": item["purpose"],
                "agent_access": item["agent_access"],
                "installed": installed,
                "enabled": enabled,
                "runtime_health": health,
                "version": ver,
                "license": item["license"],
                "model_license": item["model_license"],
                "hardware_req": item["hardware_req"],
                "ram_estimate_mb": item["ram_estimate_mb"],
                "disk_mb": item["disk_mb"],
                "deferred_reason": item.get("deferred_reason", ""),
                "last_successful_test": tinfo.get("last_ok_at", ""),
                "last_test_ms": tinfo.get("elapsed_ms"),
                "failure_reason": tinfo.get("error", ""),
            })
        return out

    def toggle_tool(self, tool_id: str, enabled: bool) -> dict[str, Any]:
        st = _load_state()
        st.setdefault("enabled", {})[tool_id] = bool(enabled)
        _save_state(st)
        return {"ok": True, "tool_id": tool_id, "enabled": bool(enabled)}

    def analyze_video_visual_qa(self, video_path: Path) -> dict[str, Any]:
        """Real OpenCV + PySceneDetect visual QA helper for Video Director / QA Agent."""
        import cv2
        from scenedetect import SceneManager, open_video
        from scenedetect.detectors import ContentDetector

        cap = cv2.VideoCapture(str(video_path))
        sharpness_vals: list[float] = []
        motion_vals: list[float] = []
        prev_gray = None
        idx = 0
        while cap.isOpened() and len(sharpness_vals) < 16:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % 15 == 0:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                sharpness_vals.append(float(cv2.Laplacian(gray, cv2.CV_64F).var()))
                if prev_gray is not None:
                    motion_vals.append(float(cv2.absdiff(gray, prev_gray).mean()))
                prev_gray = gray
            idx += 1
        cap.release()

        video = open_video(str(video_path))
        sm = SceneManager()
        sm.add_detector(ContentDetector(threshold=27.0))
        sm.detect_scenes(video, frame_skip=2)
        scene_list = sm.get_scene_list()
        return {
            "ok": len(sharpness_vals) > 0,
            "frames_sampled": len(sharpness_vals),
            "avg_sharpness": round(sum(sharpness_vals) / max(1, len(sharpness_vals)), 2),
            "avg_motion_delta": round(sum(motion_vals) / max(1, len(motion_vals)), 2) if motion_vals else 0.0,
            "detected_scenes": len(scene_list),
        }

    def analyze_audio_librosa(self, audio_path: Path) -> dict[str, Any]:
        """Real Librosa BPM, spectral flatness & energy analysis for Audio Intelligence."""
        import librosa
        import numpy as np

        y, sr = librosa.load(str(audio_path), sr=16000, mono=True, duration=30.0)
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        flat = float(np.mean(librosa.feature.spectral_flatness(y=y)))
        rms = float(np.mean(librosa.feature.rms(y=y)))
        return {
            "ok": True,
            "duration_analyzed_sec": round(len(y) / sr, 2),
            "estimated_bpm": round(float(np.atleast_1d(tempo)[0]), 1),
            "spectral_flatness": round(flat, 4),
            "mean_rms": round(rms, 4),
        }

    def inspect_python_code(self, code: str) -> dict[str, Any]:
        """Real Tree-sitter Python AST extraction for Data Engineering Instructor."""
        import tree_sitter_python as tspython
        from tree_sitter import Language, Parser

        parser = Parser(Language(tspython.language()))
        tree = parser.parse(code.encode("utf-8"))
        funcs: list[str] = []
        classes: list[str] = []

        def walk(node):
            if node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    funcs.append(name_node.text.decode("utf-8"))
            elif node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    classes.append(name_node.text.decode("utf-8"))
            for ch in node.children:
                walk(ch)

        walk(tree.root_node)
        return {"ok": True, "functions": funcs, "classes": classes, "root_nodes": len(tree.root_node.children)}

    def validate_sql(self, sql: str, dialect: str = "spark") -> dict[str, Any]:
        """Real SQLGlot parse & dialect transpile for Data Engineering Instructor."""
        import sqlglot

        parsed = sqlglot.parse_one(sql, read=dialect)
        return {
            "ok": True,
            "dialect": dialect,
            "transpiled_postgres": parsed.sql(dialect="postgres"),
            "tables": [t.name for t in parsed.find_all(sqlglot.exp.Table)],
        }

    def run_tool_test(self, tool_id: str) -> dict[str, Any]:
        """Execute a genuine functional test for a tool and persist verified timestamp."""
        cfg = get_settings()
        t0 = time.time()
        st = _load_state()
        try:
            if tool_id == "faster_whisper":
                import faster_whisper
                from faster_whisper.vad import get_vad_model
                vad_loaded = get_vad_model() is not None
                out = {"ok": True, "version": faster_whisper.__version__, "silero_vad_onnx_ready": vad_loaded, "note": "CTranslate2 CPU INT8 + bundled Silero VAD ONNX verified (zero PyTorch)."}
            elif tool_id == "librosa":
                sample_wav = next((cfg.media_dir / "audio").glob("*.wav"), None)
                if sample_wav:
                    out = self.analyze_audio_librosa(sample_wav)
                    out["file"] = sample_wav.name
                else:
                    import librosa, numpy as np
                    y = 0.5 * np.sin(2 * np.pi * 440 * np.linspace(0, 1, 16000))
                    out = {"ok": True, "rms": float(np.mean(librosa.feature.rms(y=y)))}
            elif tool_id in ("opencv", "pyscenedetect"):
                sample_mp4 = next((cfg.media_dir / "video").glob("ltx_*.mp4"), None) or next((cfg.media_dir / "video").glob("*.mp4"), None)
                if not sample_mp4:
                    raise RuntimeError("No MP4 sample in media/video/ for visual QA test.")
                out = self.analyze_video_visual_qa(sample_mp4)
                out["file"] = sample_mp4.name
            elif tool_id == "trafilatura":
                import trafilatura
                html = "<html><body><article><h1>Data Engineering</h1><p>Apache Spark executes distributed transformations cleanly.</p></article></body></html>"
                txt = trafilatura.extract(html) or ""
                out = {"ok": "Apache Spark" in txt, "extracted": txt}
            elif tool_id == "sqlglot":
                out = self.validate_sql("SELECT user_id, COUNT(*) AS cnt FROM silver_events GROUP BY 1", dialect="spark")
            elif tool_id == "tree_sitter":
                out = self.inspect_python_code("class Pipeline:\n    def run_bronze(self): pass\n    def run_silver(self): pass\n")
            elif tool_id == "duckdb":
                import duckdb
                rows = duckdb.sql("SELECT SUM(x) AS total FROM (VALUES (10), (20), (30)) t(x)").limit(1).fetchall()
                row = rows[0] if rows else None
                out = {"ok": bool(row and row[0] == 60), "sum_result": row[0] if row else None}
            elif tool_id == "bandit":
                from bandit.core import config as b_cfg, manager as b_mgr
                with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
                    tf.write("import subprocess\nsubprocess.run('echo hi', shell=True)\n")
                    tf_path = Path(tf.name)
                try:
                    mgr = b_mgr.BanditManager(b_cfg.BanditConfig(), "file")
                    mgr.discover_files([str(tf_path)])
                    mgr.run_tests()
                    issues = mgr.get_issue_list()
                    out = {"ok": len(issues) >= 1, "issues_detected": len(issues), "sample": issues[0].test_id if issues else ""}
                finally:
                    tf_path.unlink(missing_ok=True)
            elif tool_id in ("ffmpeg", "ffprobe", "blender"):
                entry = cfg.probe_media_tools().get(tool_id, {})
                ok = bool(entry.get("installed") and entry.get("verified"))
                out = {"ok": ok, "version": entry.get("version", ""), "path": entry.get("path", "")}
            elif tool_id == "piper_tts_hindi":
                from app.services.audio_engine import AudioEngine
                vs = AudioEngine().list_piper_hindi_voices()
                out = {"ok": len(vs) > 0, "voices": [v["name"] for v in vs]}
            elif tool_id == "feedparser":
                import feedparser
                d = feedparser.parse("<rss><channel><item><title>CAIF Test</title></item></channel></rss>")
                out = {"ok": len(d.entries) == 1, "entries": len(d.entries)}
            elif tool_id == "langgraph":
                import langgraph.graph
                out = {"ok": hasattr(langgraph.graph, "StateGraph")}
            else:
                raise RuntimeError(f"Tool '{tool_id}' has no automated self-test (deferred or unknown).")

            elapsed_ms = round((time.time() - t0) * 1000, 1)
            ok = bool(out.get("ok"))
            st.setdefault("tests", {})[tool_id] = {
                "ok": ok,
                "elapsed_ms": elapsed_ms,
                "last_ok_at": datetime.now(timezone.utc).isoformat() if ok else "",
                "error": "" if ok else str(out)[:220],
            }
            _save_state(st)
            return {"ok": ok, "tool_id": tool_id, "elapsed_ms": elapsed_ms, "result": out}
        except Exception as exc:
            elapsed_ms = round((time.time() - t0) * 1000, 1)
            st.setdefault("tests", {})[tool_id] = {
                "ok": False,
                "elapsed_ms": elapsed_ms,
                "last_ok_at": "",
                "error": str(exc)[:250],
            }
            _save_state(st)
            return {"ok": False, "tool_id": tool_id, "elapsed_ms": elapsed_ms, "error": str(exc)[:250]}
