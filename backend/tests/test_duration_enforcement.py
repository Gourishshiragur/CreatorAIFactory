from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.agents.base import AgentContext
from app.agents.registry import AIVideoGenerationAgent, Animation3DAgent, QualityAssuranceAgent, VideoDirectorEditorAgent
from app.database.models import ContentProject, MediaAsset, QualityReport, User, Workspace
from app.database.session import SessionLocal
from app.providers.cloud_video import CloudVideoAdapter
from app.services.duration_planner import DurationPlanner, required_min_duration_for_category
from app.services.qa_service import QualityAssuranceService


def _get_default_ids(db):
    user = db.query(User).first()
    ws = db.query(Workspace).first()
    assert user is not None and ws is not None
    return user.id, ws.id


def test_duration_planner_enforces_120s_min_and_300_default_for_horror():
    planner = DurationPlanner()
    plan = planner.plan(
        prompt="Platform Number 0 Part 2 Hindi supernatural horror thriller",
        category="horror",
        platform="youtube_long",
        duration_mode="ai_decide",
    )
    assert plan["ok"] is True
    assert plan["recommended_duration_sec"] >= 300
    assert plan["min_effective_sec"] >= 120
    assert plan["planned_scenes_count"] >= 7
    assert sum(s["duration_sec"] for s in plan["scene_plan"]) == plan["recommended_duration_sec"]


def test_duration_planner_blocks_short_custom_horror_final_film():
    planner = DurationPlanner()
    res_custom = planner.plan(
        prompt="Quick horror clip",
        category="horror",
        platform="youtube_long",
        duration_mode="custom_exact",
        custom_duration_sec=5,
    )
    assert res_custom["ok"] is False
    assert res_custom["conflict"] is True
    assert res_custom.get("min_required_sec") == 120

    res_cap = planner.plan(
        prompt="Horror capped too low",
        category="thriller",
        platform="youtube_long",
        duration_mode="ai_decide",
        max_duration_sec=20,
    )
    assert res_cap["ok"] is False
    assert res_cap["conflict"] is True


def test_duration_planner_horror_even_on_short_platform_keeps_120_floor():
    assert required_min_duration_for_category("horror", "youtube_short") == 120
    plan = DurationPlanner().plan(
        prompt="Midnight train ghost story",
        category="horror",
        platform="youtube_short",
        aspect_ratio="9:16",
        duration_mode="ai_decide",
    )
    assert plan["ok"] is True
    assert plan["recommended_duration_sec"] >= 120
    assert plan["min_effective_sec"] >= 120


def test_qa_rejects_5s_video_for_120s_horror_request(tmp_path: Path):
    fake_mp4 = tmp_path / "short_5s.mp4"
    fake_mp4.write_bytes(b"\x00" * 5000)

    proj = ContentProject(
        id="test-proj-5s",
        user_id="u1",
        workspace_id="w1",
        title="Platform 0 Horror Test",
        topic="Hindi supernatural train horror",
        category="horror",
        language="hi",
        format_profile="youtube_long",
        aspect_ratio="16:9",
        resolution="1280x720",
        duration_target_sec=120,
        animation_mode="auto_best_quality",
        status="draft",
    )
    asset = MediaAsset(
        workspace_id="w1",
        project_id="test-proj-5s",
        asset_type="video",
        asset_role="final",
        title="Short 5s video",
        file_path=str(fake_mp4),
        provider="hf_zerogpu_video",
        license_type="ltx_community_free_under_10m",
        commercial_safe=True,
    )
    qa = QualityAssuranceService()
    with patch.object(
        qa.ff,
        "probe",
        return_value={
            "ok": True, "has_video": True, "has_audio": True,
            "duration_sec": 5.0, "video_duration_sec": 5.0, "audio_duration_sec": 5.0,
            "width": 768, "height": 432,
        },
    ), patch.object(qa.ff, "detect_black_frames", return_value=[]), patch.object(
        qa.ff, "detect_silence", return_value=[]
    ), patch.object(
        qa.ff, "measure_loudness", return_value={"ok": True, "mean_volume_db": -16.0, "max_volume_db": -2.0}
    ):
        report = qa.inspect_project_video(
            proj, fake_mp4, [asset],
            scenes_count=1, min_duration_sec=120.0, require_dialogue_audio=True,
        )
    assert report["passed"] is False
    assert report["checks"]["min_duration_satisfied"] is False
    assert any("below required minimum" in d.lower() for d in report["defects"])


