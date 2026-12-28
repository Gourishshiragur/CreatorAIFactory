from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, List

from cryptography.fernet import Fernet
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
_TOOL_VERIFY_CACHE: dict[tuple[str, str], dict[str, Any]] = {}


def _common_ffmpeg_tool_candidates(tool_name: str) -> list[Path]:
    """Search standard Windows install locations when PATH is stale or minimal."""
    exe = f"{tool_name}.exe" if os.name == "nt" else tool_name
    candidates: list[Path] = []
    if os.name == "nt":
        local_app_data_env = os.environ.get("LOCALAPPDATA", "").strip()
        user_profile_env = os.environ.get("USERPROFILE", "").strip()
        if local_app_data_env:
            local_app_data = Path(local_app_data_env)
            candidates.append(local_app_data / "Microsoft" / "WinGet" / "Links" / exe)
            winget_pkgs = local_app_data / "Microsoft" / "WinGet" / "Packages"
            if winget_pkgs.exists():
                for pkg_dir in sorted(winget_pkgs.glob("*FFmpeg*"), reverse=True):
                    candidates.extend(sorted(pkg_dir.glob(f"*/bin/{exe}"), reverse=True))
                    candidates.extend(sorted(pkg_dir.glob(f"bin/{exe}"), reverse=True))
        if user_profile_env:
            candidates.append(Path(user_profile_env) / "scoop" / "shims" / exe)
        candidates.extend([
            Path(r"C:\ffmpeg\bin") / exe,
            Path(r"C:\Program Files\ffmpeg\bin") / exe,
            Path(r"C:\ProgramData\chocolatey\bin") / exe,
            Path(r"D:\ffmpeg\bin") / exe,
        ])
    return candidates


def _resolve_ffmpeg_family(configured_path: str, tool_name: str) -> str | None:
    if configured_path:
        cfg_p = Path(configured_path)
        if cfg_p.is_file():
            return str(cfg_p.resolve())
    found = shutil.which(tool_name)
    if found:
        return str(Path(found).resolve())
    for cand in _common_ffmpeg_tool_candidates(tool_name):
        if cand.is_file():
            return str(cand.resolve())
    return None


