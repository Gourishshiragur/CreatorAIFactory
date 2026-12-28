from __future__ import annotations

from pathlib import Path

from app.providers.registry import get_provider_catalog, route_capability
from app.services.audio_engine import AudioEngine
from app.services.production_script import check_audio_quality, strip_non_spoken_directions, structure_production_script


def test_script_separation_never_reads_camera_or_visuals():
    raw = (
        "दृश्य 1 — प्लेटफॉर्म नंबर 0\n"
        "CAMERA: Slow dolly-in through dense railway fog.\n"
        "VISUAL: Dark empty station with flickering yellow bulb.\n"
        "MUSIC: Low bowed cello horror drone.\n"
        "SFX: Train whistle in distance.\n"
        "Narrator: [CAMERA: close-up] आधी रात का वक्त था। हवा में ठंडक थी।\n"
        "Man: मैं फिर यहीं क्यों आ गया?\n"
        "Girl: यहाँ की स्टेशन अनाउंसर मेरी माँ है।\n"
    )
    out = structure_production_script(raw, category="horror", language="hi")
    assert out["counts"]["scenes"] == 1
    assert out["counts"]["narrator_lines"] == 1
    assert out["counts"]["dialogue_lines"] == 2
    assert out["counts"]["camera_directions"] == 1
    assert out["counts"]["visual_descriptions"] == 1
    assert out["counts"]["music_instructions"] == 1
    assert out["counts"]["sfx_cues"] == 1
    narr_txt = out["narrator_script"][0]["text"]
    assert "आधी रात का वक्त था" in narr_txt
    assert "CAMERA" not in narr_txt and "close-up" not in narr_txt.lower()
    assert strip_non_spoken_directions("VISUAL: rainy street") == ""


def test_capability_router_honest_zero_budget_enforcement():
    cat = {p.provider_id: p for p in get_provider_catalog(None)}
    assert cat["gemini_free_tts"].extra["model"] == "gemini-3.8-flash-tts"
    assert cat["gemini_free_lite_tts"].extra["model"] == "gemini-3.8-flash-lite-tts"
    assert cat["gemini_video_paid"].status == "disabled_paid"
    assert cat["suno_udio"].status == "disabled_paid"

    # Veo 3.1 native audio/video MUST stay blocked at ₹0
    nat = route_capability("native_audio_video")
    assert nat["status"] == "BLOCKED"
    assert nat["selected"] is None
    assert any("Veo 3.1" in b for b in nat["blocked_paid_or_policy"])

    # Real singing MUST stay blocked (never label spoken TTS as singing!)
    sing = route_capability("real_singing")
    assert sing["status"] == "BLOCKED"
    assert sing["selected"] is None

    # AI video must NEVER silently select local Blender primitives
    vid = route_capability("ai_video")
    assert vid["selected"] is None or vid["selected"]["provider_id"] != "blender_3d_local"

    # Under default cloud_only=True, local low-quality laptop engines are skipped cleanly
    loc = route_capability("local_3d_cgi", cloud_only=True)
    assert loc["status"] == "BLOCKED"
    assert loc["cloud_only"] is True
    assert route_capability("local_3d_cgi", cloud_only=False)["selected"]["provider_id"] == "blender_3d_local"

    # Without GEMINI_API_KEY, expressive TTS in cloud-only mode reports BLOCKED honestly (no silent Piper downgrade)
    tts_cloud = route_capability("expressive_tts", cloud_only=True)
    assert tts_cloud["cloud_only"] is True
    if tts_cloud["selected"] is not None:
        assert tts_cloud["selected"]["provider_id"].startswith("gemini_free")
    else:
        assert tts_cloud["status"] == "BLOCKED"


def test_four_bus_mix_and_audio_quality_check(tmp_path: Path):
    ae = AudioEngine()
    narr = tmp_path / "narr.wav"
    dlg = tmp_path / "dlg.wav"
    mus = tmp_path / "mus.wav"
    sfx = tmp_path / "sfx.wav"
    out = tmp_path / "four_bus.wav"

    assert ae.synthesize_tts_piper("आधी रात का वक्त था।", narr, voice_role="narrator", delivery="opening")["ok"]
    assert ae.synthesize_tts_piper("तुम कौन हो?", dlg, voice_role="girl", delivery="neutral")["ok"]
    assert ae.generate_procedural_music(mus, mood="dark_horror", duration_sec=4.0)["ok"]
    assert ae.generate_procedural_sfx(sfx, kind="train_whistle", duration_override=2.0)["ok"]

    mix = ae.mix_four_bus_audio(
        out,
        narration_wav=narr,
        dialogue_wav=dlg,
        music_wav=mus,
        sfx_wav=sfx,
        narration_volume=1.15,
        dialogue_volume=1.25,
        music_volume=0.18,
        sfx_volume=0.30,
        target_duration=4.5,
    )
    assert mix["ok"] is True
    assert mix["volumes"]["dialogue"] == 1.25
    qc = check_audio_quality(out, expected_text="आधी रात का वक्त था। तुम कौन हो?", language="hi")
    assert qc["ok"] is True
    assert qc["is_audible"] is True
    assert qc["clipping_risk"] is False
    assert qc["hindi_validation"]["script_valid"] is True


def test_voice_agent_skips_pure_visual_camera_directions():
    from app.agents.base import AgentContext
    from app.agents.registry import VoiceTTSAgent

    agent = VoiceTTSAgent()
    ctx = AgentContext(
        db=None, workspace_id="ws", project_id="p1", job_id="j1",
        state={"full_narration": "CAMERA: Slow zoom.\nVISUAL: Foggy railway platform.\nSFX: Train whistle."},
    )
    res = agent.execute({"language": "hi", "category": "horror"}, ctx)
    assert res.ok is True
    assert res.output.get("tts_skipped") is True
    assert ctx.state["narration_path"] == ""


def test_cinematic_prompt_builder_and_flow_music_policy():
    from app.services.production_script import build_cinematic_scene_prompt

    out = build_cinematic_scene_prompt(
        subject_action="A weary Indian man in a dark rain-soaked wool coat slowly turns around on an empty railway platform.",
        camera_preset="subtle_handheld_tracking",
    )
    assert "ARRI Alexa" in out["prompt"]
    assert "35mm anamorphic lens" in out["prompt"]
    assert "Subtle handheld tracking shot" in out["prompt"]
    assert "One continuous unbroken take, no jump cuts" in out["prompt"]
    assert "Natural ambient sound only" in out["prompt"]
    assert "2D cartoon, anime, cel-shaded" in out["negative_prompt"]
    assert out["tts_spoken"] is False

    cat = {p.provider_id: p for p in get_provider_catalog(None)}
    assert cat["lyria_4_api_paid"].status == "disabled_paid"
    assert cat["lyria_4_api_paid"].requires_billing is True
    assert cat["google_flow_music_web"].status == "manual_web_only"
    assert cat["google_flow_music_web"].requires_billing is False