def test_animation_3d_never_defaults_to_4s_for_horror(tmp_path: Path):
    db = SessionLocal()
    proj = None
    try:
        uid, wid = _get_default_ids(db)
        proj = ContentProject(
            user_id=uid,
            workspace_id=wid,
            title="Test Horror No Duration",
            topic="Haunted railway station",
            category="horror",
            language="hi",
            format_profile="youtube_long",
            aspect_ratio="16:9",
            resolution="1280x720",
            duration_target_sec=0,
            animation_mode="blender_bpy",
            status="draft",
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)

        captured: dict = {}

        def _fake_render(**kwargs):
            captured.update(kwargs)
            return {"ok": False, "status": "blocked_missing_blender", "error": "mocked"}

        ctx = AgentContext(db=db, workspace_id=wid, project_id=proj.id, state={})
        with patch("app.agents.registry.Blender3DAnimator.render", side_effect=_fake_render):
            res = Animation3DAgent().execute({}, ctx)
        assert res.ok is False
        assert captured["duration_sec"] >= 120
    finally:
        db.rollback()
        if proj is not None and proj.id:
            db.query(MediaAsset).filter(MediaAsset.project_id == proj.id).delete()
            db.query(ContentProject).filter(ContentProject.id == proj.id).delete()
            db.commit()
        db.close()


