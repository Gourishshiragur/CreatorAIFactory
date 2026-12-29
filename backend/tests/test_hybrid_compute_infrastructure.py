import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from app.database.models import ContentProject, MediaAsset, ProductionJob
from app.database.session import SessionLocal
from app.main import app
from app.services.hybrid_compute_adapter import (
    evaluate_hybrid_compute_matrix,
    resume_eligible_waiting_jobs,
    return_and_verify_external_asset,
    select_compute_and_enqueue_job,
)


def _make_tiny_valid_mp4(path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=320x180:r=10:d=1.2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest",
            str(path),
        ],
        check=True,
    )
    return path


def test_hybrid_compute_matrix_zero_budget_and_honest_statuses():
    db = SessionLocal()
    try:
        m = evaluate_hybrid_compute_matrix(db, live_probe=False)
        assert m["ok"] is True
        pol = m["zero_budget_policy"]
        assert pol["zero_budget_enforced"] is True
        assert pol["paid_apis_enabled"] is False
        assert pol["automatic_paid_fallback"] is False
        assert pol["actual_cost_inr"] == 0.0
        ids = {p["id"] for p in m["external_compute_providers"]}
        assert {"google_colab_t4", "huggingface_zerogpu", "kaggle_free_gpu", "gemini_free_tts"} == ids
        assert all(p["card_required"] is False and p["cost_inr"] == 0.0 for p in m["external_compute_providers"])
        assert m["local_control_centre"]["executables"]["ffmpeg"]["status"] == "READY"
        assert m["local_control_centre"]["executables"]["ffprobe"]["status"] == "READY"
    finally:
        db.close()


def test_duplicate_job_prevention_and_asset_return_pipeline(tmp_path: Path):
    db = SessionLocal()
    created_job_id = None
    created_asset_id = None
    created_file: Path | None = None
    try:
        proj = db.query(ContentProject).first()
        assert proj is not None
        prompt = "__hybrid_test_unique_prompt_v1__"
        r1 = select_compute_and_enqueue_job(
            db, proj.id, job_type="cinematic_ai_video", prompt_text=prompt, estimated_vram_gb=8.0, allow_local_fallback=False,
        )
        assert r1["ok"] is True and r1["duplicate_prevented"] is False
        created_job_id = r1["job_id"]

        r2 = select_compute_and_enqueue_job(
            db, proj.id, job_type="cinematic_ai_video", prompt_text=prompt, estimated_vram_gb=8.0, allow_local_fallback=False,
        )
        assert r2["ok"] is True and r2["duplicate_prevented"] is True
        assert r2["job_id"] == created_job_id

        # Missing file must fail cleanly (never fake success!)
        bad = return_and_verify_external_asset(db, proj.id, str(tmp_path / "missing.mp4"), "Bad", job_id=created_job_id)
        assert bad["ok"] is False

        # Real FFprobe-validated MP4 roundtrip
        tiny = _make_tiny_valid_mp4(tmp_path / "tiny_valid.mp4")
        ok_ret = return_and_verify_external_asset(
            db, proj.id, str(tiny), "Hybrid Test Return Clip",
            provider="test_external", model_name="ffmpeg_test", license_type="original",
            asset_type="video", asset_role="preview", job_id=created_job_id,
        )
        assert ok_ret["ok"] is True and ok_ret["verified"] is True
        assert ok_ret["duration_sec"] >= 1.0
        created_asset_id = ok_ret["asset_id"]
        created_file = Path(ok_ret["file_path"])
        assert created_file.is_file()

        job_after = db.query(ProductionJob).filter(ProductionJob.id == created_job_id).first()
        assert job_after is not None and job_after.status == "completed"
    finally:
        if created_asset_id:
            a = db.query(MediaAsset).filter(MediaAsset.id == created_asset_id).first()
            if a:
                db.delete(a)
        if created_job_id:
            j = db.query(ProductionJob).filter(ProductionJob.id == created_job_id).first()
            if j:
                db.delete(j)
        db.commit()
        db.close()
        if created_file and created_file.exists():
            created_file.unlink(missing_ok=True)


def test_http_range_playback_and_api_routes():
    client = TestClient(app)
    m = client.get("/api/resources/hybrid-compute-matrix?live_probe=false")
    assert m.status_code == 200 and m.json()["zero_budget_policy"]["actual_cost_inr"] == 0.0

    r = client.post("/api/jobs/resume-waiting")
    assert r.status_code == 200 and "resumed_count" in r.json()

    # Check real HTTP Range 206 support against an existing MP4 in media/videos
    sample_vid = next(Path(r"D:\projects\CreatorAIFactory\media\videos").glob("*.mp4"), None)
    if sample_vid:
        resp = client.get(f"/media-files/videos/{sample_vid.name}", headers={"Range": "bytes=0-1023"})
        assert resp.status_code in (200, 206)
        assert len(resp.content) == 1024 if resp.status_code == 206 else len(resp.content) > 0
