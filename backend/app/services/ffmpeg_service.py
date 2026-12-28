from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from app.config import get_settings


class FFmpegService:
    """Safe subprocess wrapper around FFmpeg / FFprobe (no shell=True)."""

    def __init__(self) -> None:
        self.cfg = get_settings()

    def probe(self, media_path: Path) -> dict[str, Any]:
        ffprobe = self.cfg.resolve_ffprobe()
        if not ffprobe:
            return {"ok": False, "error": "ffprobe not found"}
        if not media_path.exists():
            return {"ok": False, "error": f"File not found: {media_path}"}
        try:
            proc = subprocess.run(
                [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(media_path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode != 0:
                return {"ok": False, "error": proc.stderr[:400] or "ffprobe failed"}
            data = json.loads(proc.stdout)
            v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
            a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
            fmt = data.get("format", {})
            fmt_dur = float(fmt.get("duration") or 0.0)
            v_dur = float((v_stream or {}).get("duration") or fmt_dur) if v_stream else 0.0
            a_dur = float((a_stream or {}).get("duration") or fmt_dur) if a_stream else 0.0
            return {
                "ok": True,
                "duration_sec": fmt_dur,
                "video_duration_sec": round(v_dur, 3),
                "audio_duration_sec": round(a_dur, 3),
                "size_bytes": int(fmt.get("size") or media_path.stat().st_size),
                "bit_rate": int(fmt.get("bit_rate") or 0),
                "has_video": v_stream is not None,
                "has_audio": a_stream is not None,
                "video_codec": (v_stream or {}).get("codec_name", ""),
                "audio_codec": (a_stream or {}).get("codec_name", ""),
                "width": int((v_stream or {}).get("width") or 0),
                "height": int((v_stream or {}).get("height") or 0),
                "fps": (v_stream or {}).get("r_frame_rate", ""),
                "sample_rate": int((a_stream or {}).get("sample_rate") or 0),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:400]}

    def detect_black_frames(self, video_path: Path) -> list[str]:
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg or not video_path.exists():
            return []
        try:
            proc = subprocess.run(
                [ffmpeg, "-i", str(video_path), "-vf", "blackdetect=d=1.5:pix_th=0.10", "-an", "-f", "null", "-"],
                capture_output=True,
                text=True,
                timeout=45,
            )
            return [ln.strip() for ln in proc.stderr.splitlines() if "black_start:" in ln][:5]
        except Exception:
            return []

    def detect_silence(self, video_path: Path) -> list[str]:
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg or not video_path.exists():
            return []
        try:
            proc = subprocess.run(
                [ffmpeg, "-i", str(video_path), "-af", "silencedetect=noise=-45dB:d=2.5", "-vn", "-f", "null", "-"],
                capture_output=True,
                text=True,
                timeout=45,
            )
            return [ln.strip() for ln in proc.stderr.splitlines() if "silence_start:" in ln][:5]
        except Exception:
            return []

    def measure_loudness(self, media_path: Path) -> dict[str, Any]:
        """Measure actual mean and peak dB levels via FFmpeg volumedetect."""
        import re

        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg or not media_path.exists():
            return {"ok": False, "error": "ffmpeg missing or file not found"}
        try:
            proc = subprocess.run(
                [ffmpeg, "-i", str(media_path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
                capture_output=True,
                text=True,
                timeout=45,
            )
            mean_m = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB", proc.stderr)
            max_m = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB", proc.stderr)
            mean_db = float("-inf") if (mean_m and mean_m.group(1) == "-inf") else (float(mean_m.group(1)) if mean_m else None)
            max_db = float("-inf") if (max_m and max_m.group(1) == "-inf") else (float(max_m.group(1)) if max_m else None)
            return {
                "ok": mean_db is not None,
                "mean_volume_db": mean_db,
                "max_volume_db": max_db,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:250]}

    def extract_preview_frame(self, video_path: Path, output_png: Path, timestamp_sec: float = 1.0) -> bool:
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg or not video_path.exists():
            return False
        output_png.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [ffmpeg, "-y", "-ss", f"{timestamp_sec:.2f}", "-i", str(video_path), "-frames:v", "1", str(output_png)],
            capture_output=True,
            timeout=20,
        )
        return proc.returncode == 0 and output_png.exists()
