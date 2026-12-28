from __future__ import annotations

import logging
import math
import os
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


class AudioEngine:
    """Zero-budget local audio production: Windows SAPI5 TTS, lip-sync envelope extraction,
    FFmpeg procedural music beds & SFX, and loudness-normalized mixing/ducking.
    """

    def __init__(self) -> None:
        self.cfg = get_settings()

    def synthesize_tts_sapi5(
        self,
        text: str,
        output_wav: Path,
        rate: int = 0,
        voice_hint: str = "",
        timeout: int = 60,
    ) -> dict[str, Any]:
        """Synthesize offline narration using built-in Windows SAPI5 (System.Speech)."""
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            return {"ok": False, "provider": "windows_sapi5", "error": "Windows SAPI5 only available on Windows."}
        clean_text = " ".join((text or "").split())[:2500]
        if not clean_text:
            return {"ok": False, "provider": "windows_sapi5", "error": "Empty narration text."}

        # Write text to temp file so arbitrary text never breaks PowerShell quoting
        txt_file = output_wav.with_suffix(".tts.txt")
        txt_file.write_text(clean_text, encoding="utf-8")
        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$voices = $synth.GetInstalledVoices() | Where-Object { $_.Enabled }; "
            f"$hint = '{voice_hint.replace(chr(39), '')}'; "
            "if ($hint -ne '' -and $voices) { "
            "  $match = $voices | Where-Object { $_.VoiceInfo.Name -like \"*$hint*\" -or $_.VoiceInfo.Culture.Name -like \"*$hint*\" } | Select-Object -First 1; "
            "  if ($match) { $synth.SelectVoice($match.VoiceInfo.Name) } "
            "} elseif ($voices) { "
            "  $synth.SelectVoice(($voices | Select-Object -First 1).VoiceInfo.Name) "
            "}; "
            f"try {{ $synth.Rate = {max(-5, min(5, int(rate)))}; }} catch {{}}; "
            f"$text = [System.IO.File]::ReadAllText('{str(txt_file).replace(chr(39), chr(39)*2)}', [System.Text.Encoding]::UTF8); "
            f"$synth.SetOutputToWaveFile('{str(output_wav).replace(chr(39), chr(39)*2)}'); "
            "$synth.Speak($text); "
            "$synth.Dispose()"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if proc.returncode != 0 or not output_wav.exists() or output_wav.stat().st_size < 100:
                return {"ok": False, "provider": "windows_sapi5", "error": (proc.stderr or proc.stdout or "SAPI5 failed")[:400]}
            duration = self.get_wav_duration(output_wav)
            return {
                "ok": True,
                "provider": "windows_sapi5",
                "license": "windows_system_tts",
                "commercial_safe": True,
                "path": str(output_wav),
                "duration_sec": round(duration, 3),
            }
        except Exception as exc:
            return {"ok": False, "provider": "windows_sapi5", "error": str(exc)[:400]}
        finally:
            if txt_file.exists():
                try:
                    txt_file.unlink()
                except OSError:
                    pass

    def list_sapi5_voices(self) -> list[dict[str, str]]:
        if os.name != "nt":
            return []
        ps = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.GetInstalledVoices() | ForEach-Object { "
            "Write-Output ($_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name + '|' + $_.VoiceInfo.Gender) }; "
            "$s.Dispose()"
        )
        try:
            proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=10)
            voices = []
            for line in proc.stdout.splitlines():
                parts = line.strip().split("|")
                if len(parts) == 3:
                    voices.append({"name": parts[0], "culture": parts[1], "gender": parts[2]})
            return voices
        except Exception:
            return []

    def get_wav_duration(self, wav_path: Path) -> float:
        try:
            with wave.open(str(wav_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                return frames / float(rate) if rate else 0.0
        except Exception:
            return 0.0

    def extract_lipsync_envelope(self, wav_path: Path, fps: int = 24) -> list[float]:
        """Compute normalized per-frame RMS audio energy [0.0..1.0] to drive real lip-sync."""
        if not wav_path.exists():
            return []
        try:
            with wave.open(str(wav_path), "rb") as wf:
                channels = wf.getnchannels()
                sample_width = wf.getsampwidth()
                rate = wf.getframerate()
                n_frames = wf.getnframes()
                raw = wf.readframes(n_frames)
        except Exception as exc:
            logger.warning("Lip-sync envelope read failed: %s", exc)
            return []

        if sample_width != 2 or not raw:
            return []
        total_samples = len(raw) // 2
        samples = struct.unpack(f"<{total_samples}h", raw)
        if channels > 1:
            samples = samples[::channels]
        samples_per_video_frame = max(1, int(rate / max(1, fps)))
        envelope: list[float] = []
        peak = 1.0
        for i in range(0, len(samples), samples_per_video_frame):
            chunk = samples[i : i + samples_per_video_frame]
            if not chunk:
                break
            rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
            envelope.append(rms)
            if rms > peak:
                peak = rms
        # Normalize with soft floor gate so breathing/noise keeps mouth closed
        norm = []
        for val in envelope:
            v = val / peak if peak > 0 else 0.0
            norm.append(0.0 if v < 0.08 else round(min(1.0, (v - 0.08) / 0.85), 3))
        return norm

    def generate_procedural_music(
        self,
        output_wav: Path,
        duration_sec: float,
        mood: str = "uplifting",
        sample_rate: int = 44100,
    ) -> dict[str, Any]:
        """Generate 100% original royalty-free ambient music bed using pure Python wave synthesis."""
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        dur = max(2.0, min(300.0, float(duration_sec)))
        n_samples = int(dur * sample_rate)

        # Mood chord progressions (Hz)
        moods = {
            "kids": [(261.63, 329.63, 392.00), (349.23, 440.00, 523.25), (392.00, 493.88, 587.33), (261.63, 329.63, 523.25)],
            "horror": [(65.41, 98.00, 103.83), (61.74, 92.50, 98.00), (55.00, 82.41, 87.31), (58.27, 87.31, 92.50)],
            "mystery": [(146.83, 174.61, 220.00), (130.81, 164.81, 196.00), (116.54, 146.83, 174.61), (110.00, 138.59, 164.81)],
            "tech": [(130.81, 196.00, 246.94), (110.00, 164.81, 220.00), (146.83, 220.00, 261.63), (98.00, 146.83, 196.00)],
            "uplifting": [(220.00, 277.18, 329.63), (174.61, 220.00, 261.63), (130.81, 164.81, 196.00), (196.00, 246.94, 293.66)],
        }
        chords = moods.get(mood, moods["uplifting"])
        chord_len = max(1.5, dur / max(4, math.ceil(dur / 3.0)))

        # Write in chunks to keep RAM tiny
        import random
        rng = random.Random(1337)
        lp_n = 0.0
        buf = bytearray()
        two_pi = 2.0 * math.pi
        is_kids = mood == "kids"
        is_horror = mood in ("horror", "thriller")
        is_dark = mood in ("horror", "thriller", "mystery")
        if mood == "thriller":
            chords = moods["horror"]
        amp_scale = 21500 if is_horror else 11000
        with wave.open(str(output_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            for i in range(n_samples):
                t = i / sample_rate
                u = t / dur
                chord_idx = int(t / chord_len) % len(chords)
                chord = chords[chord_idx]
                local_t = t % chord_len
                # Soft chord envelope
                env = min(1.0, local_t / 0.25) * min(1.0, (chord_len - local_t) / 0.35 + 0.2)
                # Master fade in/out
                master = min(1.0, t / 0.45) * min(1.0, (dur - t) / 0.7)
                val = 0.0
                for f in chord:
                    val += math.sin(two_pi * f * t) * (0.16 if is_horror else 0.22)
                if is_kids:
                    # Light bouncy melody arpeggio
                    arp_f = chord[int(t * 4) % len(chord)] * 2.0
                    arp_env = math.exp(-((t * 4) % 1.0) * 4.5)
                    val += math.sin(two_pi * arp_f * t) * 0.16 * arp_env
                elif is_horror:
                    # Theatrical horror-thriller score: beating sub-bass braam, bowed tritone screech, accelerating dread pulse & cold wind
                    sub_beat = math.sin(two_pi * 32.7 * t) * 0.34 + math.sin(two_pi * 33.45 * t) * 0.30
                    # Dissonant bowed metal/violin texture (slow pitch bend creates creeping dread)
                    drift = 1.0 + 0.018 * math.sin(two_pi * 0.27 * t)
                    tritone_1 = chord[0] * 4.0 * drift
                    tritone_2 = tritone_1 * 1.4142  # eerie devil's interval (tritone)
                    minor2 = tritone_1 * 1.0595     # unsettling minor second rub
                    bow_env = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(two_pi * 0.19 * t)) ** 2
                    screech = (
                        math.sin(two_pi * tritone_1 * t) * 0.12
                        + math.sin(two_pi * tritone_2 * t) * 0.11
                        + math.sin(two_pi * minor2 * t) * 0.09
                        + math.sin(two_pi * (tritone_1 * 2.0) * t) * 0.05
                    ) * bow_env * (0.55 + 0.45 * u)
                    # Accelerating horror dread pulse (war-drum heartbeat rising toward climax)
                    pulse_hz = 0.75 + 0.65 * u
                    p_phase = (t * pulse_hz) % 1.0
                    dread_hit = math.exp(-p_phase * 11.0) * math.sin(two_pi * (62.0 - 24.0 * p_phase) * t) * (0.36 + 0.22 * u)
                    # Sudden distant waterphone / metallic scrape stinger swells every ~4.5s
                    st_t = t % 4.5
                    stinger = 0.0
                    if st_t < 1.1:
                        stinger = (
                            math.sin(two_pi * 880.0 * drift * t) * 0.07
                            + math.sin(two_pi * 932.33 * t) * 0.07
                        ) * math.exp(-st_t * 2.6) * (0.6 + 0.4 * u)
                    # Cold hollow breath/wind bed
                    noise = rng.uniform(-1.0, 1.0)
                    lp_n = 0.94 * lp_n + 0.06 * noise
                    wind = lp_n * 0.28 * (0.5 + 0.5 * math.sin(two_pi * 0.31 * t))
                    val = val * env * 0.75 + sub_beat + screech + dread_hit + stinger + wind
                    env = 1.0  # already shaped above
                elif is_dark:
                    # Mystery slow eerie pulse modulation
                    val *= 0.65 + 0.35 * math.sin(two_pi * 0.35 * t)
                    val += math.sin(two_pi * (chord[0] * 0.5) * t) * 0.18
                else:
                    # Subtle rhythmic shimmer pulse
                    pulse = 0.8 + 0.2 * math.sin(two_pi * 1.5 * t)
                    val *= pulse
                # Soft saturate horror peaks to avoid digital clipping while keeping punch
                raw_v = val * env * master
                if is_horror:
                    raw_v = math.tanh(raw_v * 1.35)
                sample = max(-32767, min(32767, int(raw_v * amp_scale)))
                buf.extend(struct.pack("<h", sample))
                if len(buf) >= 16384:
                    wf.writeframes(buf)
                    buf.clear()
            if buf:
                wf.writeframes(buf)
        return {
            "ok": True,
            "provider": "caif_procedural_audio",
            "license": "original_local_generated",
            "commercial_safe": True,
            "mood": mood,
            "path": str(output_wav),
            "duration_sec": round(dur, 3),
        }

    def generate_procedural_sfx(self, output_wav: Path, kind: str = "whoosh", sample_rate: int = 44100, duration_override: float | None = None) -> dict[str, Any]:
        """Generate crisp transition & cinematic horror SFX locally without external copyrighted files."""
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        import random
        rng = random.Random(42)
        default_durs = {
            "whoosh": 0.45, "chime": 0.65, "pop": 0.18, "riser": 1.1,
            "train_rumble": 10.0, "train_whistle": 4.2, "footsteps": 4.2, "door_slam": 1.6,
            "horror_impact": 2.4, "whisper_wind": 8.0, "heartbeat": 4.5,
        }
        dur = float(duration_override or default_durs.get(kind, 0.4))
        n = int(dur * sample_rate)
        data = bytearray()
        two_pi = 2.0 * math.pi
        lp = 0.0
        for i in range(n):
            t = i / sample_rate
            u = t / dur
            if kind == "chime":
                v = (math.sin(two_pi * 880 * t) + 0.6 * math.sin(two_pi * 1318.5 * t)) * math.exp(-u * 5.0) * 0.5
            elif kind == "pop":
                f = 220 + 480 * u
                v = math.sin(two_pi * f * t) * math.exp(-u * 14.0) * 0.7
            elif kind == "riser":
                f = 120 + 680 * (u ** 1.8)
                v = math.sin(two_pi * f * t) * (u ** 1.2) * 0.35
            elif kind == "train_rumble":
                # Low bogie rumble + rhythmic clack-clack rail joint bursts + distant steel screech
                noise = rng.uniform(-1, 1)
                lp = 0.96 * lp + 0.04 * noise
                beat = t % 1.35
                clack = (math.exp(-((beat - 0.10) ** 2) / 0.0009) + math.exp(-((beat - 0.24) ** 2) / 0.0012))
                env = min(1.0, t / 1.2) * min(1.0, (dur - t) / 1.2)
                screech = math.sin(two_pi * (780 + 18 * math.sin(two_pi * 3.1 * t)) * t) * (0.04 if u > 0.35 and u < 0.72 else 0.0)
                v = (lp * 1.65 + math.sin(two_pi * 46 * t) * 0.30 + noise * clack * 0.45 + screech) * env
            elif kind == "train_whistle":
                # Haunting distant Indian railway horn/whistle (detuned minor-third dual chime + slight doppler sag + dark wind tail)
                sag = 1.0 - 0.045 * (u ** 1.4)
                f1 = 293.66 * sag   # D4
                f2 = 349.23 * sag   # F4 (unsettling minor third)
                f3 = 440.00 * sag   # A4 overtone
                w_env = min(1.0, t / 0.35) * (math.exp(-max(0.0, u - 0.52) * 3.8) if u > 0.52 else 1.0)
                horn = (
                    math.sin(two_pi * f1 * t) * 0.42
                    + math.sin(two_pi * f2 * t) * 0.34
                    + math.sin(two_pi * f3 * t) * 0.14
                    + math.sin(two_pi * f1 * 2.0 * t) * 0.08
                )
                noise = rng.uniform(-1, 1)
                lp = 0.90 * lp + 0.10 * noise
                breath = lp * 0.18
                v = (horn + breath) * w_env * 0.85
            elif kind == "footsteps":
                # Echoing concrete platform footsteps every 0.72s
                st = t % 0.72
                hit = math.exp(-st * 24.0)
                echo = math.exp(-max(0.0, st - 0.18) * 18.0) * (0.35 if st >= 0.18 else 0.0)
                noise = rng.uniform(-1, 1)
                lp = 0.80 * lp + 0.20 * noise
                v = (lp * 0.8 + math.sin(two_pi * 92 * t) * 0.35) * (hit + echo) * 0.85
            elif kind == "door_slam":
                # Heavy iron compartment slam + damped metallic ring
                thump = math.sin(two_pi * (95 * math.exp(-t * 9.0) + 34) * t) * math.exp(-t * 5.2)
                ring = (math.sin(two_pi * 310 * t) * 0.25 + math.sin(two_pi * 485 * t) * 0.15) * math.exp(-t * 3.4)
                slam_n = rng.uniform(-1, 1) * math.exp(-t * 14.0) * 0.65
                v = (thump * 0.95 + ring + slam_n)
            elif kind == "horror_impact":
                # Sudden sub-drop boom + bowed dissonant metal stinger
                sub = math.sin(two_pi * (78 * math.exp(-t * 3.2) + 28) * t) * math.exp(-t * 2.1)
                stinger = (math.sin(two_pi * 523.25 * t) + math.sin(two_pi * 554.37 * t) + math.sin(two_pi * 1046.5 * t) * 0.5) * 0.18 * math.exp(-t * 1.4)
                burst = rng.uniform(-1, 1) * math.exp(-t * 8.0) * 0.40
                v = (sub * 0.85 + stinger + burst)
            elif kind == "whisper_wind":
                # Hollow cold station wind + airy whisper swells
                noise = rng.uniform(-1, 1)
                lp = 0.92 * lp + 0.08 * noise
                hp = noise - lp
                swell = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(two_pi * 0.42 * t))
                env = min(1.0, t / 0.8) * min(1.0, (dur - t) / 0.8)
                v = (lp * 0.65 + hp * 0.16) * swell * env
            elif kind == "heartbeat":
                hb = t % 0.88
                lub = math.exp(-((hb - 0.12) ** 2) / 0.0018) * math.sin(two_pi * 52 * t)
                dub = math.exp(-((hb - 0.32) ** 2) / 0.0014) * math.sin(two_pi * 44 * t) * 0.72
                v = (lub + dub) * 1.15
            else:  # whoosh
                env = math.sin(math.pi * u) ** 1.6
                v = (rng.uniform(-1, 1) * 0.45 + math.sin(two_pi * (160 + 260 * u) * t) * 0.2) * env
            s = max(-32767, min(32767, int(v * 24000)))
            data.extend(struct.pack("<h", s))
        with wave.open(str(output_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(data)
        return {"ok": True, "provider": "caif_procedural_audio", "kind": kind, "path": str(output_wav), "duration_sec": dur}

    def list_piper_hindi_voices(self) -> list[dict[str, str]]:
        """Detect locally downloaded MIT-licensed Piper Hindi ONNX voice models (absolute path, CWD-safe)."""
        models_dir = self.cfg.storage_dir / "models" / "piper"
        if not models_dir.exists():
            return []
        found = []
        for onnx in sorted(models_dir.glob("hi_IN-*.onnx")):
            cfg = onnx.with_suffix(".onnx.json")
            if cfg.is_file() and onnx.stat().st_size > 1_000_000:
                found.append({"name": onnx.stem, "path": str(onnx.resolve()), "config": str(cfg.resolve()), "culture": "hi-IN"})
        return found

    def verify_piper_hindi_ready(self, force_refresh: bool = False) -> dict[str, Any]:
        """Verify Piper Hindi readiness via REAL synthesis test of installed models (never file-existence alone)."""
        import importlib.util
        import json
        import tempfile
        from datetime import datetime, timezone

        cache_file = self.cfg.storage_dir / "cache" / "piper_hindi_readiness.json"
        if not force_refresh and cache_file.is_file():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                voices_now = {v["name"] for v in self.list_piper_hindi_voices()}
                cached_models = set(cached.get("verified_models", []))
                if cached.get("ok") and cached_models and cached_models.issubset(voices_now):
                    return cached
            except Exception:
                pass

        if importlib.util.find_spec("piper") is None:
            res = {"ok": False, "status": "Hindi Voice: Unavailable — piper-tts Python package is not installed", "reason": "piper-tts Python package is not installed", "verified_models": [], "role_checks": {}}
            return res
        voices = self.list_piper_hindi_voices()
        if not voices:
            res = {"ok": False, "status": "Hindi Voice: Unavailable — no hi_IN-*.onnx models found in storage/models/piper/", "reason": "no hi_IN-*.onnx models found in storage/models/piper/", "verified_models": [], "role_checks": {}}
            return res

        from app.services.ffmpeg_service import FFmpegService
        ff = FFmpegService()
        role_checks: dict[str, Any] = {}
        verified_models: list[str] = []
        test_pairs = [("man", "नमस्ते, मैं प्लेटफॉर्म नंबर शून्य पर हूँ।"), ("announcer", "यात्रीगण कृपया ध्यान दें।")]
        with tempfile.TemporaryDirectory() as td:
            for role, phrase in test_pairs:
                out_wav = Path(td) / f"check_{role}.wav"
                synth = self.synthesize_tts_piper(phrase, out_wav, voice_role=role)
                if not synth.get("ok") or not out_wav.is_file() or out_wav.stat().st_size < 1000:
                    err = synth.get("error", "empty WAV")
                    return {
                        "ok": False,
                        "status": f"Hindi Voice: Unavailable — {role} synthesis failed: {err}",
                        "reason": f"{role} synthesis failed: {err}",
                        "verified_models": verified_models,
                        "role_checks": role_checks,
                    }
                dur = float(synth.get("duration_sec") or 0.0)
                loud = ff.measure_loudness(out_wav)
                mean_db = loud.get("mean_volume_db")
                audible = mean_db is not None and mean_db > -35.0
                if dur < 0.3 or not audible:
                    return {
                        "ok": False,
                        "status": f"Hindi Voice: Unavailable — {role} output failed audibility check (dur={dur:.2f}s, mean={mean_db} dB)",
                        "reason": f"{role} output failed audibility check",
                        "verified_models": verified_models,
                        "role_checks": role_checks,
                    }
                model_name = str(synth.get("model") or "")
                role_checks[role] = {"ok": True, "model": model_name, "duration_sec": dur, "mean_volume_db": mean_db}
                if model_name and model_name not in verified_models:
                    verified_models.append(model_name)

        result = {
            "ok": True,
            "status": "Hindi Voice: Ready — Piper ONNX",
            "reason": "",
            "verified_models": verified_models,
            "role_checks": role_checks,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
        except Exception:
            pass
        return result

    def synthesize_tts_piper(
        self,
        text: str,
        output_wav: Path,
        voice_role: str = "man",
        delivery: str = "neutral",
    ) -> dict[str, Any]:
        """Synthesize genuine offline Hindi dialogue or deep baritone narration via MIT-licensed Piper ONNX.

        Roles:
          - narrator / narrator_baritone: deep resonant male Hindi baritone storytelling voice
          - man: protagonist adult male (distinct from narrator)
          - girl: child female voice
          - announcer: vintage railway station PA female voice
          - whisper / supernatural: eerie low entity whisper
        Deliveries (for narrator): neutral, opening, suspense, ghost, chase, revelation, climax.
        """
        voices = self.list_piper_hindi_voices()
        if not voices:
            return {"ok": False, "error": "No Piper Hindi ONNX voices found in storage/models/piper/."}
        ffmpeg = self.cfg.resolve_ffmpeg()
        male = next((v for v in voices if "rohan" in v["name"] or "pratham" in v["name"]), voices[0])
        female = next((v for v in voices if "priyamvada" in v["name"]), male)
        chosen = female if voice_role in ("girl", "announcer") else male
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        raw_wav = output_wav.with_suffix(".raw.wav")
        try:
            try:
                from piper_tts import PiperVoice
            except ImportError:
                from piper import PiperVoice
            voice = PiperVoice.load(chosen["path"], config_path=chosen["config"])
            with wave.open(str(raw_wav), "wb") as wf:
                voice.synthesize_wav(text, wf)
            if not raw_wav.is_file() or raw_wav.stat().st_size < 1000:
                return {"ok": False, "error": "Piper synthesized empty audio."}

            # Character-specific vocal shaping via FFmpeg (all offline, INR 0)
            sr = 22050
            with wave.open(str(raw_wav), "rb") as wf:
                sr = wf.getframerate()

            # Scene-aware deep masculine Hindi baritone profiles (subtle pitch drop 0.87-0.90 = ~2 semitones,
            # keeping clear Hindi pronunciation with chest warmth EQ, mud cut, presence clarity & loudnorm)
            narr_profiles = {
                "opening":    (0.88, 0.96, 3.8, 2.6, "0.86:0.52:48:0.11", "-15"),
                "suspense":   (0.89, 0.99, 3.4, 2.4, "0.86:0.50:38:0.08", "-16"),
                "ghost":      (0.87, 0.94, 3.8, 2.2, "0.85:0.58:56:0.14", "-16.5"),
                "chase":      (0.90, 1.09, 3.0, 3.0, "0.88:0.46:32:0.07", "-14.5"),
                "revelation": (0.88, 0.96, 4.0, 2.8, "0.86:0.52:44:0.10", "-14.8"),
                "climax":     (0.87, 0.92, 3.6, 2.5, "0.84:0.60:62:0.15", "-15.5"),
                "neutral":    (0.88, 0.98, 3.8, 2.6, "0.86:0.52:42:0.10", "-15"),
            }
            pitch_f, tempo_f, low_g, pres_g, echo_cfg, target_i = narr_profiles.get(delivery, narr_profiles["neutral"])
            narr_af = (
                f"asetrate={int(sr * pitch_f)},aresample=44100,atempo={tempo_f:.2f},"
                f"highpass=f=58,equalizer=f=112:t=q:w=1.1:g={low_g:.1f},"
                "equalizer=f=275:t=q:w=1.7:g=-2.4,"
                f"equalizer=f=2800:t=q:w=1.3:g={pres_g:.1f},"
                "lowpass=f=9200,"
                "acompressor=threshold=-21dB:ratio=3.0:attack=12:release=150:makeup=2.2,"
                f"aecho={echo_cfg},"
                f"loudnorm=I={target_i}:TP=-1.5:LRA=7"
            )
            af_map = {
                "man": "highpass=f=80,equalizer=f=2600:t=q:w=1.3:g=2.0,aresample=44100,loudnorm=I=-15.5:TP=-1.5:LRA=8",
                "narrator": narr_af,
                "narrator_baritone": narr_af,
                "girl": f"asetrate={int(sr * 1.15)},aresample=44100,atempo=0.93,highpass=f=150,loudnorm=I=-15.5:TP=-1.5:LRA=8",
                "announcer": "highpass=f=420,lowpass=f=3200,aecho=0.8:0.7:130|260:0.35|0.18,aresample=44100,loudnorm=I=-15.0:TP=-1.5:LRA=7",
                "whisper": f"asetrate={int(sr * 0.85)},aresample=44100,atempo=0.93,highpass=f=100,aecho=0.8:0.86:95|195:0.42|0.24,loudnorm=I=-16.0:TP=-1.5:LRA=8",
                "supernatural": f"asetrate={int(sr * 0.82)},aresample=44100,atempo=0.92,highpass=f=70,aecho=0.8:0.88:115|235:0.46|0.29,loudnorm=I=-15.5:TP=-1.5:LRA=8",
            }
            af = af_map.get(voice_role, af_map["man"])
            if ffmpeg:
                proc = subprocess.run(
                    [ffmpeg, "-y", "-loglevel", "warning", "-i", str(raw_wav), "-af", af, "-ar", "44100", "-ac", "1", str(output_wav)],
                    capture_output=True, text=True, timeout=60,
                )
                if proc.returncode != 0 or not output_wav.is_file():
                    raw_wav.replace(output_wav)
                elif raw_wav.exists():
                    raw_wav.unlink(missing_ok=True)
            else:
                raw_wav.replace(output_wav)
            return {
                "ok": True,
                "provider": "piper_tts_hindi",
                "model": chosen["name"],
                "voice_role": voice_role,
                "delivery": delivery,
                "path": str(output_wav),
                "duration_sec": round(self.get_wav_duration(output_wav), 3),
            }
        except Exception as exc:
            if raw_wav.exists():
                raw_wav.unlink(missing_ok=True)
            return {"ok": False, "error": str(exc)[:300]}

    def mix_timeline_stems(
        self,
        output_wav: Path,
        stems: list[dict[str, Any]],
        total_duration_sec: float,
    ) -> dict[str, Any]:
        """Mix multiple timestamped dialogue, ambience, SFX, and music stems into one audible mastered WAV."""
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found"}
        valid = [s for s in stems if Path(s["path"]).is_file()]
        if not valid:
            return {"ok": False, "error": "No valid audio stems provided."}
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        inputs: list[str] = []
        parts: list[str] = []
        labels: list[str] = []
        for idx, st in enumerate(valid):
            inputs += ["-i", str(st["path"])]
            delay_ms = max(0, int(round(float(st.get("start_sec", 0.0)) * 1000)))
            vol = float(st.get("volume", 1.0))
            parts.append(f"[{idx}:a]aresample=44100,volume={vol:.2f},adelay={delay_ms}|{delay_ms}[s{idx}]")
            labels.append(f"[s{idx}]")
        fgraph = (
            f"{';'.join(parts)};"
            f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0:dropout_transition=2,"
            f"loudnorm=I=-15:TP=-1.5:LRA=11[out]"
        )
        cmd = [
            ffmpeg, "-y", "-loglevel", "warning", *inputs,
            "-filter_complex", fgraph, "-map", "[out]",
            "-t", f"{total_duration_sec:.2f}",
            "-ar", "44100", "-ac", "2", str(output_wav),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not output_wav.is_file():
            return {"ok": False, "error": (proc.stderr or "Multi-stem mix failed")[-500:]}
        return {"ok": True, "path": str(output_wav), "duration_sec": round(self.get_wav_duration(output_wav), 3), "stems_mixed": len(valid)}

    def mix_audio_tracks(
        self,
        output_wav: Path,
        narration_wav: Path | None,
        music_wav: Path | None,
        sfx_wav: Path | None = None,
        target_duration: float | None = None,
        music_volume: float = 0.20,
    ) -> dict[str, Any]:
        """Mix narration + background music (ducked) + transition SFX via FFmpeg."""
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found"}
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        inputs: list[str] = []
        filter_parts: list[str] = []
        mix_labels: list[str] = []
        idx = 0

        if narration_wav and narration_wav.is_file():
            inputs += ["-i", str(narration_wav)]
            filter_parts.append(f"[{idx}:a]aresample=44100,volume=1.0[narr]")
            mix_labels.append("[narr]")
            idx += 1

        if music_wav and music_wav.is_file():
            inputs += ["-i", str(music_wav)]
            filter_parts.append(f"[{idx}:a]aresample=44100,volume={music_volume:.2f}[mus]")
            mix_labels.append("[mus]")
            idx += 1

        if sfx_wav and sfx_wav.is_file():
            inputs += ["-i", str(sfx_wav)]
            filter_parts.append(f"[{idx}:a]aresample=44100,volume=0.35,adelay=120|120[sfx]")
            mix_labels.append("[sfx]")
            idx += 1

        if not mix_labels:
            return {"ok": False, "error": "No valid audio tracks to mix"}

        if len(mix_labels) == 1:
            fgraph = f"{';'.join(filter_parts)};{mix_labels[0]}loudnorm=I=-16:TP=-1.5:LRA=11[out]"
        else:
            fgraph = (
                f"{';'.join(filter_parts)};"
                f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:dropout_transition=2,"
                "loudnorm=I=-16:TP=-1.5:LRA=11[out]"
            )

        cmd = [ffmpeg, "-y", *inputs, "-filter_complex", fgraph, "-map", "[out]", "-ar", "44100", "-ac", "2"]
        if target_duration:
            cmd += ["-t", f"{target_duration:.2f}"]
        cmd.append(str(output_wav))

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if proc.returncode != 0 or not output_wav.exists():
            return {"ok": False, "error": (proc.stderr or "FFmpeg mix failed")[-500:]}
        return {"ok": True, "path": str(output_wav), "duration_sec": round(self.get_wav_duration(output_wav), 3)}
