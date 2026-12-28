from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base, ContentProject, MediaAsset, ProductionJob, QualityReport, User, Workspace
from app.services.library_cleanup import LibraryCleanupService


def _isolated_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    u = User(email="test@local", display_name="Test")
    db.add(u)
    db.flush()
    ws = Workspace(user_id=u.id, name="Test WS", default_language="hi")
    db.add(ws)
    db.commit()
    db.refresh(u)
    db.refresh(ws)
    return db, u.id, ws.id


def test_audit_and_safe_cleanup_isolated_db(tmp_path: Path):
    db, uid, wid = _isolated_session()
    try:
        proj = ContentProject(
            user_id=uid, workspace_id=wid, title="Platform Number 0 Test",
            topic="Haunted train", screenplay_text="दृश्य 1 — पूरा स्क्रिप्ट सुरक्षित रहे।",
            category="horror", language="hi", format_profile="youtube_long",
            aspect_ratio="16:9", resolution="1280x720", duration_target_sec=120,
            animation_mode="blender_bpy", status="qa_passed",
        )
        proj_queued = ContentProject(
            user_id=uid, workspace_id=wid, title="Queued Story",
            topic="Mystery", category="mystery", language="hi",
            format_profile="youtube_long", aspect_ratio="16:9", resolution="1280x720",
            duration_target_sec=300, animation_mode="blender_bpy", status="queued",
        )
        proj_running = ContentProject(
            user_id=uid, workspace_id=wid, title="Running Story",
            topic="Tech", category="data_engineering", language="hi",
            format_profile="youtube_long", aspect_ratio="16:9", resolution="1280x720",
            duration_target_sec=300, animation_mode="blender_bpy", status="producing",
        )
        db.add_all([proj, proj_queued, proj_running])
        db.commit()
        db.refresh(proj)

        short_mp4 = tmp_path / "short_5s.mp4"
        valid_mp4 = tmp_path / "valid_140s.mp4"
        script_py = tmp_path / "scene.py"
        short_mp4.write_bytes(b"\x00" * 4096)
        valid_mp4.write_bytes(b"\x00" * 4096)
        script_py.write_text("# protected script", encoding="utf-8")

        a_short = MediaAsset(
            workspace_id=wid, project_id=proj.id, asset_type="video", asset_role="final",
            title="Short 5s Horror Preview", file_path=str(short_mp4), provider="hf_zerogpu_video",
            duration_sec=5.0, size_bytes=4096, license_type="original", commercial_safe=True,
        )
        a_valid = MediaAsset(
            workspace_id=wid, project_id=proj.id, asset_type="video", asset_role="final",
            title="Valid 140s Horror Film", file_path=str(valid_mp4), provider="blender_bpy",
            duration_sec=140.0, size_bytes=4096, license_type="original", commercial_safe=True,
        )
        a_script = MediaAsset(
            workspace_id=wid, project_id=proj.id, asset_type="blender_script", asset_role="intermediate",
            title="Protected Blender Script", file_path=str(script_py), provider="blender_3d_local",
            size_bytes=20, license_type="original", commercial_safe=True,
        )
        a_unval = MediaAsset(
            workspace_id=wid, project_id=proj.id, asset_type="video", asset_role="final",
            title="Unvalidated 140s Video", file_path=str(valid_mp4), provider="blender_bpy",
            duration_sec=140.0, size_bytes=4096, license_type="original", commercial_safe=True,
        )
        db.add_all([a_short, a_valid, a_script, a_unval])
        db.commit()
        for a in (a_short, a_valid, a_script, a_unval):
            db.refresh(a)

        # Only a_valid has a passing QualityReport
        db.add(QualityReport(
            project_id=proj.id, video_asset_id=a_valid.id, overall_score=98.0, passed=True,
            checks={}, defects=[], copyright_passed=True, safety_passed=True, revision_stage="",
        ))
        # Failed QA report for a_short (must remain preserved after cleanup!)
        db.add(QualityReport(
            project_id=proj.id, video_asset_id=a_short.id, overall_score=30.0, passed=False,
            checks={}, defects=["Duration below required minimum", "Missing Hindi dialogue"],
            copyright_passed=True, safety_passed=True, revision_stage="duration_planning",
        ))
        db.add(ProductionJob(workspace_id=wid, project_id=proj_running.id, job_type="full_production", status="running"))
        db.add(ProductionJob(workspace_id=wid, project_id=proj_queued.id, job_type="full_production", status="pending"))
        db.commit()

        svc = LibraryCleanupService()
        archive_dir = tmp_path / "storage" / "archive" / "invalid_videos"
        archive_dir.mkdir(parents=True, exist_ok=True)

        def _fake_probe(path: Path):
            if path.name == "short_5s.mp4":
                return {"ok": True, "has_video": True, "has_audio": False, "duration_sec": 5.0, "video_duration_sec": 5.0, "audio_duration_sec": 0.0}
            return {"ok": True, "has_video": True, "has_audio": True, "duration_sec": 140.0, "video_duration_sec": 140.0, "audio_duration_sec": 140.0}

        with patch.object(svc, "_archive_root", return_value=archive_dir), patch.object(svc.ff, "probe", side_effect=_fake_probe), patch.object(
            svc.ff, "measure_loudness", return_value={"ok": True, "mean_volume_db": -16.0}
        ):
            report = svc.audit(db)
            assert report["counts"]["total_projects"] == 3
            assert report["counts"]["validated_videos"] == 1
            assert report["counts"]["invalid_videos"] == 2
            assert report["counts"]["in_progress_projects"] == 1
            assert report["counts"]["queued_projects"] == 1

            short_item = next(i for i in report["invalid_items"] if i["asset_id"] == a_short.id)
            assert any("short_preview" in r for r in short_item["reasons"])
            assert "missing_audio_stream" in short_item["reasons"]
            assert "qa_failed" in short_item["reasons"]
            assert "missing_required_hindi_dialogue" in short_item["reasons"]
            assert any("engine_mismatch" in r for r in short_item["reasons"])

            unval_item = next(i for i in report["invalid_items"] if i["asset_id"] == a_unval.id)
            assert "unvalidated_no_qa_report" in unval_item["reasons"]

            # Clean moves ONLY invalid videos (never valid, never scripts!)
            # Make a_unval point to its own file so valid_mp4 stays untouched
            unval_mp4 = tmp_path / "unval_140s.mp4"
            unval_mp4.write_bytes(b"\x00" * 4096)
            a_unval.file_path = str(unval_mp4)
            db.commit()

            cleaned = svc.clean_invalid(db, wid)
            assert cleaned["archived_count"] == 2
            assert cleaned["counts"]["validated_videos"] == 1
            assert cleaned["counts"]["invalid_videos"] == 0
            assert cleaned["counts"]["archived_videos"] == 2

            # Verify valid video & script & failed QA reports are preserved!
            assert valid_mp4.is_file()
            assert script_py.is_file()
            assert db.query(QualityReport).filter(QualityReport.passed == False).count() == 1
            assert not short_mp4.is_file()

            # Restore works
            res_r = svc.restore_archived(db, a_short.id)
            assert res_r["ok"] is True
            assert short_mp4.is_file()

            # Permanent delete blocked for valid/non-archived assets
            assert svc.permanent_delete_archived(db, a_valid.id, wid)["ok"] is False

            # Permanent delete works for already-archived invalid video
            res_d = svc.permanent_delete_archived(db, a_unval.id, wid)
            assert res_d["ok"] is True
            assert res_d["deleted_file"] is True

            # Cancelled projects must be cleanly archived on Clean Invalid Videos (preserving scripts)
            proj_cancel = ContentProject(
                user_id=uid, workspace_id=wid, title="Cancelled Duplicate",
                topic="Should archive", category="horror", language="hi",
                format_profile="youtube_long", aspect_ratio="16:9", resolution="1280x720",
                duration_target_sec=300, animation_mode="blender_bpy", status="cancelled",
            )
            db.add(proj_cancel)
            db.commit()
            assert svc.audit(db)["counts"]["cancelled_projects"] == 1
            svc.clean_invalid(db, wid)
            db.refresh(proj_cancel)
            assert proj_cancel.status == "archived"
            assert svc.audit(db)["counts"]["cancelled_projects"] == 0
    finally:
        db.close()
