from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any


class SVSAdapter:
    """Detects legitimate free local Singing Voice Synthesis tools (OpenUtau / Sinsy).

    Honest reality:
      - OpenUtau is a GUI desktop app (MIT license) running DiffSinger on CPU (English mature;
        Hindi/Kannada require custom community phonemizers/voicebanks). No native headless CLI renderer.
      - Sinsy web demo (sinsy.jp) has NO official automated REST API — automated scraping is forbidden.
      - CAIF exports real .mid and .musicxml scores to media/audio/ for clean vocal synthesis import,
        then verifies the returned WAV via acoustic FFT pitch gate (`verify_vocal_is_singing`).
    """

    def detect_local_svs(self) -> dict[str, Any]:
        openutau_paths = [
            shutil.which("OpenUtau"),
            str(Path(r"C:\Program Files\OpenUtau\OpenUtau.exe")),
            str(Path.home() / "AppData" / "Local" / "Programs" / "OpenUtau" / "OpenUtau.exe"),
        ]
        found_ou = next((p for p in openutau_paths if p and Path(p).exists()), None)
        sinsy_bin = shutil.which("sinsy")
        return {
            "openutau_installed": bool(found_ou),
            "openutau_path": found_ou or "",
            "openutau_cli_render": False,
            "sinsy_cli_installed": bool(sinsy_bin),
            "sinsy_path": sinsy_bin or "",
            "sinsy_web_api_permitted": False,
            "languages_verified_free": {
                "en": "Supported via OpenUtau + DiffSinger English voicebanks (manual GUI render) or Sinsy BSD",
                "hi": "No turnkey verified free Hindi SVS voicebank; requires custom community DiffSinger bank or authorized singer",
                "kn": "No turnkey verified free Kannada SVS voicebank; requires custom community DiffSinger bank or authorized singer",
            },
        }
