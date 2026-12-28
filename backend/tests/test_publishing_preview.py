from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import get_db
from app.config import get_settings
from app.database.models import Base, ContentProject, MediaAsset, User, Workspace
from app.main import app
from app.services.library_cleanup import LibraryCleanupService


def _setup_test_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine, TestingSession


def test_publishing_lists_ready_videos_and_stages_youtube(tmp_path):
    engine, TestingSession = _setup_test_db()
    cfg = get_settings()
    vid_dir = cfg.media_dir / "video"
    vid_dir.mkdir(parents=True, exist_ok=True)
    test_mp4 = vid_dir / "_pytest_pub_preview_tmp.mp4"
    test_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")

    try:
        db = TestingSession()
        user = User(email="owner@test.local", display_name="Owner", is_owner=True)
        db.add(user)
        db.flush()
        ws = Workspace(user_id=user.id, name="Test WS", default_language="hi")
        db.add(ws)
        db.flush()
        proj = ContentProject(
            user_id=user.id,
            workspace_id=ws.id,
            title="Preview Test Project",
            topic="Test topic",
            category="horror",
            language="hi",
            status="preview_ready",
        )
        db.add(proj)
        db.flush()
        asset = MediaAsset(
            workspace_id=ws.id,
            project_id=proj.id,
            asset_type="video",
            asset_role="preview",
            title="Preview Clip",
            file_path=str(test_mp4),
            duration_sec=3.0,
            size_bytes=test_mp4.stat().st_size,
            provider="hf_zerogpu_video",
            sha256_hash="abc123",
        )
        db.add(asset)
        db.flush()
        proj.final_video_asset_id = asset.id
        db.commit()

        proj_id = proj.id
        asset_id = asset.id
        db.close()

        def override_db():
            s = TestingSession()
            try:
                yield s
            finally:
                s.close()

        app.dependency_overrides[get_db] = override_db
        try:
            client = TestClient(app)
            r = client.get("/api/publishing")
            assert r.status_code == 200
            data = r.json()
            assert len(data["ready_videos"]) == 1
            rv = data["ready_videos"][0]
            assert rv["project_id"] == proj_id
            assert rv["video_url"] == "/media-files/video/_pytest_pub_preview_tmp.mp4"
            assert rv["asset_role"] == "preview"

            st = client.post(f"/api/publishing/projects/{proj_id}/stage-youtube")
            assert st.status_code == 200
            assert st.json()["ok"] is True

            r2 = client.get("/api/publishing")
            assert r2.status_code == 200
            recs = r2.json()["records"]
            assert len(recs) == 1
            assert recs[0]["video_url"] == "/media-files/video/_pytest_pub_preview_tmp.mp4"
            assert recs[0]["approval_status"] == "pending_approval"
        finally:
            app.dependency_overrides.clear()

        # Verify restore_archived re-links final_video_asset_id when None
        db = TestingSession()
        proj = db.query(ContentProject).filter(ContentProject.id == proj_id).first()
        asset = db.query(MediaAsset).filter(MediaAsset.id == asset_id).first()
        proj.final_video_asset_id = None
        asset.asset_role = "archived"
        asset.extra_meta = {"original_role": "preview", "original_path": str(test_mp4)}
        db.commit()

        res = LibraryCleanupService().restore_archived(db, asset_id)
        assert res["ok"] is True
        db.refresh(proj)
        assert proj.final_video_asset_id == asset_id
        db.close()
    finally:
        if test_mp4.exists():
            test_mp4.unlink()
        engine.dispose()
