from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.services.audio_engine import AudioEngine
from app.services.auto_director import auto_direct_topic
from app.services.cinematic_compositor import render_animated_scene_clip
from app.services.ffmpeg_service import FFmpegService
from app.services.internet_research_engine import (
    build_viral_cinematic_grammar,
    detect_requested_style,
    run_dynamic_internet_research,
)


def test_detect_requested_style_honors_user_intent():
    assert detect_requested_style("Make a 2D anime story with soft lighting")["style_mode"] == "2d_cinematic"
    assert detect_requested_style("Create a 3D Pixar short film")["style_mode"] == "3d_cinematic"
    dual = detect_requested_style("Make one 2d and one 3d emotional story about a father")
    assert dual["style_mode"] == "dual_2d_and_3d"
    assert dual["explicit_2d"] and dual["explicit_3d"]
    assert detect_requested_style("Cute claymation nursery rhyme")["style_mode"] == "claymation"
    assert detect_requested_style("Realistic cinematic horror reel with shadows and reflections")["viral_cinematic_mode"] is True


def test_viral_cinematic_grammar_per_category():
    emo = build_viral_cinematic_grammar("motivational", "2d_cinematic", "father and autistic son emotional tears")
    assert emo["archetype"] == "viral_emotional_story_reel"
    assert emo["music_mood"] == "emotional"
    assert "golden_dust_motes" in emo["atmosphere_fx"]

    hor = build_viral_cinematic_grammar("horror", "photorealistic_cinema", "haunted rain railway platform")
    assert hor["archetype"] == "viral_horror_cinema_reel"
    assert hor["music_mood"] == "horror"
    assert "rain_streaks" in hor["atmosphere_fx"]

    kids = build_viral_cinematic_grammar("kids_animated_songs", "claymation", "twinkle song")
    assert kids["music_mood"] == "kids"

    de = build_viral_cinematic_grammar("data_engineering", "auto_best_quality", "pyspark skew")
    assert de["music_mood"] == "tech"


def test_dynamic_research_offline_honest_no_fabrication():
    res = run_dynamic_internet_research(
        topic="Emotional Hindi 2D story of a father and autistic son",
        category="motivational",
        style_mode="2d_cinematic",
        language="hi",
        enable_network=False,
    )
    assert res["ok"] is True
    assert res["zero_budget_enforced"] is True
    assert res["sources_succeeded"] == 0
    assert res["github_repos"] == []
    assert res["viral_cinematic_grammar"]["music_mood"] == "emotional"
    assert Path(res["cache_path"]).is_file()


def test_auto_director_runs_research_first_and_selects_emotional_mood():
    res = auto_direct_topic(
        topic="Realistic cinematic 2D emotional Hindi story about a father raising his autistic son",
        auto_fetch_cc0=False,
        probe_github=False,
        enable_network=False,
    )
    assert res["ok"] is True
    assert res["auto_decisions"]["style_detection"]["style_mode"] == "2d_cinematic"
    assert res["auto_decisions"]["music_mood"] == "emotional"
    assert res["viral_cinematic_grammar"]["archetype"] == "viral_emotional_story_reel"
    assert res["director_pack_summary"]["total_duration_sec"] >= 180


def test_audio_engine_emotional_music_and_sfx(tmp_path: Path):
    eng = AudioEngine()
    m_wav = tmp_path / "emo.wav"
    r_wav = tmp_path / "rain.wav"
    p_wav = tmp_path / "phone.wav"

    rm = eng.generate_procedural_music(m_wav, duration_sec=6.0, mood="emotional")
    rr = eng.generate_procedural_sfx(r_wav, kind="rain", duration_override=2.5)
    rp = eng.generate_procedural_sfx(p_wav, kind="phone_chime")

    assert rm["ok"] and m_wav.stat().st_size > 100000
    assert rr["ok"] and r_wav.stat().st_size > 50000
    assert rp["ok"] and p_wav.stat().st_size > 20000


def test_inapp_compositor_renders_animated_mp4(tmp_path: Path):
    img_path = tmp_path / "frame.jpg"
    Image.new("RGB", (640, 360), (42, 64, 96)).save(img_path, "JPEG")
    out_mp4 = tmp_path / "seg.mp4"
    render_animated_scene_clip(
        img_path,
        out_mp4,
        dur_sec=2.0,
        scene_num=1,
        fx_tags=["golden_dust_motes", "rain_streaks", "warm_sunlight_shimmer"],
        width=640,
        height=360,
        fps=12,
    )
    probe = FFmpegService().probe(out_mp4)
    assert out_mp4.is_file() and out_mp4.stat().st_size > 5000
    assert 1.8 <= float(probe.get("duration_sec") or 0) <= 2.3


def test_api_research_and_auto_direct_endpoints():
    client = TestClient(app)
    r1 = client.post("/api/research/dynamic", json={"topic": "3D Pixar emotional father story", "enable_network": False})
    assert r1.status_code == 200
    assert r1.json()["style_detection"]["style_mode"] == "3d_cinematic"

    r2 = client.post("/api/production/auto-direct", json={"topic": "2D anime horror platform", "auto_fetch_cc0": False, "enable_network": False})
    assert r2.status_code == 200
    assert r2.json()["auto_decisions"]["style_detection"]["style_mode"] == "2d_cinematic"
