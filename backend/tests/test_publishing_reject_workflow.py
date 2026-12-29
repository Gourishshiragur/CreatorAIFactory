"""Tests for the Publishing Reject, Reopen, and upload-blocking workflow."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.database.models import AuditLog, ContentProject, MediaAsset, PublishingRecord, User, Workspace
from app.database.session import SessionLocal
from app.main import app
from app.services.publishing_service import PublishingService


def _make_temp_project_and_record(tmp_path: Path, suffix: str):
    video_file = tmp_path / f"test_video_{suffix}.mp4"
    video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 1024)

    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        user = db.query(User).first()
        assert ws is not None and user is not None, "Expected default user and workspace"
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
            title=f"Reject Test Asset {suffix}",
            asset_type="video",
            asset_role="preview",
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


def test_reject_blocks_approval_and_upload_and_preserves_video(tmp_path: Path):
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:8]
    proj_id, asset_id, rec_id, video_file = _make_temp_project_and_record(tmp_path, suffix)
    try:
        # 1. Reject pending record with optional reason
        r = client.post(f"/api/publishing/{rec_id}/reject", json={"reason": "Audio sync slightly off"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["ok"] is True
        assert data["approval_status"] == "rejected"
        assert data["publish_status"] == "rejected"
        assert data["rejection_reason"] == "Audio sync slightly off"
        assert data["rejected_at"]

        # 2. Verify persistence via GET /api/publishing
        listed = client.get("/api/publishing").json()
        row = next(x for x in listed["records"] if x["id"] == rec_id)
        assert row["approval_status"] == "rejected"
        assert row["publish_status"] == "rejected"
        assert row["rejection_reason"] == "Audio sync slightly off"
        assert "Audio sync slightly off" in row["error_message"]

        # 3. Verify generated video file is preserved on disk
        assert video_file.is_file()
        assert video_file.stat().st_size > 0

        # 4. Prevent accidental direct re-approval (must reopen first)
        acc = client.post(f"/api/publishing/{rec_id}/approve", json={"privacy_status": "private", "approve": True})
        assert acc.status_code == 409

        # 5. Prevent rejected record from entering upload workflow (API + service)
        up = client.post(f"/api/publishing/{rec_id}/upload-youtube")
        assert up.status_code == 409
        db = SessionLocal()
        try:
            rec_obj = db.query(PublishingRecord).filter(PublishingRecord.id == rec_id).first()
            svc_res = PublishingService().upload_youtube_video(db, rec_obj, video_file, None)
            assert svc_res["ok"] is False
            assert "rejected" in svc_res["error"].lower()
            audit = db.query(AuditLog).filter(AuditLog.entity_id == rec_id, AuditLog.action == "publish_rejected").first()
            assert audit is not None
        finally:
            db.close()

        # 6. Explicit reopen returns item to pending_approval/staged
        ro = client.post(f"/api/publishing/{rec_id}/reopen")
        assert ro.status_code == 200
        assert ro.json()["approval_status"] == "pending_approval"
        assert ro.json()["publish_status"] == "staged"

        # 7. Now explicit Approve Private succeeds and persists
        ap = client.post(f"/api/publishing/{rec_id}/approve", json={"privacy_status": "private", "approve": True})
        assert ap.status_code == 200
        assert ap.json()["approval_status"] == "approved"
        assert ap.json()["publish_status"] == "staged"
        assert ap.json()["privacy_status"] == "private"

        # 8. Reject via /approve with approve=False also applies full rejection status
        rj2 = client.post(f"/api/publishing/{rec_id}/approve", json={"approve": False, "reason": "Re-checking ending"})
        assert rj2.status_code == 200
        assert rj2.json()["approval_status"] == "rejected"
        assert rj2.json()["publish_status"] == "rejected"
        assert rj2.json()["rejection_reason"] == "Re-checking ending"
    finally:
        _cleanup(proj_id, asset_id, rec_id)


def test_pending_unapproved_video_blocked_from_upload(tmp_path: Path):
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:8]
    proj_id, asset_id, rec_id, _ = _make_temp_project_and_record(tmp_path, suffix)
    try:
        up = client.post(f"/api/publishing/{rec_id}/upload-youtube")
        assert up.status_code == 409

        # Empty reason reject also works cleanly
        rj = client.post(f"/api/publishing/{rec_id}/reject", json={})
        assert rj.status_code == 200
        assert rj.json()["approval_status"] == "rejected"
        assert rj.json()["publish_status"] == "rejected"
        assert rj.json()["rejection_reason"] == ""
    finally:
        _cleanup(proj_id, asset_id, rec_id)
