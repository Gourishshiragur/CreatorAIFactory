from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any

from app.config import get_settings


@dataclass
class SystemResources:
    os_name: str
    cpu_count: int
    total_ram_mb: float
    free_ram_mb: float
    disk_d_free_gb: float
    disk_d_total_gb: float
    disk_c_free_gb: float
    ffmpeg_path: str | None
    ffprobe_path: str | None
    blender_path: str | None
    gpu_summary: str
    has_cuda: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "os": self.os_name,
            "cpu_count": self.cpu_count,
            "total_ram_mb": round(self.total_ram_mb, 1),
            "free_ram_mb": round(self.free_ram_mb, 1),
            "used_ram_pct": round((1 - self.free_ram_mb / self.total_ram_mb) * 100, 1) if self.total_ram_mb else 0,
            "disk_d_free_gb": round(self.disk_d_free_gb, 2),
            "disk_d_total_gb": round(self.disk_d_total_gb, 2),
            "disk_c_free_gb": round(self.disk_c_free_gb, 2),
            "ffmpeg_available": bool(self.ffmpeg_path),
            "ffmpeg_path": self.ffmpeg_path or "",
            "ffprobe_available": bool(self.ffprobe_path),
            "ffprobe_path": self.ffprobe_path or "",
            "blender_available": bool(self.blender_path),
            "blender_path": self.blender_path or "",
            "gpu_summary": self.gpu_summary,
            "has_cuda": self.has_cuda,
        }


def _windows_memory() -> tuple[float, float]:
    """Return (total_mb, free_mb) without requiring psutil."""
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return stat.ullTotalPhys / (1024 * 1024), stat.ullAvailPhys / (1024 * 1024)
    except Exception:
        pass
    return 16384.0, 2048.0


def _detect_gpu() -> tuple[str, bool]:
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                text=True,
                timeout=3,
            ).strip()
            if out:
                return out.splitlines()[0], True
        except Exception:
            pass
    if os.name == "nt":
        try:
            import winreg
            key_path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as root:
                for i in range(10):
                    try:
                        subname = winreg.EnumKey(root, i)
                        if not subname.isdigit():
                            continue
                        with winreg.OpenKey(root, subname) as sub:
                            desc, _ = winreg.QueryValueEx(sub, "DriverDesc")
                            if desc:
                                return str(desc), "nvidia" in str(desc).lower()
                    except OSError:
                        continue
        except Exception:
            pass
    return "Integrated / Unknown GPU (CPU-only mode)", False


def get_system_resources() -> SystemResources:
    settings = get_settings()
    total_ram, free_ram = _windows_memory() if os.name == "nt" else (8192.0, 4096.0)
    try:
        repo_disk = shutil.disk_usage(settings.repo_root)
        d_free = repo_disk.free / (1024 ** 3)
        d_total = repo_disk.total / (1024 ** 3)
    except Exception:
        d_free, d_total = 0.0, 0.0
    try:
        c_disk = shutil.disk_usage("C:\\" if os.name == "nt" else "/")
        c_free = c_disk.free / (1024 ** 3)
    except Exception:
        c_free = 0.0
    gpu_name, has_cuda = _detect_gpu()
    return SystemResources(
        os_name=platform.platform(),
        cpu_count=os.cpu_count() or 1,
        total_ram_mb=total_ram,
        free_ram_mb=free_ram,
        disk_d_free_gb=d_free,
        disk_d_total_gb=d_total,
        disk_c_free_gb=c_free,
        ffmpeg_path=settings.resolve_ffmpeg(),
        ffprobe_path=settings.resolve_ffprobe(),
        blender_path=settings.resolve_blender(),
        gpu_summary=gpu_name,
        has_cuda=has_cuda,
    )


def check_resource_guard(min_ram_mb: float | None = None, min_disk_gb: float | None = None) -> tuple[bool, str]:
    settings = get_settings()
    res = get_system_resources()
    ram_req = min_ram_mb if min_ram_mb is not None else settings.caif_min_free_ram_mb
    disk_req = min_disk_gb if min_disk_gb is not None else settings.caif_min_free_disk_gb
    if res.free_ram_mb < ram_req:
        return False, f"Insufficient free RAM ({res.free_ram_mb:.0f} MB free < {ram_req:.0f} MB required)"
    if res.disk_d_free_gb < disk_req:
        return False, f"Insufficient free disk on workspace drive ({res.disk_d_free_gb:.2f} GB < {disk_req:.2f} GB required)"
    return True, "Resources OK"
