from __future__ import annotations

import base64
import struct
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.services.audio_engine import AudioEngine


def test_gemini_tts_missing_key_honest_fallback(tmp_path: Path):
    ae = AudioEngine()
    out_wav = tmp_path / "missing_key.wav"
    with patch("app.providers.secrets_and_policy.get_secret", return_value=""):
        ae.cfg.gemini_api_key = ""
        res = ae.synthesize_tts_gemini("नमस्ते", out_wav, voice_role="narrator", delivery="opening")
        assert res["ok"] is False
        assert res["provider"] == "gemini_free_tts"
        assert "GEMINI_API_KEY" in res["error"]

        best = ae.synthesize_hindi_best("रात का वक्त था।", out_wav, voice_role="narrator", delivery="opening")
        assert best["ok"] is True
        assert best["provider"] == "piper_tts_hindi"
        assert best["fallback_from"] == "gemini_free_tts"
        assert out_wav.is_file() and out_wav.stat().st_size > 1000


def test_gemini_tts_mocked_pcm16_wav_conversion(tmp_path: Path):
    ae = AudioEngine()
    out_wav = tmp_path / "gem_test.wav"
    # Generate 0.25s silence PCM16 @ 24kHz
    pcm = struct.pack("<" + "h" * 6000, *([1200 if i % 100 < 50 else -1200 for i in range(6000)]))
    b64 = base64.b64encode(pcm).decode("ascii")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "inlineData": {
                                "mimeType": "audio/L16;rate=24000",
                                "data": b64,
                            }
                        }
                    ]
                }
            }
        ]
    }
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = mock_resp

    with (
        patch("app.providers.secrets_and_policy.get_secret", return_value="fake-test-key"),
        patch("httpx.Client", return_value=mock_client),
    ):
        res = ae.synthesize_tts_gemini("आधी रात का वक्त था।", out_wav, voice_role="narrator", delivery="ghost")
    assert res["ok"] is True
    assert res["provider"] == "gemini_free_tts"
    assert res["voice_name"] == "Charon"
    assert res["duration_sec"] > 0.2
    assert out_wav.is_file()
    # Confirm style direction & voiceName sent
    sent_json = mock_client.post.call_args.kwargs["json"]
    assert sent_json["generationConfig"]["responseModalities"] == ["AUDIO"]
    assert sent_json["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Charon"
    assert "serious, never comedic" in sent_json["contents"][0]["parts"][0]["text"]


def test_gemini_tts_429_quota_handling(tmp_path: Path):
    ae = AudioEngine()
    out_wav = tmp_path / "gem_429.wav"
    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = mock_resp

    with (
        patch("app.providers.secrets_and_policy.get_secret", return_value="fake-test-key"),
        patch("httpx.Client", return_value=mock_client),
    ):
        res = ae.synthesize_tts_gemini("टेस्ट", out_wav, voice_role="narrator")
    assert res["ok"] is False
    assert res["status_code"] == 429
    assert "quota" in res["error"].lower()
