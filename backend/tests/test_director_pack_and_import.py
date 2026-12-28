from __future__ import annotations

import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database.models import ContentProject, MediaAsset, QualityReport
from app.database.session import SessionLocal
from app.main import app
from app.services.production_script import build_director_shot_pack

client = TestClient(app)


def test_build_director_shot_pack_enforces_3min_and_eye_cues():
    script = """
### SCENE 1 — THE PLATFORM
The frightened man stands on the wet abandoned railway platform.
Man: "नहीं... ये फिर से कैसे हो सकता है?"

### SCENE 2 — THE GIRL
Girl: "आप फिर वापस आ गए?"
Man: "तुम कौन हो?"
Girl: "क्योंकि आप कभी यहाँ से गए ही नहीं।"
"""
    pack = build_director_shot_pack(
        raw_text=script,
        title="Platform Number 0 Test",
        category="horror",
        language="hi",
        clip_duration_sec=8.0,
        min_total_sec=180.0,
    )
    assert pack["ok"] is True
    assert pack["meets_min_duration"] is True
    assert pack["total_duration_sec"] >= 180.0
    assert pack["lip_sync_shot_count"] >= 4
    assert "ARRI Alexa" in pack["shots"][0]["prompt"]
    assert "cartoon" in pack["markdown"].lower()
    assert all(s["eye_and_expression_cue"] for s in pack["shots"])


def test_director_pack_endpoint():
    r = client.post(
        "/api/scripts/director-pack",
        json={
            "title": "Night Highway",
            "category": "horror",
            "language": "hi",
            "min_total_sec": 180,
            "text": 'Arjun: "अरे! कौन है?"\nGhost: "धीरे चलाओ... मुझे गिरना नहीं है।"',
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["total_duration_sec"] >= 180.0
    assert data["shot_count"] >= 23
    assert "Locked Character & World Bible" in data["markdown"]


def test_import_native_clips_preserves_audio_and_honest_preview_role(tmp_path: Path):
    ffmpeg = get_settings().resolve_ffmpeg()
    assert ffmpeg, "FFmpeg required for test"

    # Build two real 3s MP4 clips with audible 440Hz native audio
    c1 = tmp_path / "01_shot.mp4"
    c2 = tmp_path / "02_shot.mp4"
    for p, freq in ((c1, 440), (c2, 520)):
        subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=#112233:s=640x360:r=24:d=3",
                "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=3",
                "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(p),
            ],
            check=True,
        )

    db = SessionLocal()
    sample = db.query(ContentProject).first()
    proj = ContentProject(
        user_id=sample.user_id,
        workspace_id=sample.workspace_id,
        title="__tmp_native_merge_test__",
        topic="test",
        category="horror",
        language="hi",
        format_profile="youtube_long",
        duration_target_sec=180,
        status="draft",
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    pid = proj.id
    db.close()

    created_files: list[Path] = []
    try:
        with c1.open("rb") as f1, c2.open("rb") as f2:
            resp = client.post(
                f"/api/projects/{pid}/import-native-clips",
                files=[
                    ("files", ("01_shot.mp4", f1, "video/mp4")),
                    ("files", ("02_shot.mp4", f2, "video/mp4")),
                ],
                data={"add_ambient_bed": "true", "min_duration_sec": "180"},
            )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True
        assert body["clip_count"] == 2
        assert 5.5 <= body["duration_sec"] <= 7.0
        assert body["meets_min_duration"] is False
        assert body["asset_role"] == "preview"  # never lies about <180s!
        assert body["audio_qc"]["has_audio"] is True
        assert body["audio_qc"]["is_audible"] is True

        db = SessionLocal()
        assets = db.query(MediaAsset).filter(MediaAsset.project_id == pid).all()
        for a in assets:
            created_files.append(Path(a.file_path))
        db.close()
    finally:
        # Clean up test DB rows & files cleanly
        db = SessionLocal()
        db.query(QualityReport).filter(QualityReport.project_id == pid).delete()
        db.query(MediaAsset).filter(MediaAsset.project_id == pid).delete()
        db.query(ContentProject).filter(ContentProject.id == pid).delete()
        db.commit()
        db.close()
        for fp in created_files:
            try:
                fp.unlink(missing_ok=True)
            except OSError:
                pass
        import shutil
        prod_dir = get_settings().storage_dir / "productions" / pid
        if prod_dir.exists():
            shutil.rmtree(prod_dir, ignore_errors=True)
