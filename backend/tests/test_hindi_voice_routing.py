from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.audio_engine import AudioEngine
from app.services.ffmpeg_service import FFmpegService


def test_voices_endpoint_reports_piper_hindi_ready():
    client = TestClient(app)
    r = client.get("/api/audio/voices")
    assert r.status_code == 200
    data = r.json()
    assert data["hindi_voice_ready"] is True
    assert data["hindi_voice_status"] == "Hindi Voice: Ready — Piper ONNX"
    assert data["hindi_provider"] == "piper_tts_hindi"
    names = {v["name"] for v in data["piper_hindi_voices"]}
    assert "hi_IN-rohan-medium" in names
    assert "hi_IN-priyamvada-medium" in names


def test_voices_endpoint_honest_when_piper_missing(monkeypatch):
    monkeypatch.setattr(AudioEngine, "list_piper_hindi_voices", lambda self: [])
    client = TestClient(app)
    r = client.get("/api/audio/voices?refresh=true")
    assert r.status_code == 200
    data = r.json()
    assert data["hindi_voice_ready"] is False
    assert data["hindi_voice_status"].startswith("Hindi Voice: Unavailable —")


def test_voices_endpoint_honest_on_synthesis_failure(monkeypatch):
    monkeypatch.setattr(
        AudioEngine,
        "synthesize_tts_piper",
        lambda self, text, output_wav, voice_role="man": {"ok": False, "error": "ONNX load failed"},
    )
    client = TestClient(app)
    r = client.get("/api/audio/voices?refresh=true")
    assert r.status_code == 200
    data = r.json()
    assert data["hindi_voice_ready"] is False
    assert "ONNX load failed" in data["hindi_voice_status"]


def test_hindi_tts_failure_never_falls_back_to_sapi5(monkeypatch):
    monkeypatch.setattr(
        AudioEngine,
        "synthesize_tts_piper",
        lambda self, text, output_wav, voice_role="man", delivery="neutral": {"ok": False, "error": "forced piper error"},
    )
    client = TestClient(app)
    r = client.post("/api/audio/tts", json={"text": "नमस्ते दुनिया", "language": "hi"})
    assert r.status_code == 503
    assert "Refusing to substitute English SAPI5" in r.text


def test_hindi_tts_routes_to_piper_never_sapi5():
    client = TestClient(app)
    r = client.post("/api/audio/tts", json={
        "text": "यात्रीगण कृपया ध्यान दें, काली ट्रेन आ रही है।",
        "language": "hi",
        "voice_role": "announcer",
        "allow_local_fallback": True,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["provider"] == "piper_tts_hindi"
    assert body["model"] == "hi_IN-priyamvada-medium"
    wav_path = Path(body["asset"]["file_path"])
    assert wav_path.is_file() and wav_path.stat().st_size > 2000
    loud = FFmpegService().measure_loudness(wav_path)
    assert loud["ok"] is True and loud["mean_volume_db"] > -30.0
    wav_path.unlink(missing_ok=True)


def test_baritone_narrator_and_train_whistle_sfx(tmp_path: Path):
    engine = AudioEngine()
    whistle = tmp_path / "whistle.wav"
    w_res = engine.generate_procedural_sfx(whistle, kind="train_whistle", duration_override=2.5)
    assert w_res["ok"] is True
    assert whistle.is_file() and whistle.stat().st_size > 50000
    w_loud = FFmpegService().measure_loudness(whistle)
    assert w_loud["ok"] is True and w_loud["mean_volume_db"] > -30.0

    narr_open = tmp_path / "narr_open.wav"
    narr_chase = tmp_path / "narr_chase.wav"
    phrase = "रात के दो बजे सुनसान प्लेटफॉर्म नंबर शून्य पर ठंडी हवा चल रही थी।"
    r1 = engine.synthesize_tts_piper(phrase, narr_open, voice_role="narrator", delivery="opening")
    r2 = engine.synthesize_tts_piper(phrase, narr_chase, voice_role="narrator", delivery="chase")
    assert r1["ok"] is True and r2["ok"] is True
    assert r1["provider"] == "piper_tts_hindi"
    assert r1["delivery"] == "opening" and r2["delivery"] == "chase"
    # Chase delivery should be measurably faster than slow opening delivery
    assert r2["duration_sec"] < r1["duration_sec"]
    l1 = FFmpegService().measure_loudness(narr_open)
    assert l1["ok"] is True and l1["mean_volume_db"] > -24.0 and l1["max_volume_db"] < -0.2

