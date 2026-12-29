"""Tests for #13 Owner Video Review — Approve/Reject, 10-category analysis, revision loop & version preservation."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.database.models import AuditLog, ContentProject, MediaAsset, ProductionJob, PublishingRecord, User, Workspace
from app.database.session import SessionLocal
from app.main import app
from app.services.publishing_service import PublishingService
from app.services.scheduler import execute_single_job_sync


def _make_temp_project_and_record(tmp_path: Path, suffix: str):
    video_file = tmp_path / f"test_video_{suffix}.mp4"
    video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 1024)

    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        user = db.query(User).first()
        assert ws is not None and user is not None
        proj = ContentProject(
            user_id=user.id,
            workspace_id=ws.id,
            title=f"Reject Test Project {suffix}",
            category="horror",
            language="hi",
            status="ready_to_publish",
        )
        db.add(proj)
        db.flush()

        asset = MediaAsset(
            workspace_id=ws.id,
            project_id=proj.id,
            version_id="v1",
            title=f"Reject Test Asset {suffix}",
            asset_type="video",
            asset_role="final",
            file_path=str(video_file),
            size_bytes=video_file.stat().st_size,
            duration_sec=10.0,
            provider="test",
            sha256_hash=uuid.uuid4().hex,
        )
        db.add(asset)
        db.flush()
        proj.final_video_asset_id = asset.id

        rec = PublishingRecord(
            workspace_id=ws.id,
            project_id=proj.id,
            platform="youtube",
            content_hash=uuid.uuid4().hex,
            privacy_status="private",
            approval_status="pending_approval",
            publish_status="staged",
            title=proj.title,
            description="Test staged video",
            tags=["test"],
        )
        db.add(rec)
        db.commit()
        return proj.id, asset.id, rec.id, video_file
    finally:
        db.close()


def _cleanup(proj_id: str, asset_id: str, rec_id: str):
    db = SessionLocal()
    try:
        db.query(ProductionJob).filter(ProductionJob.project_id == proj_id).delete()
        db.query(AuditLog).filter(AuditLog.entity_id == rec_id).delete()
        db.query(PublishingRecord).filter(PublishingRecord.id == rec_id).delete()
        proj = db.query(ContentProject).filter(ContentProject.id == proj_id).first()
        if proj:
            proj.final_video_asset_id = None
            db.flush()
        db.query(MediaAsset).filter(MediaAsset.id == asset_id).delete()
        db.query(ContentProject).filter(ContentProject.id == proj_id).delete()
        db.commit()
    finally:
        db.close()


def test_reject_analyzes_issues_queues_revision_and_preserves_versions(tmp_path: Path):
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:8]
    proj_id, asset_id, rec_id, video_file = _make_temp_project_and_record(tmp_path, suffix)
    try:
        # 1. Reject with multi-category feedback
        r = client.post(
            f"/api/publishing/{rec_id}/reject",
            json={"reason": "Hindi pronunciation and camera lighting need improvement; animation feels stiff", "queue_revision": True},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["ok"] is True
        assert data["approval_status"] == "rejected"
        assert data["publish_status"] == "rejected"
        assert data["original_preserved"] is True
        assert data["revision_job_id"]
        issues = set(data["analysis"]["detected_issues"])
        assert {"animation", "camera_movement", "lighting", "pronunciation"}.issubset(issues)

        # 2. Execute revision job through existing scheduler (preserves v1 asset!)
        execute_single_job_sync(data["revision_job_id"])

        # 3. Verify GET /api/publishing returns full history, versions & analysis
        listed = client.get("/api/publishing").json()
        row = next(x for x in listed["records"] if x["id"] == rec_id)
        assert row["approval_status"] == "rejected"
        assert row["publish_status"] == "rejected"
        assert row["regeneration_status"] == "completed"
        assert row["owner_approval_required"] is True
        assert len(row["versions"]) == 1 and row["versions"][0]["version_id"] == "v1"
        events = [h["event"] for h in row["review_history"]]
        assert "rejected" in events and "revision_planned" in events

        # 4. Verify generated video file preserved on disk
        assert video_file.is_file() and video_file.stat().st_size > 0

        # 5. Block direct re-approval AND upload while rejected
        assert client.post(f"/api/publishing/{rec_id}/approve", json={"privacy_status": "private", "approve": True}).status_code == 409
        assert client.post(f"/api/publishing/{rec_id}/upload-youtube").status_code == 409
        db = SessionLocal()
        try:
            rec_obj = db.query(PublishingRecord).filter(PublishingRecord.id == rec_id).first()
            assert PublishingService().upload_youtube_video(db, rec_obj, video_file, None)["ok"] is False
        finally:
            db.close()

        # 6. Resubmit revised returns to pending Owner approval (NEVER auto-publishes!)
        rs = client.post(f"/api/publishing/{rec_id}/resubmit-revised")
        assert rs.status_code == 200
        assert rs.json()["approval_status"] == "pending_approval"
        assert rs.json()["publish_status"] == "staged"

        # 7. Explicit Owner Approve succeeds and records owner event
        ap = client.post(f"/api/publishing/{rec_id}/approve", json={"privacy_status": "private", "approve": True})
        assert ap.status_code == 200
        assert ap.json()["approval_status"] == "approved"
        assert ap.json()["privacy_status"] == "private"
    finally:
        _cleanup(proj_id, asset_id, rec_id)


def test_pending_unapproved_video_blocked_from_upload_and_character_library_api(tmp_path: Path):
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:8]
    proj_id, asset_id, rec_id, _ = _make_temp_project_and_record(tmp_path, suffix)
    try:
        assert client.post(f"/api/publishing/{rec_id}/upload-youtube").status_code == 409
        rj = client.post(f"/api/publishing/{rec_id}/reject", json={"queue_revision": False})
        assert rj.status_code == 200
        assert rj.json()["analysis"]["detected_issues"] == ["overall_quality"]
    finally:
        _cleanup(proj_id, asset_id, rec_id)

    lib = client.get("/api/characters/library")
    assert lib.status_code == 200 and lib.json()["ok"] is True
