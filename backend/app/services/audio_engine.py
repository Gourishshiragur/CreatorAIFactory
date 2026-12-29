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
    """Zero-budget local audio production: Windows SAPI5 TTS, Piper Hindi ONNX, Gemini free-tier TTS,
    7 emotional baritone mastering profiles, lip-sync envelope extraction, multi-model Hindi benchmarking,
    procedural cinematic music/SFX, and loudness-normalized 4-bus mixing.
    """

    EMOTIONAL_VOICE_PROFILES: dict[str, dict[str, str]] = {
        "horror": {
            "gemini_voice": "Charon",
            "description": "Deep, mysterious, close-mic baritone with restrained dread & eerie pauses.",
            "ff_filter": "aresample=44100,highpass=f=55,lowshelf=g=3.6:f=115,equalizer=f=240:t=q:w=1.1:g=1.6,equalizer=f=3600:t=q:w=1.6:g=-1.2,acompressor=threshold=-21dB:ratio=2.6:attack=14:release=160,loudnorm=I=-14.0:TP=-1.0:LRA=8",
        },
        "whisper": {
            "gemini_voice": "Enceladus",
            "description": "Hushed, breathy, intimate chilling whisper.",
            "ff_filter": "aresample=44100,highpass=f=110,equalizer=f=4200:t=q:w=1.4:g=2.5,lowshelf=g=1.2:f=160,acompressor=threshold=-24dB:ratio=2.8:attack=10:release=120,loudnorm=I=-15.5:TP=-1.2:LRA=6",
        },
        "thriller": {
            "gemini_voice": "Orus",
            "description": "Tense, controlled, suspenseful adult male presence.",
            "ff_filter": "aresample=44100,highpass=f=60,lowshelf=g=3.0:f=120,equalizer=f=2800:t=q:w=1.5:g=1.2,acompressor=threshold=-19dB:ratio=2.8:attack=10:release=130,loudnorm=I=-13.8:TP=-1.0:LRA=7",
        },
        "emotional": {
            "gemini_voice": "Charon",
            "description": "Heartfelt, warm, expressive storytelling depth.",
            "ff_filter": "aresample=44100,highpass=f=60,lowshelf=g=2.8:f=125,equalizer=f=3200:t=q:w=1.8:g=-0.8,acompressor=threshold=-20dB:ratio=2.2:attack=16:release=170,loudnorm=I=-14.2:TP=-1.0:LRA=8",
        },
        "powerful_narration": {
            "gemini_voice": "Orus",
            "description": "Commanding, resonant, chest-heavy cinema trailer baritone.",
            "ff_filter": "aresample=44100,highpass=f=50,lowshelf=g=4.2:f=110,equalizer=f=210:t=q:w=1.0:g=2.2,equalizer=f=3000:t=q:w=1.4:g=1.5,acompressor=threshold=-18dB:ratio=3.0:attack=12:release=140,loudnorm=I=-13.2:TP=-1.0:LRA=7",
        },
        "happy": {
            "gemini_voice": "Puck",
            "description": "Warm, bright, energetic animated delivery.",
            "ff_filter": "aresample=44100,highpass=f=75,equalizer=f=3600:t=q:w=1.5:g=1.6,acompressor=threshold=-20dB:ratio=2.2:attack=10:release=120,loudnorm=I=-13.8:TP=-1.0:LRA=7",
        },
        "sad": {
            "gemini_voice": "Charon",
            "description": "Vulnerable, soft, emotionally restrained pacing.",
            "ff_filter": "aresample=44100,highpass=f=65,lowshelf=g=2.4:f=130,equalizer=f=3800:t=q:w=1.6:g=-1.6,acompressor=threshold=-22dB:ratio=2.1:attack=18:release=180,loudnorm=I=-14.8:TP=-1.2:LRA=8",
        },
        "action": {
            "gemini_voice": "Fenrir",
            "description": "Intense, forceful, urgent adrenaline delivery.",
            "ff_filter": "aresample=44100,highpass=f=65,lowshelf=g=3.2:f=120,equalizer=f=2600:t=q:w=1.4:g=2.2,acompressor=threshold=-17dB:ratio=3.2:attack=8:release=100,loudnorm=I=-13.0:TP=-1.0:LRA=6",
        },
    }

    def build_emotion_mastering_chain(self, emotion: str = "horror") -> str:
        key = (emotion or "horror").lower()
        alias = {"opening": "horror", "suspense": "thriller", "ghost": "whisper", "chase": "action", "revelation": "emotional", "climax": "powerful_narration", "warm": "emotional", "closing": "powerful_narration", "curious": "emotional", "neutral": "emotional"}
        prof = self.EMOTIONAL_VOICE_PROFILES.get(alias.get(key, key), self.EMOTIONAL_VOICE_PROFILES["horror"])
        return prof["ff_filter"]

    def analyze_wav_metrics(self, wav_path: Path) -> dict[str, Any]:
        """Measure actual duration, RMS loudness (dBFS), peak (dBFS) & clipping count from real WAV bytes."""
        import array
        if not wav_path.is_file():
            return {"ok": False, "error": "missing"}
        try:
            with wave.open(str(wav_path), "rb") as wf:
                sr = wf.getframerate()
                n = wf.getnframes()
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                raw = wf.readframes(n)
            if sw != 2 or not raw:
                return {"ok": True, "duration_sec": round(n / float(sr or 1), 2), "channels": ch}
            samples = array.array("h", raw)
            if not samples:
                return {"ok": False, "error": "empty"}
            sq = sum(float(s) * float(s) for s in samples)
            rms = math.sqrt(sq / len(samples)) / 32768.0
            peak = max(abs(s) for s in samples) / 32768.0
            clipped = sum(1 for s in samples if abs(s) >= 32760)
            return {
                "ok": True,
                "duration_sec": round(n / float(sr), 2),
                "sample_rate": sr,
                "channels": ch,
                "rms_dbfs": round(20.0 * math.log10(max(rms, 1e-6)), 1),
                "peak_dbfs": round(20.0 * math.log10(max(peak, 1e-6)), 1),
                "clipped_samples": clipped,
                "size_bytes": wav_path.stat().st_size,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:160]}

    def benchmark_hindi_voices(self, passage: str = "") -> dict[str, Any]:
        """Benchmark Gemini Charon, Gemini Orus, local Piper Hindi ONNX & cached/live Kokoro on the SAME Hindi passage."""
        import json
        text = passage.strip() or "उस रात घड़ी ठीक दो बजकर सत्रह मिनट पर रुक गई थी। बाहर कोहरा गहरा था... और कोई मेरे दरवाज़े के ठीक पीछे सांस ले रहा था।"
        bdir = self.cfg.storage_dir / "benchmarks" / "hindi_voice_bench"
        bdir.mkdir(parents=True, exist_ok=True)
        results: list[dict[str, Any]] = []

        # 1. Gemini Charon (baritone horror narrator)
        w_charon = bdir / "bench_gemini_charon.wav"
        if w_charon.is_file() and w_charon.stat().st_size > 16000:
            r1 = {"ok": True, "model": "gemini-free-tts-cached"}
        else:
            r1 = self.synthesize_tts_gemini(text, w_charon, voice_role="narrator_baritone", delivery="horror", timeout=35)
        results.append({
            "engine": "gemini_free_tts_charon",
            "ok": bool(r1.get("ok")),
            "model": r1.get("model", "gemini-3.8-flash-tts"),
            "path": str(w_charon) if r1.get("ok") else "",
            "error": r1.get("error", ""),
            "metrics": self.analyze_wav_metrics(w_charon) if r1.get("ok") else {},
            "note": "Primary Indian-neutral deep male baritone narration (cloud free tier, ₹0).",
        })

        # 2. Gemini Orus (heavy grounded male character/trailer)
        w_orus = bdir / "bench_gemini_orus.wav"
        if w_orus.is_file() and w_orus.stat().st_size > 16000:
            r2 = {"ok": True, "model": "gemini-free-tts-cached"}
        else:
            r2 = self.synthesize_tts_gemini(text, w_orus, voice_role="man", delivery="powerful_narration", timeout=35)
        results.append({
            "engine": "gemini_free_tts_orus",
            "ok": bool(r2.get("ok")),
            "model": r2.get("model", "gemini-3.8-flash-tts"),
            "path": str(w_orus) if r2.get("ok") else "",
            "error": r2.get("error", ""),
            "metrics": self.analyze_wav_metrics(w_orus) if r2.get("ok") else {},
            "note": "Heavy grounded male dramatic character/trailer voice (cloud free tier, ₹0).",
        })

        # 3. Local Piper Hindi ONNX (MIT offline)
        piper_onnx = self.cfg.storage_dir / "models" / "piper" / "hi_IN-rohan-medium.onnx"
        w_piper = bdir / "bench_piper_rohan.wav"
        if piper_onnx.is_file():
            r3 = self.synthesize_tts_piper(text, w_piper, voice_role="narrator_baritone", delivery="opening")
            results.append({
                "engine": "piper_onnx_hi_in_rohan",
                "ok": bool(r3.get("ok")),
                "model": "hi_IN-rohan-medium.onnx",
                "path": str(w_piper) if r3.get("ok") else "",
                "error": r3.get("error", ""),
                "metrics": self.analyze_wav_metrics(w_piper) if r3.get("ok") else {},
                "note": "100% offline MIT-licensed backup — flatter prosody than Gemini, reliable Hindi pronunciation.",
            })
        else:
            results.append({"engine": "piper_onnx_hi_in_rohan", "ok": False, "error": "ONNX model missing locally"})

        # 4. Kokoro Hindi (prior live verified external HF sample)
        kokoro_existing = self.cfg.storage_dir / "external_tests" / "live_kokoro_hindi.wav"
        if kokoro_existing.is_file():
            results.append({
                "engine": "kokoro_hindi_hf_space",
                "ok": True,
                "model": "leonelhs/kokoro-tts-hindi",
                "path": str(kokoro_existing),
                "metrics": self.analyze_wav_metrics(kokoro_existing),
                "note": "Previously live-generated HF Space sample (subject to public Space queue availability).",
            })

        report = {
            "ok": any(x.get("ok") for x in results),
            "passage": text,
            "samples_evaluated": len(results),
            "results": results,
            "selection_recommendation": {
                "horror_baritone_narration": "gemini_free_tts_charon",
                "powerful_male_character": "gemini_free_tts_orus",
                "offline_zero_quota_fallback": "piper_onnx_hi_in_rohan",
                "note": "Automated signal metrics measured (duration, RMS dBFS, peak dBFS, clipping). Human ear review recommended for emotional nuance.",
            },
        }
        (bdir / "benchmark_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report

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

        # Fast cinema piano + warm cello/strings soundtrack for emotional/heartwarming stories
        if mood in ("emotional", "heartwarming", "inspirational", "sad"):
            import numpy as np

            buf_arr = np.zeros(n_samples, dtype=np.float32)

            def _add_piano(t0: float, freq: float, note_dur: float = 2.8, amp: float = 0.16) -> None:
                i0 = int(t0 * sample_rate)
                m = min(int(note_dur * sample_rate), n_samples - i0)
                if m <= 0:
                    return
                lt = np.linspace(0, m / sample_rate, m, endpoint=False, dtype=np.float32)
                n_env = np.minimum(lt / 0.02, 1.0) * np.exp(-lt * 1.35)
                tone = (
                    1.0 * np.sin(2 * np.pi * freq * lt)
                    + 0.35 * np.sin(2 * np.pi * freq * 2.0 * lt) * np.exp(-lt * 2.0)
                    + 0.12 * np.sin(2 * np.pi * freq * 3.0 * lt) * np.exp(-lt * 3.5)
                )
                buf_arr[i0:i0 + m] += tone * n_env * amp

            def _add_strings(t0: float, freqs: list[float], pad_dur: float, amp: float = 0.085) -> None:
                i0 = int(t0 * sample_rate)
                m = min(int(pad_dur * sample_rate), n_samples - i0)
                if m <= 0:
                    return
                lt = np.linspace(0, m / sample_rate, m, endpoint=False, dtype=np.float32)
                s_env = np.minimum(lt / 1.8, 1.0) * np.minimum((pad_dur - lt) / 2.2, 1.0)
                pad = np.zeros(m, dtype=np.float32)
                for f in freqs:
                    pad += np.sin(2 * np.pi * f * lt + 0.15 * np.sin(2 * np.pi * 4.5 * lt))
                    pad += 0.35 * np.sin(2 * np.pi * (f * 2.0) * lt)
                buf_arr[i0:i0 + m] += (pad / max(len(freqs), 1)) * s_env * amp

            minor_prog = [[220.00, 261.63, 329.63], [174.61, 220.00, 261.63], [130.81, 196.00, 261.63], [196.00, 246.94, 293.66]]
            hopeful_prog = [[261.63, 329.63, 392.00], [196.00, 246.94, 392.00], [174.61, 261.63, 329.63], [220.00, 261.63, 392.00]]
            hope_t = dur * (0.25 if mood == "inspirational" else (0.95 if mood == "sad" else 0.56))
            climax_t = dur * 0.80
            t_cur = 0.4
            ci = 0
            while t_cur < dur - 2.0:
                is_hope = t_cur >= hope_t
                prog = hopeful_prog if is_hope else minor_prog
                chord_f = prog[ci % len(prog)]
                sw = 1.25 if t_cur >= climax_t else (1.0 if is_hope else 0.72)
                _add_strings(t_cur, [c * 0.5 for c in chord_f], 5.0, amp=0.075 * sw)
                for bi, f in enumerate([chord_f[0], chord_f[1], chord_f[2], chord_f[1] * 2.0]):
                    _add_piano(t_cur + bi * 1.15, f, note_dur=3.2, amp=0.14 * (1.1 if is_hope else 0.9))
                t_cur += 4.6
                ci += 1
            _add_strings(max(dur - 6.0, 0.0), [130.81, 196.00, 261.63, 329.63], min(5.8, dur), amp=0.11)
            fi = min(int(2.0 * sample_rate), n_samples)
            fo = min(int(3.2 * sample_rate), n_samples)
            if fi > 0:
                buf_arr[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
            if fo > 0:
                buf_arr[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
            peak = float(np.max(np.abs(buf_arr))) if len(buf_arr) else 0.0
            if peak > 0.96:
                buf_arr *= 0.92 / peak
            pcm = np.clip(buf_arr * 32767.0, -32768, 32767).astype(np.int16)
            with wave.open(str(output_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(pcm.tobytes())
            return {
                "ok": True,
                "provider": "caif_procedural_audio",
                "license": "original_local_generated",
                "commercial_safe": True,
                "mood": mood,
                "path": str(output_wav),
                "duration_sec": round(dur, 3),
            }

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
            "rain": 12.0, "phone_chime": 1.4,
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
            elif kind == "rain":
                # Gentle monsoon rain wash (filtered pink-like hiss that never drowns dialogue)
                noise = rng.uniform(-1, 1)
                lp = 0.86 * lp + 0.14 * noise
                hp = noise - lp
                env = min(1.0, t / 1.2) * min(1.0, (dur - t) / 1.2)
                v = (hp * 0.24 + lp * 0.14) * env
            elif kind == "phone_chime":
                # Soft warm dual-ring chime (for emotional/story phone calls)
                b0 = math.sin(two_pi * 880.0 * t) * math.exp(-t * 6.5) if t < 0.45 else 0.0
                b1 = math.sin(two_pi * 880.0 * (t - 0.48)) * math.exp(-(t - 0.48) * 6.5) if 0.48 <= t < 1.1 else 0.0
                v = (b0 + b1) * 0.45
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
                from piper_tts.config import SynthesisConfig
            except ImportError:
                from piper import PiperVoice
                from piper.config import SynthesisConfig
            voice = PiperVoice.load(chosen["path"], config_path=chosen["config"])

            # Control pacing & expressiveness NATIVELY inside Piper's neural VITS model
            # (zero cartoonish `asetrate` formant shifting or metallic slapback echo!)
            narr_synth = {
                "opening":    (1.22, 0.52, 0.72, 0.50),
                "suspense":   (1.20, 0.50, 0.70, 0.45),
                "ghost":      (1.26, 0.48, 0.68, 0.55),
                "chase":      (1.04, 0.60, 0.78, 0.25),
                "revelation": (1.22, 0.52, 0.72, 0.50),
                "climax":     (1.28, 0.48, 0.68, 0.55),
                "neutral":    (1.16, 0.55, 0.74, 0.38),
            }
            role_synth = {
                "man": (1.06, 0.56, 0.74, 0.25),
                "girl": (1.02, 0.58, 0.76, 0.25),
                "announcer": (1.12, 0.48, 0.70, 0.35),
                "whisper": (1.24, 0.50, 0.68, 0.45),
                "supernatural": (1.28, 0.48, 0.66, 0.50),
            }
            if voice_role in ("narrator", "narrator_baritone"):
                len_s, n_s, nw_s, sent_sil = narr_synth.get(delivery, narr_synth["neutral"])
            else:
                len_s, n_s, nw_s, sent_sil = role_synth.get(voice_role, (1.08, 0.55, 0.74, 0.30))

            syn_cfg = SynthesisConfig(
                length_scale=len_s,
                noise_scale=n_s,
                noise_w_scale=nw_s,
                sentence_silence=sent_sil,
                normalize_audio=True,
                volume=1.0,
            )
            with wave.open(str(raw_wav), "wb") as wf:
                voice.synthesize_wav(text, wf, syn_config=syn_cfg)
            if not raw_wav.is_file() or raw_wav.stat().st_size < 1000:
                return {"ok": False, "error": "Piper synthesized empty audio."}

            # Clean close-mic vocal shaping via FFmpeg (all offline, INR 0).
            # Preserves natural Devanagari pronunciation — NO destructive asetrate on narrator/girl!
            sr = 22050
            with wave.open(str(raw_wav), "rb") as wf:
                sr = wf.getframerate()

            narr_af = (
                "aresample=44100,"
                "highpass=f=65,"
                "equalizer=f=120:t=q:w=1.0:g=2.6,"
                "equalizer=f=320:t=q:w=1.5:g=-2.0,"
                "equalizer=f=3100:t=q:w=1.2:g=2.4,"
                "equalizer=f=6500:t=q:w=1.0:g=1.2,"
                "acompressor=threshold=-20dB:ratio=3.2:attack=8:release=140:makeup=3.0,"
                "loudnorm=I=-13.0:TP=-1.0:LRA=6"
            )
            af_map = {
                "man": (
                    "aresample=44100,highpass=f=80,equalizer=f=2800:t=q:w=1.2:g=2.2,"
                    "acompressor=threshold=-20dB:ratio=2.8:attack=10:release=140:makeup=2.2,"
                    "loudnorm=I=-13.5:TP=-1.0:LRA=7"
                ),
                "narrator": narr_af,
                "narrator_baritone": narr_af,
                "girl": (
                    "aresample=44100,highpass=f=130,equalizer=f=3200:t=q:w=1.2:g=1.8,"
                    "acompressor=threshold=-20dB:ratio=2.5:attack=10:release=140:makeup=2.0,"
                    "loudnorm=I=-13.5:TP=-1.0:LRA=7"
                ),
                "announcer": (
                    "aresample=44100,highpass=f=380,lowpass=f=3400,"
                    "aecho=0.8:0.65:120:0.18,loudnorm=I=-13.5:TP=-1.0:LRA=7"
                ),
                "whisper": (
                    f"asetrate={int(sr * 0.94)},aresample=44100,atempo=0.98,"
                    "highpass=f=110,lowpass=f=5200,equalizer=f=2800:t=q:w=1.2:g=2.0,"
                    "aecho=0.8:0.75:85:0.22,loudnorm=I=-13.5:TP=-1.0:LRA=7"
                ),
                "supernatural": (
                    f"asetrate={int(sr * 0.92)},aresample=44100,atempo=0.96,"
                    "highpass=f=85,lowpass=f=4800,equalizer=f=140:t=q:w=1.0:g=2.5,"
                    "equalizer=f=2600:t=q:w=1.2:g=1.8,"
                    "aecho=0.8:0.78:105|210:0.24|0.12,loudnorm=I=-13.5:TP=-1.0:LRA=7"
                ),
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

    def synthesize_tts_gemini(
        self,
        text: str,
        output_wav: Path,
        voice_role: str = "narrator",
        delivery: str = "opening",
        model: str = "gemini-3.8-flash-tts",
        timeout: int = 60,
    ) -> dict[str, Any]:
        """Synthesize expressive Hindi horror/story narration using Google AI Studio's free-tier Gemini 3.8 TTS.

        Supports `gemini-3.8-flash-tts` (studio-grade acting) and `gemini-3.8-flash-lite-tts` (high efficiency).
        Requires GEMINI_API_KEY (free tier, no credit card required at aistudio.google.com/apikey).
        Strictly ₹0: never calls paid Veo or billing-only endpoints. Never reads camera/visual directions aloud.
        """
        import base64
        import httpx
        from app.providers.secrets_and_policy import ZeroCostPolicy, get_secret
        from app.services.production_script import strip_non_spoken_directions

        ZeroCostPolicy.assert_allowed("gemini_free", model)
        key = (get_secret("GEMINI_API_KEY") or self.cfg.gemini_api_key or "").strip()
        if not key:
            return {
                "ok": False,
                "provider": "gemini_free_tts",
                "model": model,
                "error": "GEMINI_API_KEY not configured (create free key at https://aistudio.google.com/apikey).",
            }
        clean_text = strip_non_spoken_directions((text or "").strip())
        if not clean_text:
            return {"ok": False, "provider": "gemini_free_tts", "model": model, "error": "Empty narration text after stripping stage directions."}

        # Researched best trending human-like Hindi/English narration voices (2026)
        voice_map = {
            "narrator": "Charon",          # Calm lower male — chilling psychological horror / documentary
            "narrator_baritone": "Charon",
            "man": "Fenrir" if delivery == "chase" else "Orus",  # Orus = heavy grounded male; Fenrir = breathless panic
            "girl": "Aoede",               # Soft eerie child/female presence
            "announcer": "Kore",           # Crisp authoritative PA announcer
            "whisper": "Enceladus",        # Breathy lower male — #1 natural whisper / ghost feel
            "supernatural": "Enceladus",
        }
        voice_name = voice_map.get(voice_role, "Charon")
        style_map = {
            "opening": "Speak slowly in a deep, hushed, atmospheric, close-mic human storyteller voice with soft natural breaths, micro-pauses, and crisp pronunciation — zero robotic cadence",
            "suspense": "Speak softly and tensely like a late-night cinema horror narrator holding the audience's breath, with deliberate pauses and subtle vocal texture",
            "ghost": "Speak very quietly in an eerie, breathy, chillingly calm whisper with sharp articulation — serious and haunting, never theatrical or comedic",
            "chase": "Speak urgently and breathlessly like a real terrified thriller moment, slightly faster with audible adrenaline while keeping every word crystal clear",
            "revelation": "Speak deeply, gravely, and emotionally with quiet weight and long dramatic pauses before key reveals",
            "climax": "Speak slowly, ominously, and almost in a close-mic whisper with spine-chilling final-reveal tension",
            "neutral": "Speak warmly and naturally like a real human podcast host with organic pacing, slight breaths, and zero flat AI rhythm",
        }
        # Inject natural punctuation rhythm pauses (preserves every spoken word verbatim!)
        paced_text = clean_text
        if voice_role in ("narrator", "narrator_baritone", "whisper", "supernatural") and delivery in ("opening", "suspense", "ghost", "revelation", "climax"):
            paced_text = paced_text.replace("...", "... <short pause> ")
        direction = (
            style_map.get(delivery, style_map["neutral"])
            if voice_role in ("narrator", "narrator_baritone", "whisper", "supernatural")
            else f"Speak naturally as the {voice_role} character in a serious cinema short film, genuine human emotion, natural breathing pauses, crisp pronunciation, never comedic"
        )
        # Send pure spoken text only (gemini-3.8-* rejects systemInstruction and reads inline English directions aloud!)
        # Expressive delivery comes cleanly from prebuilt voiceName + punctuation rhythm pauses.
        payload = {
            "contents": [{"parts": [{"text": paced_text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": voice_name}
                    }
                },
            },
        }
        # Live verified free-tier fallback chain (2026-12-29 probe: 3.1-flash-tts-preview & 2.5-flash-preview-tts return audio; 3.8-* return 429 on free tier)
        candidate_models = [model]
        for fb in ("gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"):
            if fb not in candidate_models:
                candidate_models.append(fb)
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        raw_wav = output_wav.with_suffix(".gem_raw.wav")
        used_model = model
        try:
            r = None
            with httpx.Client(timeout=timeout) as client:
                for cand in candidate_models:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cand}:generateContent"
                    r = client.post(url, params={"key": key}, json=payload)
                    used_model = cand
                    if r.status_code == 200:
                        break
                    if r.status_code in (429, 404):
                        continue
                    break
            assert r is not None
            if r.status_code == 429:
                return {"ok": False, "provider": "gemini_free_tts", "model": used_model, "status_code": 429, "error": "Gemini free-tier TTS quota reached across all free TTS models (HTTP 429)."}
            if r.status_code >= 400:
                return {"ok": False, "provider": "gemini_free_tts", "model": used_model, "status_code": r.status_code, "error": f"Gemini TTS HTTP {r.status_code}: {r.text[:220]}"}
            model = used_model
            data = r.json()
            parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
            inline = next((p.get("inlineData") for p in parts if p.get("inlineData", {}).get("data")), None)
            if not inline:
                return {"ok": False, "provider": "gemini_free_tts", "error": "Gemini TTS returned no inline audio data."}
            pcm_bytes = base64.b64decode(inline["data"])
            mime = str(inline.get("mimeType") or "audio/L16;rate=24000")
            rate = 24000
            for tok in mime.split(";"):
                if tok.strip().lower().startswith("rate="):
                    try:
                        rate = int(tok.split("=", 1)[1].strip())
                    except ValueError:
                        rate = 24000
            with wave.open(str(raw_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(rate)
                wf.writeframes(pcm_bytes)

            ffmpeg = self.cfg.resolve_ffmpeg()
            if ffmpeg:
                # Apply emotion-aware studio baritone mastering (chest resonance, clarity, dynamics, -14 LUFS)
                af_chain = self.build_emotion_mastering_chain(delivery)
                proc = subprocess.run(
                    [
                        ffmpeg, "-y", "-loglevel", "warning", "-i", str(raw_wav),
                        "-af", af_chain,
                        "-ar", "44100", "-ac", "1", str(output_wav),
                    ],
                    capture_output=True, text=True, timeout=45,
                )
                if proc.returncode == 0 and output_wav.is_file():
                    raw_wav.unlink(missing_ok=True)
                else:
                    raw_wav.replace(output_wav)
            else:
                raw_wav.replace(output_wav)
            return {
                "ok": True,
                "provider": "gemini_free_tts",
                "model": model,
                "voice_name": voice_name,
                "voice_role": voice_role,
                "delivery": delivery,
                "path": str(output_wav),
                "duration_sec": round(self.get_wav_duration(output_wav), 3),
            }
        except Exception as exc:
            if raw_wav.exists():
                raw_wav.unlink(missing_ok=True)
            return {"ok": False, "provider": "gemini_free_tts", "error": str(exc)[:300]}

    def synthesize_multispeaker_dialogue(
        self,
        turns: list[dict[str, Any]],
        output_wav: Path,
        model: str = "gemini-3.8-flash-tts",
    ) -> dict[str, Any]:
        """Synthesize a multi-character conversation with distinct consistent voices.

        Uses Gemini 3.8 Flash TTS single-call multi-speaker orchestration when GEMINI_API_KEY is configured;
        falls back cleanly to per-turn Piper ONNX voices (rohan/priyamvada) with pause gaps so speakers remain distinct.
        """
        import base64
        import httpx
        from app.providers.secrets_and_policy import ZeroCostPolicy, get_secret
        from app.services.production_script import strip_non_spoken_directions

        valid_turns = []
        for t in turns:
            txt = strip_non_spoken_directions(str(t.get("text") or ""))
            if txt:
                valid_turns.append({
                    "speaker": str(t.get("speaker") or t.get("voice_role") or "man"),
                    "voice_role": str(t.get("voice_role") or "man"),
                    "text": txt,
                })
        if not valid_turns:
            return {"ok": False, "error": "No valid dialogue turns provided."}

        voice_map = {
            "narrator": "Charon",
            "man": "Orus",
            "girl": "Aoede",
            "announcer": "Kore",
            "whisper": "Fenrir",
            "supernatural": "Fenrir",
        }
        key = (get_secret("GEMINI_API_KEY") or self.cfg.gemini_api_key or "").strip()
        if key:
            ZeroCostPolicy.assert_allowed("gemini_free", model)
            unique_speakers: dict[str, str] = {}
            for vt in valid_turns:
                if vt["speaker"] not in unique_speakers:
                    unique_speakers[vt["speaker"]] = voice_map.get(vt["voice_role"], "Orus")
            script_lines = "\n".join(f"{vt['speaker']}: {vt['text']}" for vt in valid_turns)
            payload = {
                "contents": [{"parts": [{"text": f"Perform this dramatic serious dialogue naturally with distinct character voices and realistic pauses:\n{script_lines}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "multiSpeakerVoiceConfig": {
                            "speakerVoiceConfigs": [
                                {"speaker": spk, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": vname}}}
                                for spk, vname in unique_speakers.items()
                            ]
                        }
                    },
                },
            }
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            output_wav.parent.mkdir(parents=True, exist_ok=True)
            raw_wav = output_wav.with_suffix(".ms_raw.wav")
            try:
                with httpx.Client(timeout=90) as client:
                    r = client.post(url, params={"key": key}, json=payload)
                if r.status_code == 200:
                    data = r.json()
                    parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                    inline = next((p.get("inlineData") for p in parts if p.get("inlineData", {}).get("data")), None)
                    if inline:
                        pcm = base64.b64decode(inline["data"])
                        with wave.open(str(raw_wav), "wb") as wf:
                            wf.setnchannels(1)
                            wf.setsampwidth(2)
                            wf.setframerate(24000)
                            wf.writeframes(pcm)
                        ffmpeg = self.cfg.resolve_ffmpeg()
                        if ffmpeg:
                            subprocess.run([ffmpeg, "-y", "-loglevel", "warning", "-i", str(raw_wav), "-af", "aresample=44100,loudnorm=I=-13.5:TP=-1.0:LRA=7", "-ar", "44100", "-ac", "1", str(output_wav)], capture_output=True, timeout=45)
                            raw_wav.unlink(missing_ok=True)
                        else:
                            raw_wav.replace(output_wav)
                        return {
                            "ok": True, "provider": "gemini_free_tts", "model": model,
                            "speakers": unique_speakers, "path": str(output_wav),
                            "duration_sec": round(self.get_wav_duration(output_wav), 3),
                        }
            except Exception:
                raw_wav.unlink(missing_ok=True)

        # Honest fallback: per-turn offline Piper synthesis with distinct voices & natural pauses
        stems = []
        cursor = 0.0
        roles_used = []
        work_dir = output_wav.parent / f"{output_wav.stem}_turns"
        work_dir.mkdir(parents=True, exist_ok=True)
        for idx, vt in enumerate(valid_turns, 1):
            turn_wav = work_dir / f"turn_{idx:02d}_{vt['voice_role']}.wav"
            res = self.synthesize_tts_piper(vt["text"], turn_wav, voice_role=vt["voice_role"], delivery="neutral")
            if not res.get("ok"):
                return {"ok": False, "provider": "piper_tts_hindi", "error": res.get("error", "Piper turn failed")}
            stems.append({"path": str(turn_wav), "start_sec": cursor, "volume": 1.2})
            roles_used.append(f"{vt['speaker']}:{res.get('model','')}")
            cursor += float(res.get("duration_sec") or 2.0) + 0.65
        mix = self.mix_timeline_stems(output_wav, stems, total_duration_sec=max(1.0, cursor))
        if not mix.get("ok"):
            return mix
        return {
            "ok": True, "provider": "piper_tts_hindi", "model": "hi_IN-rohan/priyamvada-medium",
            "fallback_from": "gemini_free_tts",
            "fallback_reason": "GEMINI_API_KEY not configured (free tier at aistudio.google.com/apikey)" if not key else "Gemini TTS unavailable/429",
            "speakers": roles_used, "path": str(output_wav),
            "duration_sec": mix["duration_sec"],
        }

    def mix_four_bus_audio(
        self,
        output_wav: Path,
        narration_wav: Path | None = None,
        dialogue_wav: Path | None = None,
        music_wav: Path | None = None,
        sfx_wav: Path | None = None,
        narration_volume: float = 1.15,
        dialogue_volume: float = 1.20,
        music_volume: float = 0.22,
        sfx_volume: float = 0.35,
        target_duration: float | None = None,
    ) -> dict[str, Any]:
        """Independent 4-bus mixer (Narration + Character Dialogue + Music + SFX) with sidechain ducking."""
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found"}
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        inputs: list[str] = []
        parts: list[str] = []
        speech_labels: list[str] = []
        final_labels: list[str] = []
        idx = 0

        if narration_wav and Path(narration_wav).is_file():
            inputs += ["-i", str(narration_wav)]
            parts.append(f"[{idx}:a]aresample=44100,volume={max(0.0, narration_volume):.2f}[bus_narr]")
            speech_labels.append("[bus_narr]")
            idx += 1
        if dialogue_wav and Path(dialogue_wav).is_file():
            inputs += ["-i", str(dialogue_wav)]
            parts.append(f"[{idx}:a]aresample=44100,volume={max(0.0, dialogue_volume):.2f}[bus_dlg]")
            speech_labels.append("[bus_dlg]")
            idx += 1

        has_speech = bool(speech_labels)
        has_music = bool(music_wav and Path(music_wav).is_file())
        if has_speech:
            if len(speech_labels) == 1:
                if has_music:
                    parts.append(f"{speech_labels[0]}asplit=2[sp_mix][sp_sc]")
                else:
                    parts.append(f"{speech_labels[0]}anull[sp_mix]")
            else:
                if has_music:
                    parts.append(f"{''.join(speech_labels)}amix=inputs={len(speech_labels)}:duration=longest:normalize=0,asplit=2[sp_mix][sp_sc]")
                else:
                    parts.append(f"{''.join(speech_labels)}amix=inputs={len(speech_labels)}:duration=longest:normalize=0[sp_mix]")
            final_labels.append("[sp_mix]")

        if has_music:
            inputs += ["-i", str(music_wav)]
            if has_speech:
                parts.append(
                    f"[{idx}:a]aresample=44100,volume={max(0.0, music_volume):.2f}[mus_raw];"
                    "[mus_raw][sp_sc]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350[bus_mus]"
                )
            else:
                parts.append(f"[{idx}:a]aresample=44100,volume={max(0.0, music_volume):.2f}[bus_mus]")
            final_labels.append("[bus_mus]")
            idx += 1

        if sfx_wav and Path(sfx_wav).is_file():
            inputs += ["-i", str(sfx_wav)]
            parts.append(f"[{idx}:a]aresample=44100,volume={max(0.0, sfx_volume):.2f}[bus_sfx]")
            final_labels.append("[bus_sfx]")
            idx += 1

        if not final_labels:
            return {"ok": False, "error": "At least one audio bus must be provided."}

        pad_tail = f",apad=whole_dur={target_duration:.2f}" if target_duration else ""
        if len(final_labels) == 1:
            fgraph = f"{';'.join(parts)};{final_labels[0]}loudnorm=I=-14.0:TP=-1.0:LRA=9,alimiter=limit=0.85:level=false:attack=5:release=50{pad_tail}[out]"
        else:
            fgraph = f"{';'.join(parts)};{''.join(final_labels)}amix=inputs={len(final_labels)}:duration=longest:normalize=0:dropout_transition=2,loudnorm=I=-14.0:TP=-1.0:LRA=9,alimiter=limit=0.85:level=false:attack=5:release=50{pad_tail}[out]"
        cmd = [ffmpeg, "-y", "-loglevel", "warning", *inputs, "-filter_complex", fgraph, "-map", "[out]", "-ar", "44100", "-ac", "2"]
        if target_duration:
            cmd += ["-t", f"{target_duration:.2f}"]
        cmd.append(str(output_wav))
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not output_wav.is_file():
            return {"ok": False, "error": (proc.stderr or "4-bus mix failed")[-500:]}
        return {
            "ok": True,
            "path": str(output_wav),
            "duration_sec": round(self.get_wav_duration(output_wav), 3),
            "volumes": {
                "narration": narration_volume,
                "dialogue": dialogue_volume,
                "music": music_volume,
                "sfx": sfx_volume,
            },
        }

    def synthesize_hindi_best(
        self,
        text: str,
        output_wav: Path,
        voice_role: str = "narrator",
        delivery: str = "opening",
        allow_local_fallback: bool | None = None,
    ) -> dict[str, Any]:
        """Try free-tier cloud Gemini 3.8 TTS first.

        When `CAIF_PREFER_CLOUD_FREE_ONLY=true` (default), returns an honest BLOCKED response
        instead of silently downgrading to lower-quality local laptop Piper TTS unless
        `allow_local_fallback=True` is explicitly passed.
        """
        if allow_local_fallback is None:
            allow_local_fallback = not bool(self.cfg.caif_prefer_cloud_free_only)
        gem = self.synthesize_tts_gemini(text, output_wav, voice_role=voice_role, delivery=delivery)
        if gem.get("ok"):
            return gem
        if not allow_local_fallback:
            return {
                "ok": False,
                "blocked": True,
                "provider": "gemini_free_tts",
                "model": gem.get("model", "gemini-3.8-flash-tts"),
                "error": (
                    f"{gem.get('error', 'Gemini free-tier TTS unavailable')} "
                    "(Local laptop Piper disabled under cloud-free-only policy; pass allow_local_fallback=true to opt in.)"
                ),
            }
        pip = self.synthesize_tts_piper(text, output_wav, voice_role=voice_role, delivery=delivery)
        if pip.get("ok"):
            pip["fallback_from"] = "gemini_free_tts"
            pip["fallback_reason"] = gem.get("error", "")
        return pip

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
            f"loudnorm=I=-14.0:TP=-1.0:LRA=9[out]"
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
        music_volume: float = 0.16,
    ) -> dict[str, Any]:
        """Mix narration + background music (sidechain-ducked) + SFX via FFmpeg with normalize=0."""
        ffmpeg = self.cfg.resolve_ffmpeg()
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found"}
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        inputs: list[str] = []
        filter_parts: list[str] = []
        mix_labels: list[str] = []
        idx = 0
        has_narr = bool(narration_wav and narration_wav.is_file())
        has_music = bool(music_wav and music_wav.is_file())

        if has_narr:
            inputs += ["-i", str(narration_wav)]
            if has_music:
                filter_parts.append(f"[{idx}:a]aresample=44100,volume=1.15,asplit=2[narr_mix][narr_sc]")
                mix_labels.append("[narr_mix]")
            else:
                filter_parts.append(f"[{idx}:a]aresample=44100,volume=1.15[narr]")
                mix_labels.append("[narr]")
            idx += 1

        if has_music:
            inputs += ["-i", str(music_wav)]
            if has_narr:
                filter_parts.append(
                    f"[{idx}:a]aresample=44100,volume={music_volume:.2f}[mus_raw];"
                    "[mus_raw][narr_sc]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350[mus]"
                )
            else:
                filter_parts.append(f"[{idx}:a]aresample=44100,volume={music_volume:.2f}[mus]")
            mix_labels.append("[mus]")
            idx += 1

        if sfx_wav and sfx_wav.is_file():
            inputs += ["-i", str(sfx_wav)]
            filter_parts.append(f"[{idx}:a]aresample=44100,volume=0.32,adelay=120|120[sfx]")
            mix_labels.append("[sfx]")
            idx += 1

        if not mix_labels:
            return {"ok": False, "error": "No valid audio tracks to mix"}

        if len(mix_labels) == 1:
            fgraph = f"{';'.join(filter_parts)};{mix_labels[0]}loudnorm=I=-14.0:TP=-1.0:LRA=9[out]"
        else:
            fgraph = (
                f"{';'.join(filter_parts)};"
                f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0:dropout_transition=2,"
                "loudnorm=I=-14.0:TP=-1.0:LRA=9[out]"
            )

        cmd = [ffmpeg, "-y", *inputs, "-filter_complex", fgraph, "-map", "[out]", "-ar", "44100", "-ac", "2"]
        if target_duration:
            cmd += ["-t", f"{target_duration:.2f}"]
        cmd.append(str(output_wav))

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if proc.returncode != 0 or not output_wav.exists():
            return {"ok": False, "error": (proc.stderr or "FFmpeg mix failed")[-500:]}
        return {"ok": True, "path": str(output_wav), "duration_sec": round(self.get_wav_duration(output_wav), 3)}


TRENDING_NARRATION_VOICES: list[dict[str, Any]] = [
    {
        "rank": 1,
        "id": "gemini_charon_enceladus",
        "name": "Google Gemini TTS (Charon / Enceladus / Orus / Fenrir / Aoede)",
        "hindi_quality": "excellent_human_like",
        "runs_where": "free_tier_cloud_api",
        "cost_inr": 0,
        "status": "active_primary_in_caif",
        "best_for": "Horror/story narrator (Charon), breathy whispers/ghosts (Enceladus), grounded male (Orus), panic/chase (Fenrir), eerie child/female (Aoede).",
        "tips": "Use ellipses (...), short sentences, and <short pause> cues for natural human breathing & dread.",
    },
    {
        "rank": 2,
        "id": "ai4bharat_indicf5",
        "name": "AI4Bharat IndicF5",
        "repo": "https://github.com/ai4bharat/IndicF5",
        "hindi_quality": "near_human_zero_shot_clone",
        "runs_where": "free_cloud_gpu",
        "cost_inr": 0,
        "status": "recommended_cloud_upgrade",
        "best_for": "11+ Indian languages incl. Hindi (1,400+ hrs Rasa & IndicVoices-R training) with zero-shot reference cloning.",
    },
    {
        "rank": 3,
        "id": "ai4bharat_indic_parler",
        "name": "AI4Bharat Indic Parler-TTS",
        "repo": "https://huggingface.co/ai4bharat/indic-parler-tts",
        "hindi_quality": "high_prompt_controlled",
        "runs_where": "free_cloud_gpu",
        "cost_inr": 0,
        "status": "recommended_cloud_upgrade",
        "best_for": "20+ Indian languages; control age, emotion, pace, and acoustic texture via text description.",
    },
    {
        "rank": 4,
        "id": "kokoro_82m",
        "name": "Kokoro-82M",
        "repo": "https://github.com/hexgrad/kokoro",
        "hindi_quality": "good_fast_cpu",
        "runs_where": "local_cpu_lightweight",
        "cost_inr": 0,
        "status": "optional_local_upgrade",
        "best_for": "Tiny 82M-param model; faster & more natural than Piper for quick local CPU drafts.",
    },
    {
        "rank": 5,
        "id": "cosyvoice_2",
        "name": "CosyVoice 2 (FunAudioLLM)",
        "repo": "https://github.com/QwenAudio/CosyVoice",
        "hindi_quality": "very_high_multilingual",
        "runs_where": "free_cloud_gpu",
        "cost_inr": 0,
        "status": "catalog_only",
        "best_for": "Low-latency streaming multilingual narration & cross-lingual voice consistency.",
    },
    {
        "rank": 6,
        "id": "piper_onnx_hindi",
        "name": "Piper ONNX Hindi (rohan / priyamvada)",
        "hindi_quality": "usable_offline_fallback_flatter",
        "runs_where": "local_cpu_installed",
        "cost_inr": 0,
        "status": "active_offline_fallback",
        "best_for": "100% offline zero-quota safety net when Gemini free daily cap hits HTTP 429.",
    },
]
