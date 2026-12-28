from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

from app.config import get_settings
from app.providers.cloud_video import CloudVideoAdapter


def _make_dummy_mp4(path: Path, color: str = "blue", dur: float = 0.5) -> None:
    ffmpeg = get_settings().resolve_ffmpeg()
    assert ffmpeg
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc=size=256x160:rate=24:duration={dur}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )


def test_chained_i2v_resumes_checkpoints_and_stops_cleanly_on_quota(tmp_path: Path):
    adapter = CloudVideoAdapter()
    work = tmp_path / "chain"
    work.mkdir()
    out_mp4 = tmp_path / "merged.mp4"

    # Pre-seed Scene 1 checkpoint to verify resume skips Scene 1 and chains Scene 2 with I2V
    s1 = work / "scene_01.mp4"
    _make_dummy_mp4(s1, "navy", 2.0)

    calls = []

    def fake_zerogpu(prompt, output_mp4, reference_image_path=None, **kwargs):
        calls.append({"clip": output_mp4.name, "ref": str(reference_image_path) if reference_image_path else None, "prompt": prompt})
        if output_mp4.name == "scene_02.mp4":
            _make_dummy_mp4(output_mp4, "teal", 2.0)
            return {"ok": True, "path": str(output_mp4)}
        return {"ok": False, "error": "ZeroGPU quota exceeded (120s requested vs. -60s left)"}

    scenes = [
        {"subject_action": "Man stands on Platform 0"},
        {"subject_action": "Man slowly turns toward fog"},
        {"subject_action": "Headlight cuts through dark mist"},
    ]
    with patch.object(adapter, "generate_via_hf_zerogpu", side_effect=fake_zerogpu):
        res = adapter.generate_chained_story_clips(scenes, work, out_mp4, duration_per_clip=3.0)

    # Scene 1 skipped; Scene 2 got Scene 1's last frame; Scene 3 stopped cleanly on quota
    assert [c["clip"] for c in calls] == ["scene_02.mp4", "scene_03.mp4"]
    assert calls[0]["ref"] and calls[0]["ref"].endswith("scene_01_last.png")
    assert "ARRI Alexa" in calls[0]["prompt"]
    assert res["status"] == "PARTIAL_QUOTA_WAIT"
    assert res["completed_count"] == 2
    assert res["stopped_at_scene"] == 3
    assert "ZeroGPU quota" in res["stopped_reason"]
    assert res["merged_ok"] is True and out_mp4.is_file()
    assert res["zero_budget_enforced"] is True