def _parse_tool_version(tool_name: str, output: str) -> str:
    first_line = next((ln.strip() for ln in output.splitlines() if ln.strip()), "")
    if tool_name == "blender":
        m = re.search(r"Blender\s+([\d.]+)", output, re.IGNORECASE)
        return f"Blender {m.group(1)}" if m else first_line
    m = re.search(rf"{re.escape(tool_name)}\s+version\s+([^\s]+)", first_line, re.IGNORECASE)
    return f"{tool_name.upper()} {m.group(1)}" if m else first_line


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core runtime
    caif_env: str = "development"
    caif_zero_budget_mode: bool = True
    caif_allow_paid_providers: bool = False
    caif_prefer_cloud_free_only: bool = True
    caif_allow_public_auto_publish: bool = False
    caif_host: str = "127.0.0.1"
    caif_port: int = 8000
    caif_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Security / Encryption
    caif_encryption_key: str = ""

    # Database
    caif_database_url: str = Field(default=f"sqlite:///{(REPO_ROOT / 'storage' / 'caif.db').as_posix()}")
    caif_checkpoint_db_path: str = Field(default=str(REPO_ROOT / "storage" / "checkpoints.db"))

    # Hardware & concurrency limits
    caif_max_heavy_concurrency: int = 1
    caif_min_free_ram_mb: int = 512
    caif_min_free_disk_gb: float = 1.5
    caif_worker_poll_seconds: float = 2.0
    caif_enable_embedded_worker: bool = True

    # Local tool paths
    caif_ollama_base_url: str = "http://127.0.0.1:11434"
    caif_ollama_default_model: str = "llama3.2:3b"
    caif_ffmpeg_path: str = ""
    caif_ffprobe_path: str = ""
    caif_blender_path: str = ""

    # Optional free-tier cloud LLM keys (strictly optional, NO billing)
    gemini_api_key: str = ""
    gemini_free_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_free_model: str = "openai/gpt-oss-20b"
    openrouter_api_key: str = ""
    openrouter_free_model: str = "openrouter/free"
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_text_model: str = "@cf/meta/llama-3.1-8b-instruct"
    cloudflare_image_model: str = "@cf/black-forest-labs/flux-1-schnell"
    nvidia_api_key: str = ""
    nvidia_free_model: str = "meta/llama-3.1-8b-instruct"
    cerebras_api_key: str = ""
    cerebras_free_model: str = "llama3.1-8b"
    mistral_api_key: str = ""
    mistral_free_model: str = "mistral-small-latest"
    sambanova_api_key: str = ""
    sambanova_free_model: str = "Meta-Llama-3.3-70B-Instruct"
    cohere_api_key: str = ""
    cohere_free_model: str = "command-r-08-2024"
    github_models_token: str = ""
    github_free_model: str = "openai/gpt-4o-mini"

    # Optional free-tier cloud video / GPU workers (strictly ₹0, NO billing)
    hf_token: str = ""
    hf_video_space_id: str = "Lightricks/ltx-video-distilled"
    colab_video_api_url: str = ""
    kaggle_username: str = ""
    kaggle_key: str = ""

    # Optional free stock/audio APIs
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    unsplash_access_key: str = ""
    freesound_api_key: str = ""
    jamendo_client_id: str = ""

    # Optional GitHub token (public repos work unauthenticated at 60 req/hr)
    github_token: str = ""

    # Optional official YouTube API / OAuth
    youtube_api_key: str = ""
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_redirect_uri: str = "http://127.0.0.1:8000/api/publishing/youtube/callback"

    # Optional official Instagram Graph API
    instagram_app_id: str = ""
    instagram_app_secret: str = ""
    instagram_redirect_uri: str = "http://127.0.0.1:8000/api/publishing/instagram/callback"
    instagram_public_media_base_url: str = ""

    # LangGraph safety
    langgraph_strict_msgpack: str = "true"

    @property
    def repo_root(self) -> Path:
        return REPO_ROOT

    @property
    def storage_dir(self) -> Path:
        p = REPO_ROOT / "storage"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def media_dir(self) -> Path:
        p = REPO_ROOT / "media"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.caif_cors_origins.split(",") if o.strip()]

    def resolve_ffmpeg(self) -> str | None:
        return _resolve_ffmpeg_family(self.caif_ffmpeg_path, "ffmpeg")

    def resolve_ffprobe(self) -> str | None:
        return _resolve_ffmpeg_family(self.caif_ffprobe_path, "ffprobe")

    def resolve_blender(self) -> str | None:
        if self.caif_blender_path:
            cfg_p = Path(self.caif_blender_path)
            if cfg_p.is_file():
                return str(cfg_p.resolve())
        found = shutil.which("blender")
        if found:
            return str(Path(found).resolve())
        # Check common Windows install locations
        local_app_data_env = os.environ.get("LOCALAPPDATA", "").strip()
        candidates = [
            Path(r"C:\Program Files\Blender Foundation"),
            Path(r"D:\Blender Foundation"),
        ]
        if local_app_data_env:
            candidates.append(Path(local_app_data_env) / "Programs" / "Blender Foundation")
        for base in candidates:
            if base.exists():
                for exe in sorted(base.glob("Blender */blender.exe"), reverse=True):
                    if exe.is_file():
                        return str(exe.resolve())
        return None

    def verify_executable(self, tool_name: str, path: str | None, force_refresh: bool = False) -> dict[str, Any]:
        """Verify an executable actually runs by invoking its version command."""
        if not path:
            cfg_hint = getattr(self, f"caif_{tool_name}_path", "")
            if cfg_hint:
                err = f"Configured path not found: {cfg_hint}"
            else:
                err = f"{tool_name} executable not found in PATH or standard Windows install locations."
            return {
                "tool": tool_name,
                "installed": False,
                "verified": False,
                "path": "",
                "version": "",
                "raw_version_line": "",
                "error": err,
            }

        exe_path = Path(path)
        if not exe_path.is_file():
            return {
                "tool": tool_name,
                "installed": False,
                "verified": False,
                "path": str(exe_path),
                "version": "",
                "raw_version_line": "",
                "error": f"Executable file does not exist: {exe_path}",
            }

        try:
            mtime = str(exe_path.stat().st_mtime_ns)
        except OSError:
            mtime = ""
        cache_key = (tool_name, f"{exe_path.resolve()}|{mtime}")
        if not force_refresh and cache_key in _TOOL_VERIFY_CACHE:
            return _TOOL_VERIFY_CACHE[cache_key]

        version_flag = "--version" if tool_name == "blender" else "-version"
        try:
            proc = subprocess.run(
                [str(exe_path.resolve()), version_flag],
                capture_output=True,
                text=True,
                timeout=15,
            )
            combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
            first_line = next((ln.strip() for ln in combined.splitlines() if ln.strip()), "")
            if proc.returncode != 0:
                info = {
                    "tool": tool_name,
                    "installed": False,
                    "verified": False,
                    "path": str(exe_path.resolve()),
                    "version": "",
                    "raw_version_line": first_line,
                    "error": f"{tool_name} {version_flag} exited with code {proc.returncode}: {first_line[:240]}",
                }
            else:
                info = {
                    "tool": tool_name,
                    "installed": True,
                    "verified": True,
                    "path": str(exe_path.resolve()),
                    "version": _parse_tool_version(tool_name, combined),
                    "raw_version_line": first_line,
                    "error": "",
                }
        except Exception as exc:
            info = {
                "tool": tool_name,
                "installed": False,
                "verified": False,
                "path": str(exe_path.resolve()),
                "version": "",
                "raw_version_line": "",
                "error": f"Failed to execute {exe_path}: {str(exc)[:240]}",
            }
        _TOOL_VERIFY_CACHE[cache_key] = info
        return info

    def probe_media_tools(self, force_refresh: bool = False) -> dict[str, dict[str, Any]]:
        """Detect and verify Blender, FFmpeg, and FFprobe using one shared source of truth."""
        return {
            "blender": self.verify_executable("blender", self.resolve_blender(), force_refresh=force_refresh),
            "ffmpeg": self.verify_executable("ffmpeg", self.resolve_ffmpeg(), force_refresh=force_refresh),
            "ffprobe": self.verify_executable("ffprobe", self.resolve_ffprobe(), force_refresh=force_refresh),
        }

    def enforce_zero_budget(self) -> None:
        """Guarantee strict INR 0 policy at runtime."""
        if self.caif_zero_budget_mode and self.caif_allow_paid_providers:
            raise RuntimeError(
                "Zero-budget policy violation: CAIF_ALLOW_PAID_PROVIDERS cannot be true when CAIF_ZERO_BUDGET_MODE is true."
            )
        os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", self.langgraph_strict_msgpack)


def ensure_storage_dirs() -> None:
    for rel in [
        "storage",
        "storage/exports",
        "storage/jobs",
        "storage/projects",
        "storage/cache",
        "media/audio",
        "media/images",
        "media/thumbnails",
        "media/video",
    ]:
        (REPO_ROOT / rel).mkdir(parents=True, exist_ok=True)


def get_fernet(settings: Settings | None = None) -> Fernet:
    cfg = settings or get_settings()
    if cfg.caif_encryption_key.strip():
        return Fernet(cfg.caif_encryption_key.strip().encode("utf-8"))
    key_file = cfg.storage_dir / ".secret.key"
    if key_file.exists():
        key = key_file.read_bytes().strip()
        return Fernet(key)
    key = Fernet.generate_key()
    key_file.write_bytes(key)
    return Fernet(key)


def assert_python_runtime() -> dict:
    info = {
        "executable": sys.executable,
        "version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "matches_target_312": sys.version_info[:2] == (3, 12),
    }
    return info


@lru_cache
def get_settings() -> Settings:
    ensure_storage_dirs()
    s = Settings()
    s.enforce_zero_budget()
    return s
