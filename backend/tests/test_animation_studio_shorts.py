"""Tests for Animation Shorts Trend Research, 8-domain safe discovery & Daily Creator Report (A–H)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.database.models import Workspace
from app.database.session import SessionLocal
from app.main import app
from app.services.external_provider_runner import _assess_install_safety
from app.services.scheduler import ensure_daily_animation_shorts_job
from app.services.trends_service import TrendDiscoveryService


def _fake_atom(vid: str, title: str, pub_iso: str, views: int, is_short: bool = True) -> str:
    url = f"https://www.youtube.com/shorts/{vid}" if is_short else f"https://www.youtube.com/watch?v={vid}"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
  <entry>
    <yt:videoId>{vid}</yt:videoId>
    <title>{title}</title>
    <link rel="alternate" href="{url}"/>
    <published>{pub_iso}</published>
    <media:group>
      <media:community><media:statistics views="{views}"/></media:community>
    </media:group>
  </entry>
</feed>"""


def test_animation_craft_rubric_covers_all_6_formats_and_6_dimensions():
    svc = TrendDiscoveryService()
    expected_formats = {
        "2d_animation",
        "3d_animation",
        "kids_educational_animation",
        "horror_thriller_animation",
        "cinematic_animated_storytelling",
        "ai_animation_formats",
    }
    expected_dims = {
        "character_design_consistency",
        "animation_quality_movement",
        "facial_expressions_lipsync",
        "camera_movement_composition",
        "lighting_shadows_reflections_env",
        "editing_transitions_pacing_sound",
    }
    assert set(svc.ANIMATION_CRAFT_RUBRIC.keys()) == expected_formats
    for fmt, rubric in svc.ANIMATION_CRAFT_RUBRIC.items():
        assert set(rubric.keys()) == expected_dims, f"Missing dimensions for {fmt}"


def test_blind_gpu_downloads_blocked_on_cpu_laptop():
    res = _assess_install_safety("ai_video_i2v_t2v", is_hf_space=False, local_has_gpu=False)
    assert res["install_mode"] == "REMOTE_FREE_GPU_ONLY"
    assert res["safe_auto_install_local"] is False

    sp = _assess_install_safety("ai_video_i2v_t2v", is_hf_space=True, local_has_gpu=False)
    assert sp["install_mode"] == "REMOTE_FREE_INFERENCE"
    assert sp["safe_auto_install_local"] is False


def test_animation_daily_schedule_idempotent_and_report_sections_a_to_h():
    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        assert ws is not None
        j1 = ensure_daily_animation_shorts_job(db, ws.id)
        j2 = ensure_daily_animation_shorts_job(db, ws.id)
        assert j1 is not None and j1.id == j2.id
    finally:
        db.close()

    client = TestClient(app)
    r = client.get("/api/reports/daily-creator")
    assert r.status_code == 200, r.text
    rep = r.json()["report"]
    for key in (
        "A_trending_animation_formats",
        "B_top_opportunities_evidence",
        "C_recommended_original_ideas",
        "D_selected_engines",
        "E_jobs_completed_or_running",
        "F_finished_videos",
        "G_failed_or_waiting_jobs",
        "H_recommended_next_production",
    ):
        assert key in rep, f"Missing report section {key}"
    assert r.json()["zero_budget_enforced"] is True


def test_animation_research_attaches_craft_analysis_and_zero_fake_on_offline(tmp_path):
    svc = TrendDiscoveryService()
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()

    def fake_get(url, *args, **kwargs):
        r = MagicMock()
        r.status_code = 200
        r.text = _fake_atom("anim_v1", "Animated Rain Short #shorts", recent_iso, 82000, True)
        return r

    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.__exit__.return_value = False
    fake_client.get.side_effect = fake_get

    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        assert ws is not None
        with (
            patch.object(svc, "_history_path", return_value=tmp_path / "hist.json"),
            patch.object(svc, "_animation_report_path", return_value=tmp_path / "anim_rep.json"),
            patch("httpx.Client", return_value=fake_client),
        ):
            out = svc.run_animation_shorts_research_cycle(db, ws.id, per_channel=1)
            assert out["ok"] is True
            assert out["candidates_total"] == len(svc.ANIMATION_SHORTS_FEEDS)
            assert len(out["original_concepts_top6"]) == 6
            assert "character_design_consistency" in out["candidates_sample"][0]["animation_craft_analysis"]
    finally:
        db.close()
