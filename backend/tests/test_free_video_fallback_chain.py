from pathlib import Path
from unittest.mock import patch

from app.providers.cloud_video import CloudVideoAdapter


def test_list_free_fallback_chain_blocks_all_paid_providers():
    adapter = CloudVideoAdapter()
    info = adapter.list_free_fallback_chain(db=None, prefer_i2v=True)
    assert info["zero_budget_enforced"] is True
    assert info["paid_fallback_allowed"] is False
    assert "non-ZeroGPU" in info["non_zerogpu_explanation"]
    assert "Zero paid APIs" in info["non_zerogpu_explanation"]
    chain_ids = [c["id"] for c in info["active_chain"]]
    assert "self_hosted_open_gpu" in chain_ids
    assert "hf_ltx2_turbo" in chain_ids
    assert "hf_ltx_video_distilled" in chain_ids
    assert "hf_wan21_fast_i2v" in chain_ids
    blocked_ids = {b["id"] for b in info["paid_blocked"]}
    assert "higgsfield_api" in blocked_ids
    assert "modal_serverless" in blocked_ids
    assert "pollinations_video" in blocked_ids
    assert "replicate" in blocked_ids
    assert "fal_ai" in blocked_ids


def test_fallback_chain_rotates_past_failed_provider(tmp_path: Path):
    adapter = CloudVideoAdapter()
    ref_img = tmp_path / "ref.png"
    ref_img.write_bytes(b"fake")
    out_mp4 = tmp_path / "out.mp4"
    calls = []

    def fail_turbo(*args, **kwargs):
        calls.append("ltx2_turbo")
        return {"ok": False, "status": "failed", "provider": "hf_ltx2_turbo", "space_id": "alexnasa/ltx-2-TURBO", "error": "upstream timeout"}

    def ok_distilled(*args, **kwargs):
        calls.append("ltx_distilled")
        out_mp4.write_bytes(b"mp4bytes")
        return {"ok": True, "provider": "hf_zerogpu_video", "space_id": "Lightricks/ltx-video-distilled", "elapsed_sec": 1.2}

    with patch.object(adapter, "generate_via_ltx2_turbo", side_effect=fail_turbo), \
         patch.object(adapter, "generate_via_hf_zerogpu", side_effect=ok_distilled), \
         patch.object(adapter, "generate_via_wan21_i2v") as wan_mock:
        res = adapter.generate_with_free_fallback_chain(
            prompt="rainy night anime",
            output_mp4=out_mp4,
            reference_image_path=ref_img,
            endpoint_override="",
        )

    assert res["ok"] is True
    assert res["provider"] == "hf_zerogpu_video"
    assert calls == ["ltx2_turbo", "ltx_distilled"]
    assert wan_mock.call_count == 0
    assert res["zero_budget_enforced"] is True


def test_fallback_chain_respects_hf_zerogpu_cap_without_evasion(tmp_path: Path):
    adapter = CloudVideoAdapter()
    ref_img = tmp_path / "ref.png"
    ref_img.write_bytes(b"fake")
    out_mp4 = tmp_path / "out.mp4"

    def capped_turbo(*args, **kwargs):
        return {
            "ok": False,
            "status": "quota_exceeded",
            "provider": "hf_ltx2_turbo",
            "space_id": "alexnasa/ltx-2-TURBO",
            "error": "You have exceeded your ZeroGPU quota (292s requested vs. 2s left. Try again in 23:53:31)",
        }

    with patch.object(adapter, "generate_via_ltx2_turbo", side_effect=capped_turbo), \
         patch.object(adapter, "generate_via_hf_zerogpu") as dist_mock, \
         patch.object(adapter, "generate_via_wan21_i2v") as wan_mock:
        res = adapter.generate_with_free_fallback_chain(
            prompt="rainy night anime",
            output_mp4=out_mp4,
            reference_image_path=ref_img,
        )

    assert res["ok"] is False
    assert res["status"] == "quota_exceeded"
    assert res["hf_zerogpu_capped"] is True
    assert dist_mock.call_count == 0
    assert wan_mock.call_count == 0
    statuses = {a["provider"]: a["status"] for a in res["attempts"]}
    assert statuses["hf_ltx2_turbo"] == "quota_exceeded"
    assert statuses["hf_ltx_video_distilled"] == "skipped_hf_zerogpu_capped"
    assert statuses["hf_wan21_fast_i2v"] == "skipped_hf_zerogpu_capped"
    assert any("Kaggle" in opt for opt in res["next_free_options"])
