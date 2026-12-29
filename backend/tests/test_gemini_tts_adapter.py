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

        blocked = ae.synthesize_hindi_best("रात का वक्त था।", out_wav, voice_role="narrator", delivery="opening")
        assert blocked["ok"] is False
        assert blocked["blocked"] is True
        assert blocked["provider"] == "gemini_free_tts"

        best = ae.synthesize_hindi_best(
            "रात का वक्त था।",
            out_wav,
            voice_role="narrator",
            delivery="opening",
            allow_local_fallback=True,
        )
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
    # Ensure NO inline English stage direction is leaked into spoken text!
    assert "Speak " not in sent_json["contents"][0]["parts"][0]["text"]
    assert "systemInstruction" not in sent_json
    assert "आधी रात का वक्त था।" in sent_json["contents"][0]["parts"][0]["text"]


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


def test_gemini_free_tts_listed_in_provider_catalog():
    from app.providers.registry import get_provider_catalog

    ids = {p.provider_id: p for p in get_provider_catalog(None)}
    assert "gemini_free_tts" in ids
    assert ids["gemini_free_tts"].capability == "tts"
    assert ids["gemini_free_tts"].requires_billing is False
    assert ids["gemini_free_tts"].tier == "limited_free"


def test_production_callers_route_through_synthesize_hindi_best():
    root = Path(__file__).resolve().parents[1] / "app"
    reg_txt = (root / "agents" / "registry.py").read_text(encoding="utf-8")
    routes_txt = (root / "api" / "routes.py").read_text(encoding="utf-8")
    assert "engine.synthesize_hindi_best(" in reg_txt
    assert "engine.synthesize_tts_piper(" not in reg_txt
    assert "engine.synthesize_hindi_best(" in routes_txt
    assert "engine.synthesize_tts_piper(" not in routes_txt
