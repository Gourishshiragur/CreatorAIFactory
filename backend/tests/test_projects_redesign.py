from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import _compute_project_readiness, _serialize_project, get_project_detail, list_projects, restore_project
from app.database.models import (
    Base,
    ContentProject,
    MediaAsset,
    ProductionJob,
    PublishingRecord,
    QualityReport,
    User,
    Workspace,
)


def _mem_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_readiness_never_reports_ready_without_real_mp4_on_disk(tmp_path: Path):
    db = _mem_db()
    try:
        u = User(email="p@caif.local", display_name="Owner")
        db.add(u)
        db.flush()
        ws = Workspace(user_id=u.id, name="Main")
        db.add(ws)
        db.flush()

        # 1. Project marked ready_to_publish in DB, passed QA, BUT NO final MP4 -> MUST demote to needs_review!
        stale = ContentProject(
            user_id=u.id, workspace_id=ws.id, title="Stale Ready Project",
            category="horror", status="ready_to_publish",
        )
        db.add(stale)
        db.flush()
        db.add(QualityReport(project_id=stale.id, overall_score=95.0, passed=True, copyright_passed=True, safety_passed=True))
        db.commit()

        s_data = _serialize_project(stale, db)
        assert s_data["status"] == "needs_review"
        assert s_data["final_mp4_exists"] is False
        assert "no final MP4" in s_data["status_reason"]

        # 2. Project with REAL MP4 on disk + passed QA + copyright + safety -> ready_to_publish!
        mp4 = tmp_path / "final.mp4"
        mp4.write_bytes(b"0" * 4096)
        good = ContentProject(
            user_id=u.id, workspace_id=ws.id, title="Verified Final Film",
            category="horror", status="ready_to_publish",
        )
        db.add(good)
        db.flush()
        asset = MediaAsset(
            workspace_id=ws.id, project_id=good.id, asset_role="final", asset_type="video",
            file_path=str(mp4), duration_sec=185.0, size_bytes=4096, provider="local_ffmpeg",
        )
        db.add(asset)
        db.flush()
        good.final_video_asset_id = asset.id
        db.add(QualityReport(project_id=good.id, overall_score=92.0, passed=True, copyright_passed=True, safety_passed=True))
        db.commit()

        g_data = _serialize_project(good, db)
        assert g_data["status"] == "ready_to_publish"
        assert g_data["final_mp4_exists"] is True

        # 3. Archived project stays archived & can be restored cleanly without losing history
        arch = ContentProject(
            user_id=u.id, workspace_id=ws.id, title="Route Test horror",
            category="horror", status="archived",
        )
        db.add(arch)
        db.flush()
        db.add(ProductionJob(workspace_id=ws.id, project_id=arch.id, job_type="full_production", status="cancelled"))
        db.commit()

        assert _compute_project_readiness(arch, db)["display_status"] == "archived"
        det = get_project_detail(arch.id, db)
        assert len(det["jobs"]) == 1
        assert len(det["pipeline_stages"]) == 9
        # No fabricated completion on Final Rendering when MP4 missing
        fin = next(s for s in det["pipeline_stages"] if s["stage"] == "Final Rendering")
        assert fin["status"] == "not_started"

        restored = restore_project(arch.id, db)
        assert restored["ok"] is True and restored["project"]["status"] == "draft"
        assert len(get_project_detail(arch.id, db)["jobs"]) == 1

        # 4. Published verified record -> published
        pub_p = ContentProject(user_id=u.id, workspace_id=ws.id, title="Live YT Video", category="horror", status="ready_to_publish")
        db.add(pub_p)
        db.flush()
        db.add(PublishingRecord(
            workspace_id=ws.id, project_id=pub_p.id, platform="youtube", content_hash="h123",
            publish_status="published", external_url="https://youtube.com/watch?v=abc",
        ))
        db.commit()
        assert _compute_project_readiness(pub_p, db)["display_status"] == "published"
    finally:
        db.close()
