"""Automatic Official Kaggle Free Dual-T4 Batch GPU Runner (strict ₹0, zero public tunneling).

Uses Kaggle's official documented API (`kaggle datasets create/version`, `kaggle kernels push`,
`kaggle kernels status`, `kaggle kernels output`) with credentials held exclusively in CAIF's
encrypted D-drive store (`storage/secrets/provider_keys.enc`) and passed only via subprocess env.

- Zero passwords stored or requested.
- Zero public tunnels / web hosting on Kaggle (100% Kaggle ToS compliant batch ML workflow).
- Zero C-drive scatter (does NOT write ~/.kaggle/kaggle.json).
- Zero paid billing (~30 hrs/week free Dual T4 GPU tier).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.providers.secrets_and_policy import get_secret
from app.services.ffmpeg_service import FFmpegService


def _safe_slug(raw: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", (raw or "caif-job").lower()).strip("-")
    return (s or "caif-job")[:42]


def _kaggle_exe() -> str:
    venv_dir = Path(sys.executable).parent
    cand = venv_dir / ("kaggle.exe" if os.name == "nt" else "kaggle")
    return str(cand) if cand.is_file() else (shutil.which("kaggle") or "")


def _kaggle_env() -> tuple[dict[str, str] | None, str]:
    user = (get_secret("KAGGLE_USERNAME") or os.getenv("KAGGLE_USERNAME", "")).strip()
    key = (get_secret("KAGGLE_KEY") or os.getenv("KAGGLE_KEY", "")).strip()
    if not user or not key:
        return None, "Missing KAGGLE_USERNAME or KAGGLE_KEY (add once from kaggle.com/settings -> Create New Token)."
    cfg = get_settings()
    kcfg_dir = cfg.storage_dir / "tmp" / "kaggle_cfg"
    kcfg_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["KAGGLE_USERNAME"] = user
    env["KAGGLE_KEY"] = key
    env["KAGGLE_CONFIG_DIR"] = str(kcfg_dir)
    return env, ""


def get_kaggle_status() -> dict[str, Any]:
    cfg = get_settings()
    exe = _kaggle_exe()
    user = (get_secret("KAGGLE_USERNAME") or os.getenv("KAGGLE_USERNAME", "")).strip()
    key_set = bool((get_secret("KAGGLE_KEY") or os.getenv("KAGGLE_KEY", "")).strip())
    nb_path = Path(__file__).resolve().parents[3] / "notebooks" / "caif_free_gpu_video_worker.ipynb"
    configured = bool(user and key_set)
    return {
        "ok": True,
        "cli_installed": bool(exe),
        "cli_path": exe,
        "username_set": bool(user),
        "username_preview": (user[:3] + "***") if len(user) > 3 else ("***" if user else ""),
        "key_configured": key_set,
        "configured": configured and bool(exe),
        "zero_budget_enforced": True,
        "free_quota_note": "~30 GPU hrs/week free Dual T4 (phone verification required once on kaggle.com, no credit card).",
        "notebook_path": str(nb_path),
        "notebook_exists": nb_path.is_file(),
        "setup_steps": (
            []
            if configured
            else [
                "1. Sign in once at https://www.kaggle.com/settings (free account, verify phone once for free T4x2 GPU, no card).",
                "2. Click 'Create New Token' under API -> downloads kaggle.json (contains username + key).",
                "3. Submit username & key once to POST /api/providers/kaggle-batch/credentials (stored encrypted on D:).",
                "4. After that, CAIF automatically pushes notebooks, runs on Free Dual T4, polls status, and downloads MP4s with zero manual uploads.",
            ]
        ),
    }


def prepare_kaggle_bundle(
    work_dir: Path,
    username: str,
    slug_base: str,
    pack_zip_path: Path | None = None,
    prompt_pack: dict[str, Any] | None = None,
    reference_images: list[Path] | None = None,
    model_choice: str = "wan22",
) -> dict[str, Any]:
    """Build private Kaggle dataset folder + GPU kernel folder strictly under D: `work_dir`."""
    clean_slug = _safe_slug(slug_base)
    ds_slug = f"{clean_slug}-data"
    kr_slug = f"{clean_slug}-gpu"
    ds_dir = work_dir / "dataset"
    kr_dir = work_dir / "kernel"
    if ds_dir.exists():
        shutil.rmtree(ds_dir)
    if kr_dir.exists():
        shutil.rmtree(kr_dir)
    ds_dir.mkdir(parents=True, exist_ok=True)
    kr_dir.mkdir(parents=True, exist_ok=True)

    # 1. Populate dataset folder (prompt_pack.json + refs/)
    if pack_zip_path and Path(pack_zip_path).is_file():
        with zipfile.ZipFile(pack_zip_path, "r") as zf:
            zf.extractall(ds_dir)
    else:
        if prompt_pack is None:
            raise ValueError("Either pack_zip_path or prompt_pack must be provided.")
        (ds_dir / "prompt_pack.json").write_text(json.dumps(prompt_pack, ensure_ascii=False, indent=2), encoding="utf-8")
        if reference_images:
            refs_out = ds_dir / "refs"
            refs_out.mkdir(parents=True, exist_ok=True)
            for p in reference_images:
                if Path(p).is_file():
                    shutil.copy2(str(p), str(refs_out / Path(p).name))

    (ds_dir / "dataset-metadata.json").write_text(
        json.dumps(
            {
                "title": f"CAIF {clean_slug} Input Data",
                "id": f"{username}/{ds_slug}",
                "licenses": [{"name": "CC0-1.0"}],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. Customize notebook copy to read directly from /kaggle/input/<ds_slug>/ and write MP4s to /kaggle/working/
    nb_src = Path(__file__).resolve().parents[3] / "notebooks" / "caif_free_gpu_video_worker.ipynb"
    nb = json.loads(nb_src.read_text(encoding="utf-8"))
    # Adjust Cell 2 MODEL_CHOICE
    nb["cells"][2]["source"] = [
        line.replace("MODEL_CHOICE = 'wan22'", f"MODEL_CHOICE = '{model_choice}'")
        for line in nb["cells"][2]["source"]
    ]
    # Adjust Cell 4 to auto-discover mounted Kaggle dataset input & write output ZIP to /kaggle/working
    c4_text = "".join(nb["cells"][4]["source"])
    c4_text = c4_text.replace(
        "WORK_PACK_DIR = Path('/tmp/caif_pack')",
        f"WORK_PACK_DIR = Path('/kaggle/input/{ds_slug}') if Path('/kaggle/input/{ds_slug}').is_dir() else Path('/tmp/caif_pack')",
    )
    c4_text = c4_text.replace(
        "OUT_DIR = Path('/tmp/caif_clips')",
        "OUT_DIR = Path('/kaggle/working/caif_clips') if Path('/kaggle/working').is_dir() else Path('/tmp/caif_clips')",
    )
    old_find = "pack_file = (WORK_PACK_DIR / PROMPT_PACK_PATH) if (WORK_PACK_DIR / PROMPT_PACK_PATH).is_file() else Path(PROMPT_PACK_PATH)"
    new_find = (
        "pack_candidates = list(Path('/kaggle/input').rglob('prompt_pack.json')) if Path('/kaggle/input').is_dir() else []\n"
        "if pack_candidates:\n"
        "    pack_file = pack_candidates[0]\n"
        "    WORK_PACK_DIR = pack_file.parent\n"
        "else:\n"
        "    pack_file = (WORK_PACK_DIR / PROMPT_PACK_PATH) if (WORK_PACK_DIR / PROMPT_PACK_PATH).is_file() else Path(PROMPT_PACK_PATH)"
    )
    if old_find in c4_text:
        c4_text = c4_text.replace(old_find, new_find)
    nb["cells"][4]["source"] = c4_text.splitlines(keepends=True)

    # Keep only Cells 1-4 (batch mode only — never spin up tunnels on Kaggle!)
    nb["cells"] = nb["cells"][:5]
    (kr_dir / "caif_batch_worker.ipynb").write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
    (kr_dir / "kernel-metadata.json").write_text(
        json.dumps(
            {
                "id": f"{username}/{kr_slug}",
                "title": f"CAIF {clean_slug} GPU Batch",
                "code_file": "caif_batch_worker.ipynb",
                "language": "python",
                "kernel_type": "notebook",
                "is_private": True,
                "enable_gpu": True,
                "enable_internet": True,
                "machine_shape": "NvidiaTeslaT4",
                "dataset_sources": [f"{username}/{ds_slug}"],
                "competition_sources": [],
                "kernel_sources": [],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "ok": True,
        "dataset_id": f"{username}/{ds_slug}",
        "kernel_id": f"{username}/{kr_slug}",
        "dataset_dir": str(ds_dir),
        "kernel_dir": str(kr_dir),
    }


def submit_batch_job(
    slug_base: str,
    pack_zip_path: Path | None = None,
    prompt_pack: dict[str, Any] | None = None,
    reference_images: list[Path] | None = None,
    model_choice: str = "wan22",
) -> dict[str, Any]:
    """Automatically upload private input dataset & launch free Kaggle Dual T4 batch kernel."""
    exe = _kaggle_exe()
    if not exe:
        return {"ok": False, "status": "cli_missing", "error": "kaggle CLI package is not installed."}
    env, err = _kaggle_env()
    if env is None:
        return {"ok": False, "status": "authentication_required", "error": err}

    cfg = get_settings()
    username = env["KAGGLE_USERNAME"]
    work_dir = cfg.storage_dir / "tmp" / "kaggle_jobs" / _safe_slug(slug_base)
    bundle = prepare_kaggle_bundle(
        work_dir=work_dir,
        username=username,
        slug_base=slug_base,
        pack_zip_path=pack_zip_path,
        prompt_pack=prompt_pack,
        reference_images=reference_images,
        model_choice=model_choice,
    )

    # Create dataset first; if already exists, create a new version cleanly
    ds_create = subprocess.run(
        [exe, "datasets", "create", "-p", bundle["dataset_dir"], "--dir-mode", "zip"],
        env=env, capture_output=True, text=True, timeout=180,
    )
    ds_out = (ds_create.stdout + "\n" + ds_create.stderr).strip()
    if ds_create.returncode != 0 and "already" in ds_out.lower():
        ds_ver = subprocess.run(
            [exe, "datasets", "version", "-p", bundle["dataset_dir"], "-m", f"CAIF auto update {datetime.now(timezone.utc).isoformat()}", "--dir-mode", "zip"],
            env=env, capture_output=True, text=True, timeout=180,
        )
        ds_out = (ds_ver.stdout + "\n" + ds_ver.stderr).strip()
        if ds_ver.returncode != 0:
            return {"ok": False, "status": "dataset_upload_failed", "error": ds_out[:400], "bundle": bundle}
    elif ds_create.returncode != 0:
        return {"ok": False, "status": "dataset_upload_failed", "error": ds_out[:400], "bundle": bundle}

    kr_push = subprocess.run(
        [exe, "kernels", "push", "-p", bundle["kernel_dir"]],
        env=env, capture_output=True, text=True, timeout=120,
    )
    kr_out = (kr_push.stdout + "\n" + kr_push.stderr).strip()
    if kr_push.returncode != 0:
        return {"ok": False, "status": "kernel_push_failed", "error": kr_out[:400], "bundle": bundle}

    state_file = work_dir / "state.json"
    state = {
        "kernel_id": bundle["kernel_id"],
        "dataset_id": bundle["dataset_id"],
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "model_choice": model_choice,
        "status": "submitted",
        "push_output": kr_out[:300],
    }
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return {"ok": True, **state}


def check_batch_status(kernel_id: str) -> dict[str, Any]:
    exe = _kaggle_exe()
    if not exe:
        return {"ok": False, "status": "cli_missing", "error": "kaggle CLI not installed."}
    env, err = _kaggle_env()
    if env is None:
        return {"ok": False, "status": "authentication_required", "error": err}
    r = subprocess.run([exe, "kernels", "status", kernel_id], env=env, capture_output=True, text=True, timeout=60)
    txt = (r.stdout + "\n" + r.stderr).strip()
    low = txt.lower()
    st = "complete" if "complete" in low else ("running" if "running" in low else ("queued" if "queued" in low else ("error" if "error" in low or r.returncode != 0 else "unknown")))
    return {"ok": r.returncode == 0, "kernel_id": kernel_id, "status": st, "raw": txt[:300]}


def download_batch_output(kernel_id: str, dest_dir: Path) -> dict[str, Any]:
    exe = _kaggle_exe()
    if not exe:
        return {"ok": False, "status": "cli_missing", "error": "kaggle CLI not installed."}
    env, err = _kaggle_env()
    if env is None:
        return {"ok": False, "status": "authentication_required", "error": err}
    dest_dir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([exe, "kernels", "output", kernel_id, "-p", str(dest_dir)], env=env, capture_output=True, text=True, timeout=300)
    txt = (r.stdout + "\n" + r.stderr).strip()
    if r.returncode != 0:
        return {"ok": False, "status": "download_failed", "error": txt[:400]}

    # Unzip caif_rendered_clips.zip if present
    zpath = dest_dir / "caif_rendered_clips.zip"
    if zpath.is_file():
        with zipfile.ZipFile(zpath, "r") as zf:
            zf.extractall(dest_dir)

    ff = FFmpegService()
    verified_clips = []
    for mp4 in sorted(dest_dir.rglob("*.mp4")):
        probe = ff.probe(mp4)
        if probe.get("ok") and probe.get("has_video") and float(probe.get("duration_sec") or 0) >= 1.0:
            verified_clips.append({"path": str(mp4), "duration_sec": round(float(probe.get("duration_sec") or 0), 2), "size_bytes": mp4.stat().st_size})
    return {
        "ok": len(verified_clips) > 0,
        "kernel_id": kernel_id,
        "dest_dir": str(dest_dir),
        "verified_clips": verified_clips,
        "raw": txt[:300],
    }