def test_ai_video_agent_marks_short_clips_waiting_preview_not_final(tmp_path: Path):
    db = SessionLocal()
    created_ids: list[str] = []
    try:
        _, wid = _get_default_ids(db)
        before_ids = {a.id for a in db.query(MediaAsset.id).filter(MediaAsset.workspace_id == wid).all()}

        def _fake_hf(**kwargs):
            Path(kwargs["output_mp4"]).write_bytes(b"\x00" * 4096)
            return {
                "ok": True,
                "provider": "hf_zerogpu_video",
                "space_id": "Lightricks/ltx-video-distilled",
                "ffprobe": {"duration_sec": 5.0, "width": 768, "height": 480},
            }

        ctx = AgentContext(
            db=db,
            workspace_id=wid,
            project_id=None,
            state={"scenes": [{"index": 1, "title": "Opening", "visual_prompt": "Dark station", "duration_sec": 5.0}]},
        )
        with patch("app.providers.cloud_video.CloudVideoAdapter.generate_via_hf_zerogpu", side_effect=_fake_hf):
            res = AIVideoGenerationAgent().execute({"category": "horror", "format_profile": "youtube_long"}, ctx)
        after_ids = {a.id for a in db.query(MediaAsset.id).filter(MediaAsset.workspace_id == wid).all()}
        created_ids = list(after_ids - before_ids)
        assert res.ok is False
        assert res.waiting is True
        assert res.output["asset_role"] == "preview"
        assert res.output["total_rendered_sec"] == 5.0
        assert res.output["target_total_sec"] >= 120.0
    finally:
        db.rollback()
        if created_ids:
            db.query(MediaAsset).filter(MediaAsset.id.in_(created_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()


def test_video_director_refuses_to_mark_short_assembled_clip_as_final(tmp_path: Path):
    db = SessionLocal()
    proj = None
    try:
        uid, wid = _get_default_ids(db)
        clip = tmp_path / "scene_01.mp4"
        clip.write_bytes(b"\x00" * 4096)
        proj = ContentProject(
            user_id=uid,
            workspace_id=wid,
            title="Short AI Assemble Test",
            topic="Horror train",
            category="horror",
            language="hi",
            format_profile="youtube_long",
            aspect_ratio="16:9",
            resolution="1280x720",
            duration_target_sec=120,
            animation_mode="auto_best_quality",
            status="draft",
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)

        ctx = AgentContext(
            db=db,
            workspace_id=wid,
            project_id=proj.id,
            job_id="testjob1",
            state={"scene_clips": [{"scene_index": 1, "path": str(clip)}], "video_provider_used": "hf_zerogpu_video"},
        )

        def _fake_assemble(**kwargs):
            out = Path(kwargs["output_mp4"])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"\x00" * 4096)
            return {
                "ok": True,
                "duration_sec": 5.9,
                "duration_shortfall": True,
                "audio_truncated": True,
                "asset_role": "preview",
                "ffprobe": {"ok": True, "has_video": True, "has_audio": True, "duration_sec": 5.9, "width": 832, "height": 480},
                "loudness": {"ok": True, "mean_volume_db": -16.0},
            }

        with patch.object(CloudVideoAdapter, "assemble_cinematic_film", side_effect=_fake_assemble):
            res = VideoDirectorEditorAgent().execute({}, ctx)
        assert res.ok is False
        assert res.output["asset_role"] == "preview"
        assert res.output["duration_shortfall"] is True
        db.refresh(proj)
        assert proj.final_video_asset_id is None
        saved = db.query(MediaAsset).filter(MediaAsset.project_id == proj.id).first()
        assert saved is not None
        assert saved.asset_role == "preview"
        if saved and Path(saved.file_path).exists():
            Path(saved.file_path).unlink()
    finally:
        db.rollback()
        if proj is not None and proj.id:
            db.query(MediaAsset).filter(MediaAsset.project_id == proj.id).delete()
            db.query(ContentProject).filter(ContentProject.id == proj.id).delete()
            db.commit()
        db.close()


def test_qa_agent_blocks_horror_auto_mode_under_120s(tmp_path: Path):
    db = SessionLocal()
    proj = None
    try:
        uid, wid = _get_default_ids(db)
        vid = tmp_path / "short_final.mp4"
        vid.write_bytes(b"\x00" * 4096)
        proj = ContentProject(
            user_id=uid,
            workspace_id=wid,
            title="Auto Mode Short Horror",
            topic="Horror train",
            category="horror",
            language="hi",
            format_profile="youtube_short",
            aspect_ratio="9:16",
            resolution="720x1280",
            duration_target_sec=120,
            animation_mode="auto_best_quality",
            status="draft",
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)
        asset = MediaAsset(
            workspace_id=wid,
            project_id=proj.id,
            asset_type="video",
            asset_role="final",
            title="Short accidentally final",
            file_path=str(vid),
            provider="hf_zerogpu_video",
            license_type="ltx_community_free_under_10m",
            commercial_safe=True,
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)

        ctx = AgentContext(
            db=db,
            workspace_id=wid,
            project_id=proj.id,
            state={"final_video_path": str(vid), "final_video_asset_id": asset.id, "scenes": [{"index": 1, "phase": "ending"}]},
        )
        with patch("app.services.qa_service.FFmpegService.probe", return_value={
            "ok": True, "has_video": True, "has_audio": True,
            "duration_sec": 5.0, "video_duration_sec": 5.0, "audio_duration_sec": 5.0,
            "width": 720, "height": 1280,
        }), patch("app.services.qa_service.FFmpegService.detect_black_frames", return_value=[]), patch(
            "app.services.qa_service.FFmpegService.detect_silence", return_value=[]
        ), patch("app.services.qa_service.FFmpegService.measure_loudness", return_value={
            "ok": True, "mean_volume_db": -16.0, "max_volume_db": -2.0,
        }):
            res = QualityAssuranceAgent().execute({}, ctx)
        assert res.output["passed"] is False
        db.refresh(proj)
        db.refresh(asset)
        assert proj.status == "blocked"
        assert asset.asset_role == "preview"
    finally:
        db.rollback()
        if proj is not None and proj.id:
            db.query(QualityReport).filter(QualityReport.project_id == proj.id).delete()
            db.query(MediaAsset).filter(MediaAsset.project_id == proj.id).delete()
            db.query(ContentProject).filter(ContentProject.id == proj.id).delete()
            db.commit()
        db.close()
